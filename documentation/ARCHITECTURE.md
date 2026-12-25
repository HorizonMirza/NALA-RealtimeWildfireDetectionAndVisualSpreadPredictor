# ARCHITECTURE.md — NALA System Architecture

## 1. High-Level Monorepo Architecture

```
NALA-RealtimeWildfireDetectionAndVisualSpreadPredictor/
├── .github/         # CI workflow: tests & builds on every push
├── frontend/        # React 19 + Vite + TypeScript + Tailwind CSS (Pop-Art Dashboard)
├── backend/         # FastAPI + WebSocket + ML Inference Engine (models/ weights slot)
├── documentation/   # Manual Book (PDF), PRD, ARCHITECTURE, DESIGN, DEPLOYMENT, EVALUATION
├── README.md        # Project overview & results
├── LICENSE          # Copyright & terms of use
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
- `src/services/nalaApi.ts`: Single source of truth for Mock Simulation Mode and live FastAPI/WebSocket calls. Components never contain backend URLs.
- `src/types/nala.ts`: Must match the Pydantic models and `/ws/frame` payload in `backend/app/main.py`, and the wind values in `backend/app/detection.py`.
- `src/components/slots/`: Isolated extension point (`DetectionParametersSlot`) for the detection and spread parameters.
- `src/components/DroneViewport.tsx`: Renders media + DPR-aware Canvas 2D bounding boxes and handles PNG export (and WebM export in mock mode).

## 4. Backend Integration Points
- **Modules:** `main.py` (API), `detection.py` (class names, wind values, IoU tracker), `spread_tracker.py` (Optical Flow wind, video tracking and command line), `video_export.py` (annotated MP4).
- **Angles:** `degrees` are clockwise from the top of the picture, which counts as north.
- **Spread arrow:** Drawn on every fire, in the direction of the inferred wind. `alpha` (Wind Weight) and the spread window change its length. Without a wind reading it points north at 0 km/h.
- **REST Endpoints:** `GET /health`, `POST /api/detect/upload`, `GET /api/export/log`, `GET /api/export/video`, `POST /api/export/annotated-video`, and the job version used by the website: `POST /api/export/annotated-video/start`, then `GET …/status/{jobId}` and `GET …/download/{jobId}`.
- **WebSocket:** `WS /ws/frame` receives base64 JPEG frames plus slider parameters and replies with `TelemetrySnapshot` JSON. Each connection has its own tracker and wind history.
- **Persistence:** No database. The latest log lives in memory; rendered videos are written to `backend/outputs/`. `GET /api/export/log` and `GET /api/export/video` return the most recent result on the server.
