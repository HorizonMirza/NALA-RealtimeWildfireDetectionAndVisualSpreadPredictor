# ARCHITECTURE.md — NALA System Architecture

## 1. High-Level Monorepo Architecture

```
NALA-RealtimeWildfireDetectionAndVisualSpreadPredictor/
├── frontend/        # React 19 + Vite + TypeScript + Tailwind CSS (Pop-Art Dashboard)
├── backend/         # FastAPI + WebSocket + ML Inference Engine (models/ weights slot)
├── documentation/   # PRD, DESIGN, ARCHITECTURE, WORKFLOW, SKILL, DEPLOYMENT, EVALUATION
├── README.md        # Repository overview & quick start
└── AGENTS.md        # Guidelines for AI coding agents working in this repo
```

## 2. Data Flow

```mermaid
flowchart LR
    Drone["Drone Feed / Webcam / Offline Upload"] --> FE["Frontend (React + Canvas 2D)"]
    FE -- "POST /api/detect/upload" --> API["FastAPI Backend"]
    API -- "Inference" --> ML["Trained Model (backend/models/)"]
    FE -- "WS /ws/frame (frames + parameters)" --> API
    API -- "WS /ws/frame (TelemetrySnapshot)" --> FE
    FE -- "VITE_USE_MOCK=true" --> Mock["Mock Simulation Engine (nalaApi.ts)"]
```

## 3. Frontend Module Boundaries
- `src/services/nalaApi.ts`: Single source of truth for Mock Simulation Mode and live FastAPI/WebSocket calls.
- `src/components/slots/`: Isolated extension point (`DetectionParametersSlot`) for the detection and spread parameters.
- `src/utils/direction.ts`: Turns picture angles into compass points, with the top of the picture as north.
- `src/components/StatusBanner.tsx`: Shows connection problems and errors over the viewport.
- `src/components/DroneViewport.tsx`: Renders media + DPR-aware Canvas 2D bounding boxes and handles PNG export (and WebM export in mock mode).

## 4. Backend Integration Points
- **Modules:** `main.py` (API), `spread_engine.py` (tracking, wind and spread), `spread_tracker.py` (YOLO adapter and command line), `video_export.py` (annotated MP4), `limits.py` (rate limits).
- **Angles:** `degrees` are clockwise from the top of the picture. They are shown as compass points with the top of the picture as north, because NALA does not know which way the camera faces.
- **Limits:** Uploads and exports are limited per client and minute (`429`), the export queue is bounded (`503`), and live sessions are capped (`{"error", "code": "busy"}`, then close code 1013). See `backend/.env.example`.
- **REST Endpoints:** `GET /health`, `POST /api/detect/upload`, `POST /api/export/annotated-video/start`, `GET /api/export/log/{resultId}`, `GET /api/export/video/{resultId}`.
- **WebSocket:** `WS /ws/frame` receives base64 JPEG frames plus slider parameters and replies with `TelemetrySnapshot` JSON.
- **Persistence:** No database. Tracking state and result logs live in memory; rendered videos are written to `backend/outputs/`. Results expire after `RESULT_TTL_MINUTES` (default 30).
