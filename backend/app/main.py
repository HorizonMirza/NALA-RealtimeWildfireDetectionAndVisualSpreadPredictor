import asyncio
import base64
import contextlib
import csv
import io
import logging
import math
import os
import shutil
import tempfile
import threading
import time
import urllib.request
import uuid
from collections import defaultdict, deque
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import cv2
import numpy as np
from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel

from app.spread_tracker import (
    EXPANDING_GROWTH_PCT,
    area_growth_percent,
    classify_wind_strength,
    estimate_smoke_wind,
    fire_velocity,
    fuse_spread_vector,
    process_video_with_spread,
)

load_dotenv()

logger = logging.getLogger("nala")

BACKEND_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_WEIGHTS = BACKEND_ROOT / "models" / "yolo26s_best.pt"
WEIGHTS_PATH = Path(os.getenv("MODEL_WEIGHTS_PATH", str(DEFAULT_WEIGHTS)))
if not WEIGHTS_PATH.is_absolute():
    WEIGHTS_PATH = (BACKEND_ROOT / WEIGHTS_PATH).resolve()

OUTPUTS_DIR = BACKEND_ROOT / "outputs"
OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)

MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "200"))
MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024
RESULT_TTL_SECONDS = int(os.getenv("RESULT_TTL_MINUTES", "30")) * 60

# Results are only reachable through their random id, so users never see each other's data.
RESULTS: Dict[str, Dict[str, Any]] = {}
EXPORT_POOL = ThreadPoolExecutor(max_workers=2, thread_name_prefix="nala-export")


def _purge_expired_results() -> None:
    now = time.time()
    for result_id, result in list(RESULTS.items()):
        if result["status"] != "processing" and now - result["finished_at"] > RESULT_TTL_SECONDS:
            RESULTS.pop(result_id, None)
            Path(result["path"]).unlink(missing_ok=True)


async def _purge_loop() -> None:
    while True:
        await asyncio.sleep(60)
        _purge_expired_results()


@contextlib.asynccontextmanager
async def lifespan(_app: FastAPI):
    # Results are tracked in memory, so files left by a previous run are unreachable
    for leftover in OUTPUTS_DIR.glob("result_*.mp4"):
        leftover.unlink(missing_ok=True)
    purge_task = asyncio.create_task(_purge_loop())
    yield
    purge_task.cancel()


app = FastAPI(
    lifespan=lifespan,
    title="NALA Wildfire Detection & Visual Spread Predictor API",
    version="1.0.0",
    description="FastAPI + WebSocket inference server powered by YOLO26s + Farneback Optical Flow.",
)


# Registered before CORS so that the 413 response still carries CORS headers
@app.middleware("http")
async def reject_oversized_requests(request, call_next):
    length = request.headers.get("content-length", "")
    # 1 MB of slack for multipart overhead; the file itself is checked in the endpoints
    if length.isdigit() and int(length) > MAX_UPLOAD_BYTES + 1024 * 1024:
        return JSONResponse(status_code=413, content={"detail": f"Upload exceeds {MAX_UPLOAD_MB} MB."})
    return await call_next(request)


raw_cors = os.getenv(
    "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173,http://10.10.5.29:5173"
).strip()
allow_all_cors = raw_cors == "*"
cors_origins = ["*"] if allow_all_cors else [o.strip() for o in raw_cors.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_origin_regex=None if allow_all_cors else r"https://.*\.vercel\.app",
    allow_credentials=not allow_all_cors,
    allow_methods=["*"],
    allow_headers=["*"],
)

DEFAULT_WEIGHTS_URL = os.getenv(
    "MODEL_WEIGHTS_URL",
    "https://huggingface.co/nvalliant/wildfire-detection-weights/resolve/main/yolo26s_best.pt",
)
_MODEL = None
_MODEL_LOAD_LOCK = threading.Lock()
_PREDICT_LOCK = threading.Lock()


def get_model():
    """Lazily load YOLO26s weights (auto-downloads from Hugging Face if missing)."""
    global _MODEL
    with _MODEL_LOAD_LOCK:
        if _MODEL is None:
            if not WEIGHTS_PATH.exists():
                WEIGHTS_PATH.parent.mkdir(parents=True, exist_ok=True)
                partial = WEIGHTS_PATH.with_name(WEIGHTS_PATH.name + ".part")
                urllib.request.urlretrieve(DEFAULT_WEIGHTS_URL, str(partial))
                partial.replace(WEIGHTS_PATH)
            from ultralytics import YOLO

            _MODEL = YOLO(str(WEIGHTS_PATH))
        return _MODEL


def predict_frame(model, frame, conf: float, iou: float):
    """The model is shared, and its predictor keeps per-call settings, so calls run one at a time."""
    with _PREDICT_LOCK:
        return model.predict(source=frame, conf=conf, iou=iou, imgsz=640, verbose=False)


def _upload_too_large() -> HTTPException:
    return HTTPException(status_code=413, detail=f"Upload exceeds {MAX_UPLOAD_MB} MB.")


def _save_upload_to_temp(file: UploadFile) -> str:
    if (file.size or 0) > MAX_UPLOAD_BYTES:
        raise _upload_too_large()
    suffix = Path(file.filename or "upload.mp4").suffix or ".mp4"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        shutil.copyfileobj(file.file, tmp)
        return tmp.name


def _new_result(status: str, progress: int, logs: Optional[List[Dict[str, Any]]] = None) -> str:
    result_id = uuid.uuid4().hex
    RESULTS[result_id] = {
        "status": status,
        "progress": progress,
        "path": str(OUTPUTS_DIR / f"result_{result_id}.mp4"),
        "error": None,
        "logs": logs or [],
        "finished_at": time.time(),
    }
    return result_id


def _video_response(result_id: str) -> FileResponse:
    result = RESULTS.get(result_id)
    if not result or result["status"] != "done" or not os.path.exists(result["path"]):
        raise HTTPException(status_code=404, detail="Video not ready or expired.")
    return FileResponse(path=result["path"], media_type="video/mp4", filename="nala-result.mp4")


def vector_to_wind(vx: Optional[float], vy: Optional[float]) -> Dict[str, Any]:
    if vx is None or vy is None:
        return {
            "directionLabel": "N",
            "degrees": 0,
            "speedKmh": 0,
            "spreadRisk": "LOW",
            "known": False,
        }
    mag = math.hypot(vx, vy)
    # Canvas coords: +x is East (90°), +y is South (180°), -y is North (0°)
    deg = (math.degrees(math.atan2(vy, vx)) + 90.0) % 360.0
    cardinals = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
    direction = cardinals[int(round(deg / 45.0)) % 8]
    speed_kmh = max(1, min(60, int(round(mag * 6.0))))
    strength = classify_wind_strength(mag)
    spread_risk = "EXTREME" if strength == "Strong" else "HIGH" if strength == "Moderate" else "MODERATE"
    return {
        "directionLabel": direction,
        "degrees": int(round(deg)),
        "speedKmh": speed_kmh,
        "spreadRisk": spread_risk,
        "known": True,
    }


def spread_payload(spread_vec) -> Optional[Dict[str, Any]]:
    """Predicted spread of one fire in the same units as the wind, or None if unknown."""
    if spread_vec is None:
        return None
    vec = vector_to_wind(*spread_vec)
    return {k: vec[k] for k in ("directionLabel", "degrees", "speedKmh")}


def normalize_class(raw_name: str) -> str:
    lower = raw_name.strip().lower()
    if "fire" in lower or "flame" in lower:
        return "fire"
    return "smoke"


class BBox(BaseModel):
    x: float
    y: float
    width: float
    height: float


class DetectionBox(BaseModel):
    id: str
    label: str
    classType: str
    confidence: float
    bbox: BBox
    tag: Optional[str] = None
    spread: Optional[Dict[str, Any]] = None


class LogEntry(BaseModel):
    id: str
    timestamp: str
    timestampSec: float
    frameId: int
    trackId: int
    className: str
    severity: str
    message: str
    confidence: Optional[float] = None


class UploadDetectionResponse(BaseModel):
    detections: List[DetectionBox]
    logs: List[LogEntry]
    expandingHotspots: int
    totalEvents: int
    wind: Dict[str, Any]
    hasTrackedVideo: bool
    resultId: str
    message: str


@app.get("/")
async def root():
    return {
        "service": "nala-backend",
        "status": "ok",
        "health": "/health",
        "docs": "/docs",
    }


@app.get("/health")
async def health_check():
    return {
        "status": "ok",
        "service": "nala-backend",
        "model_loaded": _MODEL is not None,
        "weights_exists": WEIGHTS_PATH.exists(),
        "weights_path": str(WEIGHTS_PATH),
    }


@app.post("/api/detect/upload", response_model=UploadDetectionResponse)
def detect_upload(
    file: UploadFile = File(...),
    conf: float = Form(0.25),
    iou: float = Form(0.45),
    window_frames: int = Form(30),
    alpha: float = Form(0.70),
):
    model = get_model()
    if (file.size or 0) > MAX_UPLOAD_BYTES:
        raise _upload_too_large()
    filename = file.filename or "upload"
    content_type = (file.content_type or "").lower()
    is_video = content_type.startswith("video/") or filename.lower().endswith(
        (".mp4", ".mov", ".avi", ".mkv", ".webm")
    )
    now_str = datetime.now().strftime("%H:%M:%S")

    if not is_video:
        # Image inference
        arr = np.frombuffer(file.file.read(), dtype=np.uint8)
        img = cv2.imdecode(arr, cv2.IMREAD_COLOR) if arr.size else None
        if img is None:
            raise HTTPException(status_code=400, detail="Could not decode uploaded image.")

        h, w = img.shape[:2]
        results = predict_frame(model, img, conf, iou)
        detections: List[DetectionBox] = []
        logs: List[LogEntry] = []

        if results and results[0].boxes is not None and len(results[0].boxes) > 0:
            boxes = results[0].boxes
            xyxy_list = boxes.xyxy.cpu().numpy()
            confs = boxes.conf.cpu().numpy()
            clss = boxes.cls.int().cpu().tolist()

            for idx, (xyxy, score, cls_id) in enumerate(zip(xyxy_list, confs, clss), start=1):
                x1, y1, x2, y2 = xyxy
                cls_raw = str(model.names[cls_id])
                cls_type = normalize_class(cls_raw)
                label = "FIRE" if cls_type == "fire" else "SMOKE"
                det_id = f"{idx:02d}"
                detections.append(
                    DetectionBox(
                        id=det_id,
                        label=label,
                        classType=cls_type,
                        confidence=round(float(score), 3),
                        bbox=BBox(
                            x=max(0.0, float(x1) / w),
                            y=max(0.0, float(y1) / h),
                            width=max(0.001, float(x2 - x1) / w),
                            height=max(0.001, float(y2 - y1) / h),
                        ),
                        tag="HOTSPOT!" if cls_type == "fire" else None,
                    )
                )
                entry = LogEntry(
                    id=f"img-{int(time.time() * 1000)}-{idx}",
                    timestamp=now_str,
                    timestampSec=0.0,
                    frameId=0,
                    trackId=idx,
                    className="Fire" if cls_type == "fire" else "Smoke",
                    severity=cls_type,
                    message=f"{label} #{det_id} [{int(float(score) * 100)}%] DETECTED",
                    confidence=round(float(score), 3),
                )
                logs.append(entry)

        result_id = _new_result(status="done", progress=100, logs=[l.model_dump() for l in logs])
        fire_count = sum(1 for d in detections if d.classType == "fire")
        return UploadDetectionResponse(
            detections=detections,
            logs=logs,
            expandingHotspots=fire_count,
            totalEvents=len(detections),
            wind=vector_to_wind(None, None),
            hasTrackedVideo=False,
            resultId=result_id,
            message=f"YOLO26s DETECTED {len(detections)} OBJECT(S) IN {filename.upper()}",
        )

    # Video inference via spread_tracker.process_video_with_spread
    tmp_video_path = _save_upload_to_temp(file)
    tmp_json_path = f"{tmp_video_path}.json"
    result_id = _new_result(status="processing", progress=2)
    result = RESULTS[result_id]
    try:
        alert_records: List[Dict[str, Any]] = process_video_with_spread(
            model_path=str(WEIGHTS_PATH),
            video_path=tmp_video_path,
            output_video_path=result["path"],
            output_json_path=tmp_json_path,
            conf=conf,
            iou=iou,
            window_frames=window_frames,
            alpha=alpha,
            show_live=False,
            save_video=True,
        )

        logs = []
        expanding_ids = set()
        latest_wind = vector_to_wind(None, None)

        for idx, rec in enumerate(alert_records[:120]):
            cls_raw = str(rec.get("class_name", "fire"))
            cls_type = normalize_class(cls_raw)
            status = str(rec.get("status", "Detected"))
            tid = int(rec.get("track_id", idx + 1))
            if status == "Expanding":
                expanding_ids.add(tid)
            logs.append(
                LogEntry(
                    id=f"vid-{idx}",
                    timestamp=now_str,
                    timestampSec=float(rec.get("timestamp_sec", 0.0)),
                    frameId=int(rec.get("frame_id", idx)),
                    trackId=tid,
                    className="Fire" if cls_type == "fire" else "Smoke",
                    severity=cls_type,
                    message=f"{cls_type.upper()} #{tid:02d} [{status.upper()}]",
                    confidence=float(rec.get("confidence", 0.0)),
                )
            )

        # Extract wind from last record if present
        for rec in reversed(alert_records):
            if rec.get("wind_vx") is not None and rec.get("wind_vy") is not None:
                latest_wind = vector_to_wind(float(rec["wind_vx"]), float(rec["wind_vy"]))
                break

        result["logs"] = [l.model_dump() for l in logs]

        # Run single-frame detection on first frame for initial canvas boxes
        detections = []
        cap = cv2.VideoCapture(tmp_video_path)
        ok, first_frame = cap.read()
        cap.release()
        if ok and first_frame is not None:
            fh, fw = first_frame.shape[:2]
            res = predict_frame(model, first_frame, conf, iou)
            if res and res[0].boxes is not None:
                for idx, (xyxy, score, cls_id) in enumerate(
                    zip(
                        res[0].boxes.xyxy.cpu().numpy(),
                        res[0].boxes.conf.cpu().numpy(),
                        res[0].boxes.cls.int().cpu().tolist(),
                    ),
                    start=1,
                ):
                    x1, y1, x2, y2 = xyxy
                    cls_type = normalize_class(str(model.names[cls_id]))
                    detections.append(
                        DetectionBox(
                            id=f"{idx:02d}",
                            label="FIRE" if cls_type == "fire" else "SMOKE",
                            classType=cls_type,
                            confidence=round(float(score), 3),
                            bbox=BBox(
                                x=max(0.0, float(x1) / fw),
                                y=max(0.0, float(y1) / fh),
                                width=max(0.001, float(x2 - x1) / fw),
                                height=max(0.001, float(y2 - y1) / fh),
                            ),
                            tag="HOTSPOT!" if cls_type == "fire" else None,
                        )
                    )

        result.update(status="done", progress=100, finished_at=time.time())
        return UploadDetectionResponse(
            detections=detections,
            logs=list(reversed(logs))[:100],
            expandingHotspots=len(expanding_ids),
            totalEvents=len(alert_records),
            wind=latest_wind,
            hasTrackedVideo=os.path.exists(result["path"]),
            resultId=result_id,
            message=f"TRACKED {len(alert_records)} EVENTS IN {filename.upper()}",
        )
    except Exception:
        RESULTS.pop(result_id, None)
        Path(result["path"]).unlink(missing_ok=True)
        raise
    finally:
        for tmp_path in (tmp_video_path, tmp_json_path):
            Path(tmp_path).unlink(missing_ok=True)


def _draw_dashed_line(img, p1, p2, color, thickness=2, dash_len=8, gap_len=5):
    x1, y1 = float(p1[0]), float(p1[1])
    x2, y2 = float(p2[0]), float(p2[1])
    dist = math.hypot(x2 - x1, y2 - y1)
    if dist < 1.0:
        return
    ux, uy = (x2 - x1) / dist, (y2 - y1) / dist
    pos = 0.0
    while pos < dist:
        end = min(pos + dash_len, dist)
        a = (int(round(x1 + ux * pos)), int(round(y1 + uy * pos)))
        b = (int(round(x1 + ux * end)), int(round(y1 + uy * end)))
        cv2.line(img, a, b, color, thickness, cv2.LINE_AA)
        pos += dash_len + gap_len


def _draw_bx3_spread_vector(
    frame,
    start_x: float,
    start_y: float,
    rad: float,
    length: float,
    frame_w: int,
    frame_h: int,
    direction_label: str,
    speed_kmh: int,
):
    """Exact OpenCV replica of the website's BX3 yellow cone + yellow shaft + red arrowhead + spread pill."""
    yellow_bgr = (21, 204, 250)  # #FACC15
    red_bgr = (41, 56, 217)      # #D93829
    ink_bgr = (17, 17, 17)       # #111111

    tip_x = start_x + math.cos(rad) * length
    tip_y = start_y + math.sin(rad) * length

    # 1. Semi-transparent yellow spread cone (same 0.30 rad half-angle as DroneViewport.tsx)
    cone_r = length * 1.04
    arc_pts = [(int(round(start_x)), int(round(start_y)))]
    steps = 12
    for i in range(steps + 1):
        a = (rad - 0.30) + (0.60 * i / steps)
        arc_pts.append((int(round(start_x + math.cos(a) * cone_r)), int(round(start_y + math.sin(a) * cone_r))))
    poly = np.array(arc_pts, dtype=np.int32)

    xs = [p[0] for p in arc_pts]
    ys = [p[1] for p in arc_pts]
    rx1, ry1 = max(0, min(xs) - 2), max(0, min(ys) - 2)
    rx2, ry2 = min(frame_w, max(xs) + 3), min(frame_h, max(ys) + 3)
    if rx2 > rx1 and ry2 > ry1:
        roi = frame[ry1:ry2, rx1:rx2]
        cone_layer = roi.copy()
        shifted_poly = poly - np.array([rx1, ry1], dtype=np.int32)
        cv2.fillPoly(cone_layer, [shifted_poly], yellow_bgr)
        cv2.addWeighted(cone_layer, 0.18, roi, 0.82, 0, roi)

    # Dashed yellow cone outline
    _draw_dashed_line(frame, arc_pts[0], arc_pts[1], yellow_bgr, 2)
    _draw_dashed_line(frame, arc_pts[0], arc_pts[-1], yellow_bgr, 2)
    for i in range(1, len(arc_pts) - 1, 2):
        cv2.line(frame, arc_pts[i], arc_pts[i + 1], yellow_bgr, 2, cv2.LINE_AA)

    # 2. Yellow vector shaft
    cv2.line(
        frame,
        (int(round(start_x)), int(round(start_y))),
        (int(round(tip_x)), int(round(tip_y))),
        yellow_bgr,
        3,
        cv2.LINE_AA,
    )

    # 3. Pop-Art Red triangle arrowhead with black outline
    head_len = 14.0
    a1 = rad + math.pi * 0.82
    a2 = rad - math.pi * 0.82
    head_pts = np.array(
        [
            [int(round(tip_x)), int(round(tip_y))],
            [int(round(tip_x + math.cos(a1) * head_len)), int(round(tip_y + math.sin(a1) * head_len))],
            [int(round(tip_x + math.cos(a2) * head_len)), int(round(tip_y + math.sin(a2) * head_len))],
        ],
        dtype=np.int32,
    )
    cv2.fillPoly(frame, [head_pts], red_bgr)
    cv2.polylines(frame, [head_pts], True, ink_bgr, 2, cv2.LINE_AA)

    # 4. Yellow spread pill tag past the arrow tip (matching website SPREAD -> DIR (XX KM/H))
    spread_txt = f"SPREAD -> {direction_label} ({speed_kmh} KM/H)"
    font_scale = 0.45
    (tw, th), _ = cv2.getTextSize(spread_txt, cv2.FONT_HERSHEY_SIMPLEX, font_scale, 1)
    pad_x, pad_y = 7, 5
    tag_w = tw + pad_x * 2
    tag_h = th + pad_y * 2
    ox = math.cos(rad) * 16.0
    oy = math.sin(rad) * 16.0
    tx = int(max(8, min(frame_w - tag_w - 8, tip_x + ox - tag_w / 2)))
    ty = int(max(8, min(frame_h - tag_h - 8, tip_y + oy - tag_h / 2)))
    cv2.rectangle(frame, (tx, ty), (tx + tag_w, ty + tag_h), yellow_bgr, -1)
    cv2.rectangle(frame, (tx, ty), (tx + tag_w, ty + tag_h), ink_bgr, 2)
    cv2.putText(frame, spread_txt, (tx + pad_x, ty + tag_h - pad_y), cv2.FONT_HERSHEY_SIMPLEX, font_scale, ink_bgr, 1, cv2.LINE_AA)


def _mean_vector(vectors) -> Optional[tuple]:
    if not vectors:
        return None
    return float(np.mean([v[0] for v in vectors])), float(np.mean([v[1] for v in vectors]))


def _predict_spread(history, wind_mean: Optional[tuple], alpha: float):
    # A few frames are needed before box displacement says anything about fire movement
    fire_vec = fire_velocity(history) if len(history) >= 4 else None
    return fuse_spread_vector(fire_vec, wind_mean, alpha)


def _render_full_annotated_video(
    video_path: str,
    output_video_path: str,
    conf: float,
    iou: float,
    window_frames: int,
    alpha: float,
    progress_cb=None,
) -> int:
    """
    Processes 100% of the uploaded video duration with YOLO26s + isolated IoU tracking
    + Farneback Optical Flow + spread risk cones and writes an annotated MP4.
    """
    model = get_model()
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise RuntimeError("Could not open uploaded video for export.")

    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    if fps <= 1.0 or fps > 120.0:
        fps = 25.0
    total_frames = max(1, int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 1)
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)) or 640
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)) or 360

    Path(output_video_path).parent.mkdir(parents=True, exist_ok=True)
    writer = cv2.VideoWriter(output_video_path, cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))

    wind_history: deque = deque(maxlen=15)
    prev_tracks: Dict[int, tuple] = {}
    next_track_id = 1
    prev_gray = None
    frame_count = 0
    # Run YOLO26s every 2nd frame on >=24 FPS videos for ~2.5x faster full-duration CPU rendering
    detect_stride = 2 if fps >= 24.0 else 1
    # History holds one entry per detection pass, so scale the window by the stride
    fire_history: Dict[int, deque] = defaultdict(lambda: deque(maxlen=max(5, window_frames // detect_stride)))
    last_frame_dets: List[Any] = []

    try:
        while True:
            ok, frame = cap.read()
            if not ok or frame is None:
                break

            if frame_count % detect_stride == 0:
                curr_gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                results = predict_frame(model, frame, conf, iou)

                smoke_boxes = []
                frame_dets = []
                curr_tracks: Dict[int, tuple] = {}
                used_prev_ids = set()

                if results and results[0].boxes is not None and len(results[0].boxes) > 0:
                    boxes = results[0].boxes
                    xyxy_list = boxes.xyxy.cpu().numpy()
                    xywh_list = boxes.xywh.cpu().numpy()
                    confs = boxes.conf.cpu().numpy()
                    clss = boxes.cls.int().cpu().tolist()

                    for xyxy, xywh, score, cls_id in zip(xyxy_list, xywh_list, confs, clss):
                        x1, y1, x2, y2 = map(int, xyxy)
                        cls_type = normalize_class(str(model.names[cls_id]))
                        if cls_type == "smoke":
                            smoke_boxes.append((x1, y1, x2, y2))

                        box_tuple = (float(x1), float(y1), float(x2), float(y2))
                        best_tid = None
                        best_iou = 0.20
                        for prev_tid, prev_box in prev_tracks.items():
                            if prev_tid in used_prev_ids:
                                continue
                            ov = _box_iou(box_tuple, prev_box)
                            if ov > best_iou:
                                best_iou = ov
                                best_tid = prev_tid

                        if best_tid is not None:
                            track_id = best_tid
                            used_prev_ids.add(best_tid)
                        else:
                            track_id = next_track_id
                            next_track_id += 1
                        curr_tracks[track_id] = box_tuple
                        frame_dets.append((cls_type, (x1, y1, x2, y2), xywh, float(score), track_id))

                prev_tracks = curr_tracks

                # Farneback Optical Flow Wind Estimation
                wind_vec = estimate_smoke_wind(prev_gray, curr_gray, smoke_boxes)
                if wind_vec is not None:
                    wind_history.append(wind_vec)

                wind_mean = _mean_vector(wind_history)
                last_frame_dets = []
                for cls_type, xyxy, xywh, score, track_id in frame_dets:
                    spread = None
                    if cls_type == "fire":
                        xc, yc, bw, bh = map(float, xywh)
                        hist = fire_history[track_id]
                        hist.append((xc, yc, bw * bh))
                        spread = spread_payload(_predict_spread(hist, wind_mean, alpha))
                    last_frame_dets.append((cls_type, xyxy, score, track_id, spread))
                prev_gray = curr_gray

            # Draw detections identical to website (BX5 Heatmap Box + BX3 Spread Vector)
            min_dim = min(w, h)
            window_factor = 0.75 + (window_frames / 120.0) * 0.45

            for cls_type, (x1, y1, x2, y2), score, track_id, spread in last_frame_dets:
                is_fire = cls_type == "fire"
                box_bgr = (41, 56, 217) if is_fire else (21, 204, 250)
                text_bgr = (255, 255, 255) if is_fire else (17, 17, 17)

                # BX5: Soft heatmap tint inside box
                rx1, ry1 = max(0, x1), max(0, y1)
                rx2, ry2 = min(w, x2), min(h, y2)
                if rx2 > rx1 and ry2 > ry1:
                    roi = frame[ry1:ry2, rx1:rx2]
                    tint = np.full_like(roi, box_bgr)
                    cv2.addWeighted(tint, 0.18 if is_fire else 0.16, roi, 0.82 if is_fire else 0.84, 0, roi)

                # BX5: Double ink border + clean label pill (same format as website: ID:01 FIRE [93%])
                cv2.rectangle(frame, (x1, y1), (x2, y2), (17, 17, 17), 5)
                cv2.rectangle(frame, (x1, y1), (x2, y2), box_bgr, 2)
                tag_txt = f"ID:{track_id:02d} {cls_type.upper()} [{int(score * 100)}%]"
                (tw, th), _ = cv2.getTextSize(tag_txt, cv2.FONT_HERSHEY_SIMPLEX, 0.48, 1)
                ty = max(th + 10, y1 - 4)
                # Drop shadow + pill
                cv2.rectangle(frame, (x1 + 2, ty - th - 6), (x1 + tw + 14, ty + 4), (17, 17, 17), -1)
                cv2.rectangle(frame, (x1, ty - th - 8), (x1 + tw + 12, ty + 2), box_bgr, -1)
                cv2.rectangle(frame, (x1, ty - th - 8), (x1 + tw + 12, ty + 2), (17, 17, 17), 2)
                cv2.putText(frame, tag_txt, (x1 + 6, ty - 3), cv2.FONT_HERSHEY_SIMPLEX, 0.48, text_bgr, 1, cv2.LINE_AA)

                # BX3: Exact same yellow cone + yellow shaft + red arrowhead + spread pill as website
                if spread is not None:
                    base_reach = min_dim * (0.14 + (spread["speedKmh"] / 45.0) * 0.12)
                    _draw_bx3_spread_vector(
                        frame,
                        float(x1 + (x2 - x1) / 2.0),
                        float(y1 + (y2 - y1) / 2.0),
                        math.radians(spread["degrees"] - 90.0),
                        min(min_dim * 0.28, base_reach * window_factor),
                        w,
                        h,
                        spread["directionLabel"],
                        spread["speedKmh"],
                    )

            writer.write(frame)
            frame_count += 1
            if progress_cb is not None and (frame_count % 5 == 0 or frame_count == total_frames):
                pct = min(99, max(1, int((frame_count / total_frames) * 99)))
                progress_cb(pct)
    finally:
        cap.release()
        writer.release()

    if progress_cb is not None:
        progress_cb(100)
    return frame_count


def _run_export_job(
    job_id: str,
    tmp_video_path: str,
    out_video_path: str,
    conf: float,
    iou: float,
    window_frames: int,
    alpha: float,
):
    job = RESULTS[job_id]

    def on_progress(pct: int):
        job["progress"] = pct

    try:
        _render_full_annotated_video(
            tmp_video_path,
            out_video_path,
            conf,
            iou,
            window_frames,
            alpha,
            progress_cb=on_progress,
        )
        job.update(status="done", progress=100, finished_at=time.time())
    except Exception as exc:
        Path(out_video_path).unlink(missing_ok=True)
        job.update(status="error", error=str(exc), finished_at=time.time())
    finally:
        if os.path.exists(tmp_video_path):
            os.remove(tmp_video_path)


@app.post("/api/export/annotated-video/start")
def start_annotated_video_export(
    file: UploadFile = File(...),
    conf: float = Form(0.25),
    iou: float = Form(0.45),
    window_frames: int = Form(30),
    alpha: float = Form(0.70),
):
    tmp_video_path = _save_upload_to_temp(file)
    job_id = _new_result(status="processing", progress=2)
    EXPORT_POOL.submit(
        _run_export_job,
        job_id,
        tmp_video_path,
        RESULTS[job_id]["path"],
        conf,
        iou,
        window_frames,
        alpha,
    )
    return {"jobId": job_id}


@app.get("/api/export/annotated-video/status/{job_id}")
async def get_annotated_video_export_status(job_id: str):
    job = RESULTS.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Export job not found.")
    return {
        "status": job["status"],
        "progress": job["progress"],
        "error": job["error"],
    }


@app.get("/api/export/annotated-video/download/{job_id}")
async def download_annotated_video_export(job_id: str):
    return _video_response(job_id)


@app.post("/api/export/annotated-video")
def export_full_annotated_video(
    file: UploadFile = File(...),
    conf: float = Form(0.25),
    iou: float = Form(0.45),
    window_frames: int = Form(30),
    alpha: float = Form(0.70),
):
    """Processes the full duration of the uploaded video and returns the annotated MP4."""
    tmp_video_path = _save_upload_to_temp(file)
    job_id = _new_result(status="processing", progress=2)
    _run_export_job(job_id, tmp_video_path, RESULTS[job_id]["path"], conf, iou, window_frames, alpha)
    if RESULTS[job_id]["status"] != "done":
        raise HTTPException(status_code=500, detail="Failed to render annotated video.")
    return _video_response(job_id)


@app.get("/api/export/video/{result_id}")
async def export_tracked_video(result_id: str):
    """Tracked video of one upload, addressed by the `resultId` that upload returned."""
    return _video_response(result_id)


@app.get("/api/export/log/{result_id}")
async def export_telemetry_log(result_id: str):
    """CSV log of one upload, addressed by the `resultId` that upload returned."""
    result = RESULTS.get(result_id)
    if not result:
        raise HTTPException(status_code=404, detail="Result not found or expired.")
    buffer = io.StringIO()
    fieldnames = [
        "timestampSec",
        "frameId",
        "trackId",
        "className",
        "timestamp",
        "confidence",
        "message",
    ]
    writer = csv.DictWriter(buffer, fieldnames=fieldnames, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(result["logs"])
    return StreamingResponse(
        iter([buffer.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=nala-telemetry-log.csv"},
    )


def _box_iou(a: tuple, b: tuple) -> float:
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b
    ix1, iy1 = max(ax1, bx1), max(ay1, by1)
    ix2, iy2 = min(ax2, bx2), min(ay2, by2)
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    if inter <= 0.0:
        return 0.0
    area_a = max(1.0, (ax2 - ax1) * (ay2 - ay1))
    area_b = max(1.0, (bx2 - bx1) * (by2 - by1))
    return inter / (area_a + area_b - inter)


def _decode_frame(frame_b64: str):
    """Decodes a base64 image or data URL; returns None when it is empty or not an image."""
    img_bytes = base64.b64decode(frame_b64.split(",", 1)[-1])
    if not img_bytes:
        return None
    return cv2.imdecode(np.frombuffer(img_bytes, dtype=np.uint8), cv2.IMREAD_COLOR)


@app.websocket("/ws/frame")
async def live_frame_inference(websocket: WebSocket):
    """
    Receives base64 JPEG frames (webcam or uploaded video) + slider parameters from the browser,
    runs non-blocking YOLO26s detection + isolated per-session IoU tracking + Farneback Optical Flow,
    and returns normalized bounding boxes + telemetry JSON.
    """
    await websocket.accept()
    model = await asyncio.to_thread(get_model)

    fire_history: Dict[int, deque] = defaultdict(lambda: deque(maxlen=30))
    wind_history: deque = deque(maxlen=15)
    prev_tracks: Dict[int, tuple] = {}
    next_track_id = 1
    prev_gray = None
    frame_idx = 0
    total_events = 0
    t_start = time.perf_counter()
    t_prev = t_start

    try:
        while True:
            # The browser waits for a reply before sending again, so every message gets one
            try:
                raw_msg = await websocket.receive_json()
                conf = float(raw_msg.get("conf", 0.25))
                iou = float(raw_msg.get("iou", 0.45))
                window_frames = min(600, max(5, int(raw_msg.get("windowFrames", 30))))
                alpha = float(raw_msg.get("alpha", 0.70))
                frame = _decode_frame(raw_msg.get("frame", ""))
            except (ValueError, TypeError, AttributeError, KeyError, cv2.error):
                frame = None
            if frame is None:
                await websocket.send_json({"error": "Could not decode frame."})
                continue

            h, w = frame.shape[:2]
            curr_gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

            try:
                results = await asyncio.to_thread(predict_frame, model, frame, conf, iou)
            except Exception:
                logger.exception("Live inference failed")
                await websocket.send_json({"error": "Inference failed."})
                continue

            smoke_boxes = []
            detections_payload: List[Dict[str, Any]] = []
            expanding_count = 0
            new_log_event = None
            curr_tracks: Dict[int, tuple] = {}
            used_prev_ids = set()

            if results and results[0].boxes is not None and len(results[0].boxes) > 0:
                boxes = results[0].boxes
                xyxy_list = boxes.xyxy.cpu().numpy()
                xywh_list = boxes.xywh.cpu().numpy()
                confs = boxes.conf.cpu().numpy()
                clss = boxes.cls.int().cpu().tolist()

                for xyxy, xywh, score, cls_id in zip(xyxy_list, xywh_list, confs, clss):
                    x1, y1, x2, y2 = map(int, xyxy)
                    xc, yc, bw, bh = xywh
                    cls_type = normalize_class(str(model.names[cls_id]))
                    label = "FIRE" if cls_type == "fire" else "SMOKE"
                    if cls_type == "smoke":
                        smoke_boxes.append((x1, y1, x2, y2))

                    # Match to previous frame track via IoU (isolated per WebSocket session)
                    box_tuple = (float(x1), float(y1), float(x2), float(y2))
                    best_tid = None
                    best_iou = 0.20
                    for prev_tid, prev_box in prev_tracks.items():
                        if prev_tid in used_prev_ids:
                            continue
                        ov = _box_iou(box_tuple, prev_box)
                        if ov > best_iou:
                            best_iou = ov
                            best_tid = prev_tid

                    if best_tid is not None:
                        track_id = best_tid
                        used_prev_ids.add(best_tid)
                    else:
                        track_id = next_track_id
                        next_track_id += 1
                    curr_tracks[track_id] = box_tuple

                    tag = None
                    if cls_type == "fire":
                        hist = fire_history[track_id]
                        if hist.maxlen != window_frames:
                            fire_history[track_id] = deque(hist, maxlen=window_frames)
                            hist = fire_history[track_id]
                        area = float(bw * bh)
                        hist.append((float(xc), float(yc), area))
                        if len(hist) >= min(window_frames, 4):
                            if area_growth_percent(hist) > EXPANDING_GROWTH_PCT:
                                expanding_count += 1
                                tag = "EXPANDING"
                        else:
                            tag = "HOTSPOT!"

                    detections_payload.append(
                        {
                            "id": f"{track_id:02d}",
                            "label": label,
                            "classType": cls_type,
                            "confidence": round(float(score), 3),
                            "bbox": {
                                "x": max(0.0, float(x1) / w),
                                "y": max(0.0, float(y1) / h),
                                "width": max(0.001, float(x2 - x1) / w),
                                "height": max(0.001, float(y2 - y1) / h),
                            },
                            "tag": tag,
                        }
                    )

                    total_events += 1
                    new_log_event = {
                        "id": f"live-{frame_idx}-{track_id}-{total_events}",
                        "timestamp": datetime.now().strftime("%H:%M:%S"),
                        "timestampSec": round(time.perf_counter() - t_start, 2),
                        "frameId": frame_idx,
                        "trackId": int(track_id),
                        "className": "Fire" if cls_type == "fire" else "Smoke",
                        "severity": cls_type,
                        "message": f"{label} #{track_id:02d} [{int(float(score) * 100)}%]",
                        "confidence": round(float(score), 3),
                    }

            prev_tracks = curr_tracks

            # Farneback Optical Flow Wind Estimation
            wind_vec = await asyncio.to_thread(estimate_smoke_wind, prev_gray, curr_gray, smoke_boxes)
            if wind_vec is not None:
                wind_history.append(wind_vec)

            wind_mean = _mean_vector(wind_history)
            wind_payload = vector_to_wind(*(wind_mean or (None, None)))

            # Fuse each fire's own movement with the wind into its predicted spread
            for det, track_id in zip(detections_payload, curr_tracks):
                if det["classType"] == "fire":
                    det["spread"] = spread_payload(_predict_spread(fire_history[track_id], wind_mean, alpha))

            t_now = time.perf_counter()
            fps = round(1.0 / max(t_now - t_prev, 1e-4), 1)
            t_prev = t_now
            prev_gray = curr_gray
            frame_idx += 1

            await websocket.send_json(
                {
                    "activeHotspots": expanding_count,
                    "totalEvents": total_events,
                    "riskLevel": wind_payload["spreadRisk"],
                    "fps": fps,
                    "resolution": f"{w}x{h}",
                    "wind": wind_payload,
                    "detections": detections_payload,
                    "newLogEvent": new_log_event,
                }
            )
    except WebSocketDisconnect:
        return
