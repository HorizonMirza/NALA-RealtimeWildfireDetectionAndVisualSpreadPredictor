# ARCHITECTURE.md — NALA System Architecture

## 1. High-Level Monorepo Architecture

```
NALA-RealtimeWildfireDetectionAndVisualSpreadPredictor/
├── frontend/        # React 19 + Vite + TypeScript + Tailwind CSS (Pop-Art Dashboard)
├── backend/         # FastAPI + WebSocket + ML Inference Engine (models/ weights slot)
├── database/        # PostgreSQL 15+ schema, indexes, and seed scripts
├── documentation/   # PRD, DESIGN, ARCHITECTURE, WORKFLOW, SKILL, DEPLOYMENT, Stitch ref
├── README.md        # Repository overview & quick start
└── AGENTS.md        # Guidelines for AI coding agents working in this repo
```

## 2. Data Flow

```mermaid
flowchart LR
    Drone["Drone Feed / Webcam / Offline Upload"] --> FE["Frontend (React + Canvas 2D)"]
    FE -- "POST /api/detect/upload" --> API["FastAPI Backend"]
    API -- "Inference" --> ML["Trained Model (backend/models/)"]
    API -- "WS /ws/telemetry" --> FE
    API -- "Persist Events" --> DB["PostgreSQL (database/schema.sql)"]
    FE -- "VITE_USE_MOCK=true" --> Mock["Mock Simulation Engine (nalaApi.ts)"]
```

## 3. Frontend Module Boundaries
- `src/services/nalaApi.ts`: Single source of truth for Mock Simulation Mode and live FastAPI/WebSocket calls.
- `src/components/slots/`: Isolated extension points (`ModelArchitectureSlot`, `DetectionParametersSlot`) for post-training integration.
- `src/components/DroneViewport.tsx`: Renders media + DPR-aware Canvas 2D bounding boxes and handles WebM/PNG export via `MediaRecorder` / `toBlob`.

## 4. Backend & Database Integration Points
- **REST Endpoints:** `GET /health`, `POST /api/detect/upload`, `POST /api/export/annotated-video/start`, `GET /api/export/log/{resultId}`, `GET /api/export/video/{resultId}`. Results expire after `RESULT_TTL_MINUTES`.
- **WebSocket:** `WS /ws/telemetry` emitting `TelemetrySnapshot` JSON frames.
- **PostgreSQL Tables:** `patrol_sessions`, `detections`, `wind_readings`, `telemetry_logs`.
