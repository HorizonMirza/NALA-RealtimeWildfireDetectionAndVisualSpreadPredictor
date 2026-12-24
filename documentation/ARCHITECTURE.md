# ARCHITECTURE.md — NALA System Architecture

## 1. High-Level Monorepo Architecture

```
NALA-RealtimeWildfireDetectionAndVisualSpreadPredictor/
├── frontend/        # React 19 + Vite + TypeScript + Tailwind CSS (Pop-Art Dashboard)
├── backend/         # FastAPI + WebSocket + ML Inference Engine (models/ weights slot)
├── documentation/   # PRD, DESIGN, ARCHITECTURE, WORKFLOW, SKILL, DEPLOYMENT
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
- `src/components/DroneViewport.tsx`: Renders media + DPR-aware Canvas 2D bounding boxes and handles WebM/PNG export via `MediaRecorder` / `toBlob`.

## 4. Backend Integration Points
- **REST Endpoints:** `GET /health`, `POST /api/detect/upload`, `POST /api/export/annotated-video/start`, `GET /api/export/log/{resultId}`, `GET /api/export/video/{resultId}`.
- **WebSocket:** `WS /ws/frame` receives base64 JPEG frames plus slider parameters and replies with `TelemetrySnapshot` JSON.
- **Persistence:** No database. Tracking state and result logs live in memory; rendered videos are written to `backend/outputs/`. Results expire after `RESULT_TTL_MINUTES` (default 30).
