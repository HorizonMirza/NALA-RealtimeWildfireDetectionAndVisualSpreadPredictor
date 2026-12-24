import asyncio
import base64
import contextlib
import csv
import io
import logging
import os
import shutil
import tempfile
import threading
import time
import urllib.request
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import cv2
import numpy as np
from dotenv import load_dotenv
from fastapi import (
    Depends,
    FastAPI,
    File,
    Form,
    HTTPException,
    Request,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel

from app.limits import RateLimiter, SlotCounter, client_ip
from app.spread_engine import SpreadEngine, vector_to_spread, vector_to_wind
from app.spread_tracker import detections_from_result, process_video_with_spread
from app.video_export import render_annotated_video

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

# The API is public, so each client gets a share of the CPU. The per-client numbers leave
# room for a class or office that shares one address.
upload_limiter = RateLimiter(int(os.getenv("UPLOADS_PER_MINUTE", "60")), window_seconds=60)
export_limiter = RateLimiter(int(os.getenv("EXPORTS_PER_MINUTE", "6")), window_seconds=60)
live_slots = SlotCounter(
    total=int(os.getenv("MAX_LIVE_SESSIONS", "30")),
    per_client=int(os.getenv("MAX_LIVE_SESSIONS_PER_CLIENT", "10")),
)
MAX_PENDING_EXPORTS = int(os.getenv("MAX_PENDING_EXPORTS", "10"))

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
    "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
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


def limit_uploads(request: Request) -> None:
    if not upload_limiter.allow(client_ip(request)):
        raise HTTPException(status_code=429, detail="Too many uploads. Try again in a minute.")


def limit_exports(request: Request) -> None:
    pending = sum(1 for result in RESULTS.values() if result["status"] == "processing")
    if pending >= MAX_PENDING_EXPORTS:
        raise HTTPException(status_code=503, detail="The server is busy. Try again in a few minutes.")
    if not export_limiter.allow(client_ip(request)):
        raise HTTPException(status_code=429, detail="Too many exports. Try again in a minute.")


def detect_objects(model, frame, conf: float, iou: float):
    results = predict_frame(model, frame, conf, iou)
    return detections_from_result(results[0], model.names) if results else []


def _label(cls_type: str) -> str:
    return "FIRE" if cls_type == "fire" else "SMOKE"


def _bbox(box, w: int, h: int) -> BBox:
    x1, y1, x2, y2 = box
    return BBox(
        x=max(0.0, x1 / w),
        y=max(0.0, y1 / h),
        width=max(0.001, (x2 - x1) / w),
        height=max(0.001, (y2 - y1) / h),
    )


def _still_frame_boxes(detections, frame) -> List[DetectionBox]:
    h, w = frame.shape[:2]
    return [
        DetectionBox(
            id=f"{idx:02d}",
            label=_label(det.cls_type),
            classType=det.cls_type,
            confidence=round(det.score, 3),
            bbox=_bbox(det.box, w, h),
            tag="HOTSPOT!" if det.cls_type == "fire" else None,
        )
        for idx, det in enumerate(detections, start=1)
    ]


@app.post("/api/detect/upload", response_model=UploadDetectionResponse, dependencies=[Depends(limit_uploads)])
def detect_upload(
    file: UploadFile = File(...),
    conf: float = Form(0.25),
    iou: float = Form(0.45),
    window_frames: int = Form(30),
    alpha: float = Form(0.70),
):
    if (file.size or 0) > MAX_UPLOAD_BYTES:
        raise _upload_too_large()
    model = get_model()
    filename = file.filename or "upload"
    content_type = (file.content_type or "").lower()
    is_video = content_type.startswith("video/") or filename.lower().endswith(
        (".mp4", ".mov", ".avi", ".mkv", ".webm")
    )
    if is_video:
        return _detect_video(model, file, filename, conf, iou, window_frames, alpha)
    return _detect_image(model, file, filename, conf, iou)


def _detect_image(model, file: UploadFile, filename: str, conf: float, iou: float) -> UploadDetectionResponse:
    data = np.frombuffer(file.file.read(), dtype=np.uint8)
    img = cv2.imdecode(data, cv2.IMREAD_COLOR) if data.size else None
    if img is None:
        raise HTTPException(status_code=400, detail="Could not decode uploaded image.")

    now_str = datetime.now().strftime("%H:%M:%S")
    detections = _still_frame_boxes(detect_objects(model, img, conf, iou), img)
    logs = [
        LogEntry(
            id=f"img-{int(time.time() * 1000)}-{idx}",
            timestamp=now_str,
            timestampSec=0.0,
            frameId=0,
            trackId=idx,
            className=det.classType.capitalize(),
            severity=det.classType,
            message=f"{det.label} #{det.id} [{int(det.confidence * 100)}%] DETECTED",
            confidence=det.confidence,
        )
        for idx, det in enumerate(detections, start=1)
    ]
    return UploadDetectionResponse(
        detections=detections,
        logs=logs,
        expandingHotspots=0,  # Growth cannot be seen in a single photo
        totalEvents=len(detections),
        wind=vector_to_wind(None),
        hasTrackedVideo=False,
        resultId=_new_result(status="done", progress=100, logs=[entry.model_dump() for entry in logs]),
        message=f"YOLO26s DETECTED {len(detections)} OBJECT(S) IN {filename.upper()}",
    )


def _detect_video(
    model, file: UploadFile, filename: str, conf: float, iou: float, window_frames: int, alpha: float
) -> UploadDetectionResponse:
    tmp_video_path = _save_upload_to_temp(file)
    tmp_json_path = f"{tmp_video_path}.json"
    result_id = _new_result(status="processing", progress=2)
    result = RESULTS[result_id]
    try:
        cap = cv2.VideoCapture(tmp_video_path)
        ok, first_frame = cap.read()
        cap.release()
        if not ok or first_frame is None:
            raise HTTPException(status_code=400, detail="Could not decode uploaded video.")

        alert_records = process_video_with_spread(
            model_path=str(WEIGHTS_PATH),
            video_path=tmp_video_path,
            output_video_path=result["path"],
            output_json_path=tmp_json_path,
            conf=conf,
            iou=iou,
            window_frames=window_frames,
            alpha=alpha,
        )

        now_str = datetime.now().strftime("%H:%M:%S")
        logs = [
            LogEntry(
                id=f"vid-{idx}",
                timestamp=now_str,
                timestampSec=rec["timestamp_sec"],
                frameId=rec["frame_id"],
                trackId=rec["track_id"],
                className=rec["class_name"].capitalize(),
                severity=rec["class_name"],
                message=f"{rec['class_name'].upper()} #{rec['track_id']:02d} [{rec['status'].upper()}]",
                confidence=rec["confidence"],
            )
            for idx, rec in enumerate(alert_records)
        ]
        last_wind = next(
            ((rec["wind_vx"], rec["wind_vy"]) for rec in reversed(alert_records) if rec["wind_vx"] is not None),
            None,
        )
        result.update(
            status="done", progress=100, finished_at=time.time(), logs=[entry.model_dump() for entry in logs]
        )
        return UploadDetectionResponse(
            detections=_still_frame_boxes(detect_objects(model, first_frame, conf, iou), first_frame),
            logs=list(reversed(logs))[:100],
            expandingHotspots=len({rec["track_id"] for rec in alert_records if rec["status"] == "Expanding"}),
            totalEvents=len(alert_records),
            wind=vector_to_wind(last_wind),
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


def _run_export_job(
    job_id: str,
    tmp_video_path: str,
    out_video_path: str,
    conf: float,
    iou: float,
    window_frames: int,
    alpha: float,
    heading: Optional[float],
):
    job = RESULTS[job_id]

    def on_progress(pct: int):
        job["progress"] = pct

    try:
        model = get_model()
        render_annotated_video(
            lambda frame: detect_objects(model, frame, conf, iou),
            tmp_video_path,
            out_video_path,
            window_frames,
            alpha,
            heading,
            progress_cb=on_progress,
        )
        job.update(status="done", progress=100, finished_at=time.time())
    except Exception as exc:
        logger.exception("Video export failed")
        Path(out_video_path).unlink(missing_ok=True)
        job.update(status="error", error=str(exc), finished_at=time.time())
    finally:
        if os.path.exists(tmp_video_path):
            os.remove(tmp_video_path)


@app.post("/api/export/annotated-video/start", dependencies=[Depends(limit_exports)])
def start_annotated_video_export(
    file: UploadFile = File(...),
    conf: float = Form(0.25),
    iou: float = Form(0.45),
    window_frames: int = Form(30),
    alpha: float = Form(0.70),
    heading: Optional[float] = Form(None),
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
        heading,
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


@app.post("/api/export/annotated-video", dependencies=[Depends(limit_exports)])
def export_full_annotated_video(
    file: UploadFile = File(...),
    conf: float = Form(0.25),
    iou: float = Form(0.45),
    window_frames: int = Form(30),
    alpha: float = Form(0.70),
    heading: Optional[float] = Form(None),
):
    """Processes the full duration of the uploaded video and returns the annotated MP4."""
    tmp_video_path = _save_upload_to_temp(file)
    job_id = _new_result(status="processing", progress=2)
    _run_export_job(job_id, tmp_video_path, RESULTS[job_id]["path"], conf, iou, window_frames, alpha, heading)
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


def _decode_frame(frame_b64: str):
    """Decodes a base64 image or data URL; returns None when it is empty or not an image."""
    img_bytes = base64.b64decode(frame_b64.split(",", 1)[-1])
    if not img_bytes:
        return None
    return cv2.imdecode(np.frombuffer(img_bytes, dtype=np.uint8), cv2.IMREAD_COLOR)


@app.websocket("/ws/frame")
async def live_frame_inference(websocket: WebSocket):
    """
    Receives base64 JPEG frames (webcam or uploaded video) plus slider parameters and answers
    each one with normalized boxes, predicted spread and telemetry. State is per connection.
    """
    await websocket.accept()
    ip = client_ip(websocket)
    if not live_slots.acquire(ip):
        await websocket.send_json({"error": "The server is busy.", "code": "busy"})
        await websocket.close(code=1013)
        return
    try:
        await _serve_live_session(websocket)
    except WebSocketDisconnect:
        pass
    finally:
        live_slots.release(ip)


async def _serve_live_session(websocket: WebSocket) -> None:
    model = await asyncio.to_thread(get_model)
    engine = SpreadEngine()
    session_id = uuid.uuid4().hex[:8]  # Keeps log IDs unique when the browser reconnects
    frame_idx = 0
    total_events = 0
    t_start = t_prev = time.perf_counter()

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
            await websocket.send_json({"error": "Could not decode frame.", "code": "bad_frame"})
            continue

        def analyse():
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            return engine.update(gray, detect_objects(model, frame, conf, iou), window_frames, alpha)

        try:
            analysis = await asyncio.to_thread(analyse)
        except Exception:
            logger.exception("Live inference failed")
            await websocket.send_json({"error": "Inference failed.", "code": "inference_failed"})
            continue

        h, w = frame.shape[:2]
        detections_payload: List[Dict[str, Any]] = []
        new_log_event = None
        for det in analysis.detections:
            tag = None
            if det.cls_type == "fire":
                tag = "HOTSPOT!" if det.growth_pct is None else "EXPANDING" if det.expanding else None
            detections_payload.append(
                {
                    "id": f"{det.track_id:02d}",
                    "label": _label(det.cls_type),
                    "classType": det.cls_type,
                    "confidence": round(det.score, 3),
                    "bbox": _bbox(det.box, w, h).model_dump(),
                    "tag": tag,
                    "spread": vector_to_spread(det.spread),
                }
            )
            total_events += 1
            new_log_event = {
                "id": f"live-{session_id}-{total_events}",
                "timestamp": datetime.now().strftime("%H:%M:%S"),
                "timestampSec": round(time.perf_counter() - t_start, 2),
                "frameId": frame_idx,
                "trackId": det.track_id,
                "className": det.cls_type.capitalize(),
                "severity": det.cls_type,
                "message": f"{_label(det.cls_type)} #{det.track_id:02d} [{int(det.score * 100)}%]",
                "confidence": round(det.score, 3),
            }

        wind_payload = vector_to_wind(analysis.wind)
        t_now = time.perf_counter()
        fps = round(1.0 / max(t_now - t_prev, 1e-4), 1)
        t_prev = t_now
        frame_idx += 1

        await websocket.send_json(
            {
                "activeHotspots": sum(1 for det in analysis.detections if det.expanding),
                "totalEvents": total_events,
                "riskLevel": wind_payload["spreadRisk"],
                "fps": fps,
                "resolution": f"{w}x{h}",
                "wind": wind_payload,
                "detections": detections_payload,
                "newLogEvent": new_log_event,
            }
        )
