import asyncio
import base64
import csv
import io
import json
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

from app.detection import IouTracker, normalize_class, vector_to_wind
from app.spread_tracker import estimate_smoke_wind, process_video_with_spread
from app.video_export import render_full_annotated_video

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


def _scores(results) -> List[float]:
    """Unrounded confidence of every box in a single-picture prediction."""
    if not results or results[0].boxes is None:
        return []
    return [float(score) for score in results[0].boxes.conf.cpu().numpy()]


def _to_detection_boxes(results, names, width: int, height: int) -> List[DetectionBox]:
    """Turns a single-picture prediction into boxes with positions from 0 to 1."""
    scores = _scores(results)
    if not scores:
        return []
    boxes = results[0].boxes
    detections = []
    for idx, (xyxy, score, cls_id) in enumerate(
        zip(boxes.xyxy.cpu().numpy(), scores, boxes.cls.int().cpu().tolist()), start=1
    ):
        x1, y1, x2, y2 = xyxy
        cls_type = normalize_class(str(names[cls_id]))
        detections.append(
            DetectionBox(
                id=f"{idx:02d}",
                label="FIRE" if cls_type == "fire" else "SMOKE",
                classType=cls_type,
                confidence=round(score, 3),
                bbox=BBox(
                    x=max(0.0, float(x1) / width),
                    y=max(0.0, float(y1) / height),
                    width=max(0.001, float(x2 - x1) / width),
                    height=max(0.001, float(y2 - y1) / height),
                ),
                tag="HOTSPOT!" if cls_type == "fire" else None,
            )
        )
    return detections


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
        detections = _to_detection_boxes(results, model.names, w, h)
        logs = [
            LogEntry(
                id=f"img-{int(time.time() * 1000)}-{idx}",
                timestamp=now_str,
                timestampSec=0.0,
                frameId=0,
                trackId=idx,
                className="Fire" if det.classType == "fire" else "Smoke",
                severity=det.classType,
                message=f"{det.label} #{det.id} [{int(score * 100)}%] DETECTED",
                confidence=det.confidence,
            )
            for idx, (det, score) in enumerate(zip(detections, _scores(results)), start=1)
        ]

        RECENT_LOGS[:] = [entry.model_dump() for entry in logs]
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

        RECENT_LOGS[:] = [entry.model_dump() for entry in logs]

        # Run single-frame detection on first frame for initial canvas boxes
        detections = []
        cap = cv2.VideoCapture(tmp_video_path)
        ok, first_frame = cap.read()
        cap.release()
        if ok and first_frame is not None:
            fh, fw = first_frame.shape[:2]
            res = model.predict(source=first_frame, conf=conf, iou=iou, verbose=False)
            detections = _to_detection_boxes(res, model.names, fw, fh)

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
        render_full_annotated_video(
            get_model(),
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
            render_full_annotated_video,
            await asyncio.to_thread(get_model),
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
    tracker = IouTracker()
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
            # "alpha" is also sent, but only the browser uses it (length of the spread arrow)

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
            tracker.start_frame()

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
                    track_id = tracker.assign(box_tuple)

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

            # Farneback Optical Flow Wind Estimation
            wind_vec = estimate_smoke_wind(prev_gray, curr_gray, smoke_boxes)
            if wind_vec is not None:
                wind_history.append(wind_vec)

            wind_vx = float(np.mean([v[0] for v in wind_history])) if wind_history else None
            wind_vy = float(np.mean([v[1] for v in wind_history])) if wind_history else None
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
