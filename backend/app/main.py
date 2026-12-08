import asyncio
import csv
import io
import os
import random
from datetime import datetime
from typing import List, Optional

from fastapi import FastAPI, File, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

app = FastAPI(
    title="NALA Wildfire Detection & Visual Spread Predictor API",
    version="0.1.0",
    description="FastAPI + WebSocket backend scaffold ready for trained wildfire/smoke detection weights.",
)

cors_origins = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in cors_origins if origin.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class BBox(BaseModel):
    x: float
    y: float
    width: float
    height: float


class DetectionBox(BaseModel):
    id: str
    label: str
    classType: str  # "fire" | "smoke"
    confidence: float
    bbox: BBox
    tag: Optional[str] = None


class UploadDetectionResponse(BaseModel):
    detections: List[DetectionBox]
    message: str


# In-memory telemetry log buffer (replace with PostgreSQL repository once DB is live)
RECENT_LOGS = [
    {
        "timestamp": "14:35:14",
        "severity": "FIRE",
        "confidence": "92%",
        "sector": "B4",
        "message": "FIRE #01 [92%] HOTSPOT LOCK",
    },
    {
        "timestamp": "14:35:10",
        "severity": "SMOKE",
        "confidence": "81%",
        "sector": "B4",
        "message": "SMOKE #02 [81%] PLUME DRIFT NE",
    },
]


@app.get("/health")
async def health_check():
    weights_path = os.getenv("MODEL_WEIGHTS_PATH", "models/best.pt")
    return {
        "status": "ok",
        "service": "nala-backend",
        "model_loaded": os.path.exists(weights_path),
        "weights_path": weights_path,
    }


@app.post("/api/detect/upload", response_model=UploadDetectionResponse)
async def detect_upload(file: UploadFile = File(...)):
    """
    Placeholder inference endpoint.
    TODO: Load trained model from backend/models/ and run real inference on uploaded bytes.
    """
    _content = await file.read()
    detections = [
        DetectionBox(
            id="02",
            label="SMOKE",
            classType="smoke",
            confidence=0.81,
            bbox=BBox(x=0.16, y=0.09, width=0.41, height=0.44),
        ),
        DetectionBox(
            id="01",
            label="FIRE",
            classType="fire",
            confidence=0.92,
            bbox=BBox(x=0.56, y=0.55, width=0.25, height=0.31),
            tag="HOTSPOT!",
        ),
    ]
    return UploadDetectionResponse(
        detections=detections,
        message=f"PROCESSED {file.filename or 'MEDIA'} (PLACEHOLDER INFERENCE)",
    )


@app.get("/api/export/log")
async def export_telemetry_log():
    buffer = io.StringIO()
    writer = csv.DictWriter(
        buffer, fieldnames=["timestamp", "severity", "confidence", "sector", "message"]
    )
    writer.writeheader()
    writer.writerows(RECENT_LOGS)
    buffer.seek(0)
    return StreamingResponse(
        iter([buffer.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=nala-telemetry-log.csv"},
    )


@app.websocket("/ws/telemetry")
async def telemetry_websocket(websocket: WebSocket):
    """
    Real-time telemetry & detection WebSocket stream matching frontend TelemetrySnapshot contract.
    """
    await websocket.accept()
    active_hotspots = 27
    total_events = 347
    wind_deg = 45
    wind_speed = 18

    try:
        while True:
            wind_deg = (wind_deg + random.randint(-6, 6)) % 360
            wind_speed = max(10, min(34, wind_speed + random.randint(-2, 2)))
            total_events += 1
            fire_conf = round(random.uniform(0.86, 0.96), 2)
            smoke_conf = round(random.uniform(0.75, 0.89), 2)
            now_str = datetime.now().strftime("%H:%M:%S")

            payload = {
                "activeHotspots": active_hotspots,
                "totalEvents": total_events,
                "riskLevel": "EXTREME" if fire_conf > 0.88 else "HIGH",
                "fps": 30,
                "resolution": "1080P",
                "wind": {
                    "directionLabel": "NE",
                    "degrees": wind_deg,
                    "speedKmh": wind_speed,
                    "spreadRisk": "EXTREME" if wind_speed >= 24 else "HIGH",
                },
                "detections": [
                    {
                        "id": "02",
                        "label": "SMOKE",
                        "classType": "smoke",
                        "confidence": smoke_conf,
                        "bbox": {"x": 0.16, "y": 0.09, "width": 0.41, "height": 0.44},
                    },
                    {
                        "id": "01",
                        "label": "FIRE",
                        "classType": "fire",
                        "confidence": fire_conf,
                        "bbox": {"x": 0.56, "y": 0.55, "width": 0.25, "height": 0.31},
                        "tag": "HOTSPOT!",
                    },
                ],
                "newLogEvent": {
                    "id": f"ws-{total_events}",
                    "timestamp": now_str,
                    "severity": "fire",
                    "message": f"FIRE #01 [{int(fire_conf * 100)}%] LIVE BACKEND STREAM",
                    "confidence": fire_conf,
                    "sector": "B4",
                },
            }
            await websocket.send_json(payload)
            await asyncio.sleep(2.5)
    except WebSocketDisconnect:
        return
