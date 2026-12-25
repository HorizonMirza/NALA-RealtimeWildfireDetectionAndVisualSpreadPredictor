# ARCHITECTURE.md — NALA System Architecture

## 1. High-Level Monorepo Architecture

```text
NALA-RealtimeWildfireDetectionAndVisualSpreadPredictor/
├── .github/workflows/ci.yml              # Tests & builds on every push
├── backend/                              # FastAPI + YOLO26s AI inference server
│   ├── app/
│   │   ├── main.py                       # REST & WebSocket (/ws/frame) API
│   │   ├── detection.py                  # Class names, wind values & IoU tracker
│   │   ├── spread_tracker.py             # Optical Flow wind, video tracking & command-line tool
│   │   └── video_export.py               # Annotated MP4 rendering
│   ├── models/                           # Trained weights folder (auto-downloaded on deploy)
│   ├── tests/                            # Pytest suite (model stubbed)
│   ├── training/                         # Dataset prep, training & evaluation scripts
│   ├── Dockerfile                        # Production container for Railway
│   └── requirements*.txt                 # Pinned dependencies (server, tests, training)
├── frontend/                             # React + Vite Pop-Art web dashboard
│   ├── public/assets/                    # NALA drone mascot, BGM audio & sunburst SVG
│   ├── src/
│   │   ├── components/                   # Header, ControlPanel, DroneViewport, Telemetry, 404
│   │   ├── i18n/translations.ts          # Complete EN / ID dictionary
│   │   ├── services/nalaApi.ts           # WebSocket & REST API client
│   │   ├── types/nala.ts                 # Strict TypeScript interfaces
│   │   ├── utils/soundEffects.ts         # Web Audio API Comic Pop SFX
│   │   ├── App.tsx                       # Routing, theme, export & state orchestration
│   │   └── index.css                     # Pop-Art styles, halftone & page transitions
│   └── vercel.json                       # SPA rewrite rules for Vercel
├── documentation/                        # Project docs & visual guides
│   ├── Manual Book - NALA.pdf            # Official 16-page Vintage Comic Manual Book (ID)
│   ├── MANUAL_BOOK.md                    # Markdown version of the User Manual Book
│   ├── screenshots/                      # HD Retina previews (welcome, 404, live, offline)
│   ├── README.md                         # Documentation index
│   ├── ARCHITECTURE.md                   # System architecture & API contracts
│   ├── DEPLOYMENT.md                     # Local & cloud deployment guide
│   ├── EVALUATION.md                     # Training & accuracy measurement
│   ├── DESIGN.md                         # Comic Pop-Art design system
│   ├── PRD.md                            # Product requirements & scope
│   ├── SKILL.md                          # Frontend & canvas conventions
│   └── WORKFLOW.md                       # Development & model integration phases
├── AGENTS.md                             # Guidelines for AI coding agents
├── LICENSE                               # Copyright & terms of use
└── README.md                             # Project overview
```

### Tech Stack
| Layer | Tools |
|---|---|
| **Frontend** | React 19, Vite 6, TypeScript, Tailwind CSS 3, Canvas 2D |
| **AI & Vision** | PyTorch (CPU), Ultralytics YOLO26s, OpenCV (Optical Flow), NumPy |
| **Backend API** | FastAPI, Uvicorn, WebSockets, Pydantic |
| **Motion & Audio** | Pure CSS Comic Transitions & Web Audio API Pop SFX |
| **Deployment** | Vercel (Frontend) & Railway Docker (Backend) |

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
- `src/components/DroneViewport.tsx`: Renders media + DPR-aware Canvas 2D bounding boxes and handles PNG export (and WebM export in mock mode).

## 4. Backend Integration Points
- **Modules:** `main.py` (API), `detection.py` (class names, wind values, IoU tracker), `spread_tracker.py` (Optical Flow wind, video tracking and command line), `video_export.py` (annotated MP4).
- **Angles:** `degrees` are clockwise from the top of the picture, which counts as north.
- **Spread arrow:** Drawn on every fire, in the direction of the inferred wind. `alpha` (Wind Weight) and the spread window change its length. Without a wind reading it points north at 0 km/h.
- **REST Endpoints:** `GET /health`, `POST /api/detect/upload`, `GET /api/export/log`, `GET /api/export/video`, `POST /api/export/annotated-video`, and the job version used by the website: `POST /api/export/annotated-video/start`, then `GET …/status/{jobId}` and `GET …/download/{jobId}`.
- **WebSocket:** `WS /ws/frame` receives base64 JPEG frames plus slider parameters and replies with `TelemetrySnapshot` JSON. Each connection has its own tracker and wind history.
- **Persistence:** No database. The latest log lives in memory; rendered videos are written to `backend/outputs/`. `GET /api/export/log` and `GET /api/export/video` return the most recent result on the server.
