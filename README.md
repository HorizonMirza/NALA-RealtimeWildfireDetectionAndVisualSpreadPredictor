# NALA — Realtime Wildfire Detection & Visual Spread Predictor

**NALA** is a **Classic American Comic Book Pop-Art** aerial drone surveillance dashboard for real-time wildfire & smoke detection, wind vector estimation, visual fire spread prediction, and structured telemetry export.

Powered by **YOLO26s** (`Ultralytics`) + **Farneback Optical Flow** (`OpenCV`) on a **FastAPI + WebSocket** backend, paired with a responsive **React + TypeScript + Tailwind CSS** frontend.

---

## Key Features

- **Real-Time Live Stream (`/ws/frame`)**: Streams browser webcam/drone frames to FastAPI for live `FIRE` & `SMOKE` bounding boxes, expanding hotspot tracking, and inferred wind vectors.
- **Offline Photo & Video Analysis**:
  - Instant single-image detection (`POST /api/detect/upload`).
  - Real-time synced bounding boxes & spread vectors while playing or scrubbing uploaded videos.
  - **Save Result**: Downloads annotated high-res `.png` (for photos) or **full-duration** analyzed `.mp4` with bounding boxes, risk cones, and wind HUD (`POST /api/export/annotated-video`), named `Nala - HH.MM - D Month YYYY.<ext>`.
  - **Export Result**: Downloads structured detection logs as `Nala - HH.MM - D Month YYYY.csv`.
- **Interactive Detection Controls**: Live sliders for `Confidence`, `IoU Threshold`, `Spread Window (Frames)`, and `Wind Weight (α)` with a one-click **Reset Default** button (`0.25 / 0.45 / 30F / 0.70`).
- **Bilingual UI (EN / ID), Dark & Light Mode, Audio & SFX**: Complete English/Indonesian localization (including canvas overlays, compass directions, tooltips, and toasts), smooth Dark/Light morph, toggleable background music, and Comic Pop button click SFX.
- **Responsive Layout**: Adapts cleanly across Desktop (`100vh` Cinema Wide), Tablet (2-column), and Mobile (camera-first single column).
- **Zero-Backend Mock Mode**: Set `VITE_USE_MOCK=true` to run the full UI offline with realistic simulated telemetry.

---

## Repository Structure

```text
NALA-RealtimeWildfireDetectionAndVisualSpreadPredictor/
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py                  # FastAPI + WebSocket (/ws/frame) + full-duration video export
│   │   └── spread_tracker.py        # YOLO26s + Farneback Optical Flow spread & wind engine
│   ├── models/
│   │   └── README.md                # Instructions & link for yolo26s_best.pt (gitignored)
│   ├── training/
│   │   ├── prepare_dataset.py       # Dataset preparation utilities
│   │   ├── train_ultralytics.py     # YOLO training script
│   │   └── train_faster_rcnn.py     # Faster R-CNN baseline training script
│   ├── .env.example                 # Backend environment template
│   └── requirements.txt             # Python dependencies
├── frontend/
│   ├── public/
│   │   └── assets/                  # nala-logo.png, sunburst-bg.svg, bgm.mp3
│   ├── src/
│   │   ├── components/
│   │   │   ├── slots/
│   │   │   │   ├── DetectionParametersSlot.tsx
│   │   │   │   └── ModelArchitectureSlot.tsx
│   │   │   ├── ComicToast.tsx
│   │   │   ├── ControlPanel.tsx
│   │   │   ├── DroneViewport.tsx
│   │   │   ├── HeaderBanner.tsx
│   │   │   ├── MissionBriefingModal.tsx
│   │   │   ├── NotFoundPage.tsx
│   │   │   └── TelemetryPanel.tsx
│   │   ├── i18n/translations.ts     # Complete EN / ID dictionary
│   │   ├── services/nalaApi.ts      # Centralized REST, WebSocket, export & Mock layer
│   │   ├── types/nala.ts            # Shared TypeScript interfaces
│   │   ├── utils/soundEffects.ts    # Web Audio Comic Pop SFX synthesizer
│   │   ├── App.tsx                  # Routing (/welcome, /app, 404) & dashboard state
│   │   ├── index.css                # Pop-Art design tokens, themes & animations
│   │   └── main.tsx                 # React entrypoint
│   ├── .env.example                 # Frontend environment template
│   └── package.json
├── database/
│   ├── schema.sql                   # PostgreSQL 15+ schema
│   ├── seed.sql                     # Initial seed data
│   └── README.md
├── documentation/                   # PRD, DESIGN, ARCHITECTURE, DEPLOYMENT, WORKFLOW, SKILL
├── AGENTS.md                        # Repository rules & conventions
└── README.md
```

---

## Quick Start

### 1. Backend Setup (FastAPI + YOLO26s)

```bash
cd backend
python -m venv .venv

# Windows (PowerShell)
.\.venv\Scripts\Activate.ps1
# macOS / Linux
# source .venv/bin/activate

pip install -r requirements.txt
```

Download the trained weights into `backend/models/yolo26s_best.pt`:

```bash
curl -L -o models/yolo26s_best.pt \
  https://huggingface.co/nvalliant/wildfire-detection-weights/resolve/main/yolo26s_best.pt
```

Create `backend/.env` from `backend/.env.example`, then start the API server:

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Verify health at `http://localhost:8000/health` (should return `"status": "ok"` and `"weights_exists": true`).

---

### 2. Frontend Setup (React + Vite)

```bash
cd frontend
npm install
```

Create `frontend/.env` from `frontend/.env.example`:

```env
VITE_USE_MOCK=false
VITE_API_BASE_URL=http://localhost:8000
VITE_WS_URL=ws://localhost:8000/ws/frame
```

> Tip: Set `VITE_USE_MOCK=true` if you want to preview the dashboard without running the Python backend.

Start the development server:

```bash
npm run dev
```

Open **`http://localhost:5173/welcome`** (Cover) or **`http://localhost:5173/app`** (Dashboard).

---

## API & WebSocket Endpoints

| Method / Protocol | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/health` | Backend health check & model weights availability |
| `WS` | `/ws/frame` | Real-time frame inference (live webcam & synced offline video playback) |
| `POST` | `/api/detect/upload` | Single-image / video detection with `conf`, `iou`, `window_frames`, `alpha` |
| `POST` | `/api/export/annotated-video` | Renders full-duration annotated `.mp4` with bounding boxes, spread cones & wind HUD |
| `GET` | `/api/export/video` | Downloads the last rendered annotated `.mp4` |
| `GET` | `/api/export/log` | Downloads recent telemetry detection events as `.csv` |

---

## Documentation

See [`documentation/README.md`](./documentation/README.md) for the complete specification suite:
- [`PRD.md`](./documentation/PRD.md) — Product requirements & user flows
- [`DESIGN.md`](./documentation/DESIGN.md) — Pop-Art visual system & tokens
- [`ARCHITECTURE.md`](./documentation/ARCHITECTURE.md) — System architecture & data contracts
- [`DEPLOYMENT.md`](./documentation/DEPLOYMENT.md) — Production deployment guide
- [`WORKFLOW.md`](./documentation/WORKFLOW.md) — Development workflow
- [`SKILL.md`](./documentation/SKILL.md) — Engineering standards & checklists
