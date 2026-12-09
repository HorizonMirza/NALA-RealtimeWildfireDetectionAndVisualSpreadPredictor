import asyncio
import base64
import csv
import io
import json
import math
import os
import tempfile
import time
import urllib.request
import uuid
from collections import defaultdict, deque
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import cv2
import numpy as np
from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel

from app.spread_tracker import (
    classify_wind_strength,
    estimate_smoke_wind,
    process_video_with_spread,
)

load_dotenv()

BACKEND_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_WEIGHTS = BACKEND_ROOT / "models" / "yolo26s_best.pt"
WEIGHTS_PATH = Path(os.getenv("MODEL_WEIGHTS_PATH", str(DEFAULT_WEIGHTS)))
if not WEIGHTS_PATH.is_absolute():
    WEIGHTS_PATH = (BACKEND_ROOT / WEIGHTS_PATH).resolve()

OUTPUTS_DIR = BACKEND_ROOT / "outputs"
OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
LAST_TRACKED_VIDEO = OUTPUTS_DIR / "last_tracked.mp4"

app = FastAPI(
    title="NALA Wildfire Detection & Visual Spread Predictor API",
    version="1.0.0",
    description="FastAPI + WebSocket inference server powered by YOLO26s + Farneback Optical Flow.",
)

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


def get_model():
    """Lazily load YOLO26s weights (auto-downloads from Hugging Face if missing)."""
    global _MODEL
    if _MODEL is None:
        if not WEIGHTS_PATH.exists():
            WEIGHTS_PATH.parent.mkdir(parents=True, exist_ok=True)
            urllib.request.urlretrieve(DEFAULT_WEIGHTS_URL, str(WEIGHTS_PATH))
        from ultralytics import YOLO

        _MODEL = YOLO(str(WEIGHTS_PATH))
    return _MODEL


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
    message: str


RECENT_LOGS: List[Dict[str, Any]] = []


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
async def detect_upload(
    file: UploadFile = File(...),
    conf: float = Form(0.25),
    iou: float = Form(0.45),
    window_frames: int = Form(30),
    alpha: float = Form(0.70),
):
    model = get_model()
    raw_bytes = await file.read()
    filename = file.filename or "upload"
    content_type = (file.content_type or "").lower()
    is_video = content_type.startswith("video/") or filename.lower().endswith(
        (".mp4", ".mov", ".avi", ".mkv", ".webm")
    )
    now_str = datetime.now().strftime("%H:%M:%S")

    if not is_video:
        # Image inference
        arr = np.frombuffer(raw_bytes, dtype=np.uint8)
        img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if img is None:
            raise HTTPException(status_code=400, detail="Could not decode uploaded image.")

        h, w = img.shape[:2]
        results = model.predict(source=img, conf=conf, iou=iou, verbose=False)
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

        RECENT_LOGS[:] = [l.model_dump() for l in logs]
        fire_count = sum(1 for d in detections if d.classType == "fire")
        return UploadDetectionResponse(
            detections=detections,
            logs=logs,
            expandingHotspots=fire_count,
            totalEvents=len(detections),
            wind=vector_to_wind(None, None),
            hasTrackedVideo=False,
            message=f"YOLO26s DETECTED {len(detections)} OBJECT(S) IN {filename.upper()}",
        )

    # Video inference via spread_tracker.process_video_with_spread
    suffix = Path(filename).suffix or ".mp4"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(raw_bytes)
        tmp_video_path = tmp.name

    out_json_path = OUTPUTS_DIR / "last_alerts.json"
    try:
        process_video_with_spread(
            model_path=str(WEIGHTS_PATH),
            video_path=tmp_video_path,
            output_video_path=str(LAST_TRACKED_VIDEO),
            output_json_path=str(out_json_path),
            conf=conf,
            iou=iou,
            window_frames=window_frames,
            alpha=alpha,
            show_live=False,
            save_video=True,
        )

        # Also extract representative first detected frame boxes for immediate overlay
        alert_records: List[Dict[str, Any]] = []
        if out_json_path.exists():
            alert_records = json.loads(out_json_path.read_text(encoding="utf-8"))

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

        RECENT_LOGS[:] = [l.model_dump() for l in logs]

        # Run single-frame detection on first frame for initial canvas boxes
        detections = []
        cap = cv2.VideoCapture(tmp_video_path)
        ok, first_frame = cap.read()
        cap.release()
        if ok and first_frame is not None:
            fh, fw = first_frame.shape[:2]
            res = model.predict(source=first_frame, conf=conf, iou=iou, verbose=False)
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

        return UploadDetectionResponse(
            detections=detections,
            logs=list(reversed(logs))[:100],
            expandingHotspots=len(expanding_ids),
            totalEvents=len(alert_records),
            wind=latest_wind,
            hasTrackedVideo=LAST_TRACKED_VIDEO.exists(),
            message=f"TRACKED {len(alert_records)} EVENTS IN {filename.upper()}",
        )
    finally:
        if os.path.exists(tmp_video_path):
            os.remove(tmp_video_path)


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

    fire_history: Dict[int, deque] = defaultdict(lambda: deque(maxlen=max(5, window_frames)))
    wind_history: deque = deque(maxlen=15)
    prev_tracks: Dict[int, tuple] = {}
    next_track_id = 1
    prev_gray = None
    frame_count = 0
    # Run YOLO26s every 2nd frame on >=24 FPS videos for ~2.5x faster full-duration CPU rendering
    detect_stride = 2 if fps >= 24.0 else 1
    last_frame_dets: List[Any] = []
    last_wind_info = vector_to_wind(None, None)
    last_wind_vx: Optional[float] = None
    last_wind_vy: Optional[float] = None

    try:
        while True:
            ok, frame = cap.read()
            if not ok or frame is None:
                break

            if frame_count % detect_stride == 0:
                curr_gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                results = model.predict(source=frame, conf=conf, iou=iou, imgsz=640, verbose=False)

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

                last_wind_vx = float(np.mean([v[0] for v in wind_history])) if wind_history else None
                last_wind_vy = float(np.mean([v[1] for v in wind_history])) if wind_history else None
                last_wind_info = vector_to_wind(last_wind_vx, last_wind_vy)
                last_frame_dets = frame_dets
                prev_gray = curr_gray

            # Draw detections identical to website (BX5 Heatmap Box + BX3 Spread Vector)
            min_dim = min(w, h)
            wind_deg = float(last_wind_info.get("degrees", 0))
            wind_speed = int(last_wind_info.get("speedKmh", 0))
            wind_dir = str(last_wind_info.get("directionLabel", "N"))
            rad_default = math.radians(wind_deg - 90.0)
            base_reach = min_dim * (0.14 + (wind_speed / 45.0) * 0.12)
            window_factor = 0.75 + (window_frames / 120.0) * 0.45
            alpha_factor = 0.8 + alpha * 0.35
            arrow_len = min(min_dim * 0.28, base_reach * window_factor * alpha_factor)

            for cls_type, (x1, y1, x2, y2), (xc, yc, bw, bh), score, track_id in last_frame_dets:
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
                if is_fire:
                    area = float(bw * bh)
                    hist = fire_history[track_id]
                    if frame_count % detect_stride == 0:
                        hist.append((float(xc), float(yc), area))
                    _draw_bx3_spread_vector(
                        frame,
                        float(x1 + (x2 - x1) / 2.0),
                        float(y1 + (y2 - y1) / 2.0),
                        rad_default,
                        arrow_len,
                        w,
                        h,
                        wind_dir,
                        wind_speed,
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


EXPORT_JOBS: Dict[str, Dict[str, Any]] = {}


def _run_export_job(
    job_id: str,
    tmp_video_path: str,
    out_video_path: str,
    conf: float,
    iou: float,
    window_frames: int,
    alpha: float,
):
    def on_progress(pct: int):
        if job_id in EXPORT_JOBS:
            EXPORT_JOBS[job_id]["progress"] = pct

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
        EXPORT_JOBS[job_id]["progress"] = 100
        EXPORT_JOBS[job_id]["status"] = "done"
    except Exception as exc:
        EXPORT_JOBS[job_id]["status"] = "error"
        EXPORT_JOBS[job_id]["error"] = str(exc)
    finally:
        if os.path.exists(tmp_video_path):
            os.remove(tmp_video_path)


@app.post("/api/export/annotated-video/start")
async def start_annotated_video_export(
    file: UploadFile = File(...),
    conf: float = Form(0.25),
    iou: float = Form(0.45),
    window_frames: int = Form(30),
    alpha: float = Form(0.70),
):
    raw_bytes = await file.read()
    suffix = Path(file.filename or "upload.mp4").suffix or ".mp4"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(raw_bytes)
        tmp_video_path = tmp.name

    job_id = uuid.uuid4().hex[:12]
    out_path = str(OUTPUTS_DIR / f"export_{job_id}.mp4")
    EXPORT_JOBS[job_id] = {
        "status": "processing",
        "progress": 2,
        "path": out_path,
        "error": None,
    }
    asyncio.create_task(
        asyncio.to_thread(
            _run_export_job,
            job_id,
            tmp_video_path,
            out_path,
            conf,
            iou,
            window_frames,
            alpha,
        )
    )
    return {"jobId": job_id}


@app.get("/api/export/annotated-video/status/{job_id}")
async def get_annotated_video_export_status(job_id: str):
    job = EXPORT_JOBS.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Export job not found.")
    return {
        "status": job["status"],
        "progress": job["progress"],
        "error": job["error"],
    }


@app.get("/api/export/annotated-video/download/{job_id}")
async def download_annotated_video_export(job_id: str):
    job = EXPORT_JOBS.get(job_id)
    if not job or job["status"] != "done" or not os.path.exists(job["path"]):
        raise HTTPException(status_code=404, detail="Exported video not ready.")
    return FileResponse(
        path=job["path"],
        media_type="video/mp4",
        filename="nala-result.mp4",
    )


@app.post("/api/export/annotated-video")
async def export_full_annotated_video(
    file: UploadFile = File(...),
    conf: float = Form(0.25),
    iou: float = Form(0.45),
    window_frames: int = Form(30),
    alpha: float = Form(0.70),
):
    """Processes the full duration of the uploaded video and returns the annotated MP4."""
    raw_bytes = await file.read()
    suffix = Path(file.filename or "upload.mp4").suffix or ".mp4"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(raw_bytes)
        tmp_video_path = tmp.name

    try:
        await asyncio.to_thread(
            _render_full_annotated_video,
            tmp_video_path,
            str(LAST_TRACKED_VIDEO),
            conf,
            iou,
            window_frames,
            alpha,
        )
    finally:
        if os.path.exists(tmp_video_path):
            os.remove(tmp_video_path)

    if not LAST_TRACKED_VIDEO.exists():
        raise HTTPException(status_code=500, detail="Failed to render annotated video.")

    return FileResponse(
        path=str(LAST_TRACKED_VIDEO),
        media_type="video/mp4",
        filename="nala-result.mp4",
    )


@app.get("/api/export/video")
async def export_tracked_video():
    if not LAST_TRACKED_VIDEO.exists():
        raise HTTPException(status_code=404, detail="No tracked video available yet.")
    return FileResponse(
        path=str(LAST_TRACKED_VIDEO),
        media_type="video/mp4",
        filename="nala-tracked-video.mp4",
    )


@app.get("/api/export/log")
async def export_telemetry_log():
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
    writer.writerows(RECENT_LOGS)
    buffer.seek(0)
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
            raw_msg = await websocket.receive_json()
            frame_b64 = raw_msg.get("frame", "")
            conf = float(raw_msg.get("conf", 0.25))
            iou = float(raw_msg.get("iou", 0.45))
            window_frames = max(5, int(raw_msg.get("windowFrames", 30)))
            alpha = float(raw_msg.get("alpha", 0.70))

            if not frame_b64:
                continue
            if "," in frame_b64:
                frame_b64 = frame_b64.split(",", 1)[1]

            img_bytes = base64.b64decode(frame_b64)
            arr = np.frombuffer(img_bytes, dtype=np.uint8)
            frame = cv2.imdecode(arr, cv2.IMREAD_COLOR)
            if frame is None:
                continue

            h, w = frame.shape[:2]
            curr_gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

            results = await asyncio.to_thread(
                model.predict,
                source=frame,
                conf=conf,
                iou=iou,
                imgsz=640,
                verbose=False,
            )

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
                            _x0, _y0, a0 = hist[0]
                            growth = ((area - a0) / max(a0, 1.0)) * 100.0
                            if growth > 5.0:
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
            wind_vec = estimate_smoke_wind(prev_gray, curr_gray, smoke_boxes)
            if wind_vec is not None:
                wind_history.append(wind_vec)

            wind_vx = float(np.mean([v[0] for v in wind_history])) if wind_history else None
            wind_vy = float(np.mean([v[1] for v in wind_history])) if wind_history else None
            # Blend with alpha if available
            _ = alpha
            wind_payload = vector_to_wind(wind_vx, wind_vy)

            t_now = time.perf_counter()
            fps = round(1.0 / max(t_now - t_prev, 1e-4), 1)
            t_prev = t_now
            prev_gray = curr_gray
            frame_idx += 1

            if new_log_event:
                RECENT_LOGS.insert(0, new_log_event)
                del RECENT_LOGS[200:]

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
