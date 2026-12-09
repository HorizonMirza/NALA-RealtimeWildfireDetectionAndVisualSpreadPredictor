# NALA — Realtime Wildfire Detection & Visual Spread Predictor

[![Live Demo](https://img.shields.io/badge/Live%20Demo-nala--wildfire.vercel.app-D93829?style=for-the-badge&logo=vercel&logoColor=white)](https://nala-wildfire.vercel.app)
[![Backend API](https://img.shields.io/badge/Backend%20API-Railway%20Live-2563EB?style=for-the-badge&logo=railway&logoColor=white)](https://nala-realtimewildfiredetectionandvisualspreadpre-production.up.railway.app/health)
[![React](https://img.shields.io/badge/React_18-TypeScript-FACC15?style=for-the-badge&logo=react&logoColor=111111)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-YOLO26s%20%2B%20OpenCV-111111?style=for-the-badge&logo=fastapi&logoColor=FACC15)](https://fastapi.tiangolo.com/)

**NALA** is a **Classic American Comic Book Pop-Art** aerial drone surveillance dashboard for real-time wildfire & smoke detection, wind vector estimation, visual fire spread prediction, and structured telemetry export.

Powered by **YOLO26s** (`Ultralytics`) + **Farneback Optical Flow** (`OpenCV`) on a **FastAPI + WebSocket** backend deployed on **Railway**, paired with a responsive **React + TypeScript + Tailwind CSS** frontend deployed on **Vercel**.

---

## Live Deployment

| Service | Platform | URL |
| :--- | :--- | :--- |
| **Web Application (Cover)** | Vercel | [https://nala-wildfire.vercel.app/welcome](https://nala-wildfire.vercel.app/welcome) |
| **Web Application (Dashboard)** | Vercel | [https://nala-wildfire.vercel.app/app](https://nala-wildfire.vercel.app/app) |
| **Inference API (`/health`)** | Railway (Docker) | [https://nala-realtimewildfiredetectionandvisualspreadpre-production.up.railway.app/health](https://nala-realtimewildfiredetectionandvisualspreadpre-production.up.railway.app/health) |
| **User Manual Book (ID)** | Repository | [`documentation/MANUAL_BOOK.md`](./documentation/MANUAL_BOOK.md) |

---

## Key Features

- **Real-Time Live Stream (`WS /ws/frame`)**: Streams browser webcam/drone frames to FastAPI for live `FIRE` & `SMOKE` bounding boxes, expanding hotspot tracking, and inferred wind vectors.
- **Offline Photo & Video Analysis**:
  - Instant single-image detection (`POST /api/detect/upload`) with automatic debounced re-detection when adjusting `Confidence` or `IoU Threshold`.
  - Real-time synced bounding boxes & spread vectors while playing or scrubbing uploaded videos, with pixel-accurate `object-cover` mapping for any aspect ratio (16:9, 4:3, square, or portrait).
  - **Save Result**: Downloads annotated high-res `.png` (for photos) or **full-duration** analyzed `.mp4` with bounding boxes, spread risk cones, and wind HUD (`POST /api/export/annotated-video`), named `Nala - HH.MM - D Month YYYY.<ext>`.
  - **Export Result**: Downloads structured detection logs as `Nala - HH.MM - D Month YYYY.csv`.
- **Interactive Detection Controls**: Live sliders for `Confidence`, `IoU Threshold`, `Spread Window (Frames)`, and `Wind Weight (α)` with a one-click **Reset Default** button (`0.25 / 0.45 / 30F / 0.70`).
- **Bilingual UI (EN / ID), Dark & Light Mode, Audio & SFX**: Complete English/Indonesian localization (including canvas overlays, compass directions, tooltips, and toasts), smooth Dark/Light morph, toggleable background music, and Comic Pop button click SFX.
- **Responsive Layout**: Adapts cleanly across Desktop (`100vh` Cinema Wide), Tablet (2-column), and Mobile (camera-first single column).
- **Zero-Backend Mock Mode**: Set `VITE_USE_MOCK=true` to run the full UI offline with simulated telemetry.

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
│   ├── Dockerfile                   # Production Docker image (Railway / Render / VPS)
│   ├── .env.example                 # Backend environment template
│   └── requirements.txt             # Python dependencies
├── frontend/
│   ├── public/
│   │   └── assets/                  # nala-logo.png, sunburst-bg.svg, bgm.mp3
│   ├── src/
│   │   ├── components/
│   │   │   ├── slots/
│   │   │   │   └── DetectionParametersSlot.tsx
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
│   ├── vercel.json                  # Vercel SPA rewrite configuration
│   ├── .env.example                 # Frontend environment template
│   └── package.json
├── documentation/
│   ├── MANUAL_BOOK.md               # Complete User Manual Book (Bahasa Indonesia)
│   ├── PRD.md                       # Product Requirements Document
│   ├── DESIGN.md                    # Pop-Art Design System & tokens
│   ├── ARCHITECTURE.md              # System architecture & data contracts
│   ├── DEPLOYMENT.md                # Production deployment guide
│   ├── WORKFLOW.md                  # Development workflow
│   └── SKILL.md                     # Engineering standards
├── AGENTS.md                        # Repository rules & conventions
└── README.md
```

---

## Local Development Setup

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

Download the trained weights into `backend/models/yolo26s_best.pt` *(also auto-downloaded on first startup if missing)*:

```bash
curl -L -o models/yolo26s_best.pt \
  https://huggingface.co/nvalliant/wildfire-detection-weights/resolve/main/yolo26s_best.pt
```

Start the FastAPI server:

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Verify at `http://localhost:8000/health`.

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

Start the development server:

```bash
npm run dev
```

Open **`http://localhost:5173/welcome`** (Cover) or **`http://localhost:5173/app`** (Dashboard).

---

## API & WebSocket Endpoints

| Method / Protocol | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/` | Basic service metadata |
| `GET` | `/health` | Backend health check & model weights availability |
| `WS` | `/ws/frame` | Real-time frame inference (live webcam & synced offline video playback) |
| `POST` | `/api/detect/upload` | Single-image / video detection with `conf`, `iou`, `window_frames`, `alpha` |
| `POST` | `/api/export/annotated-video` | Renders full-duration annotated `.mp4` with bounding boxes, spread cones & wind HUD |
| `GET` | `/api/export/video` | Downloads the last rendered annotated `.mp4` |
| `GET` | `/api/export/log` | Downloads recent telemetry detection events as `.csv` |

---

## Documentation

- **User Manual Book (Bahasa Indonesia):** [`documentation/MANUAL_BOOK.md`](./documentation/MANUAL_BOOK.md)
- **Full Technical Specs:** [`documentation/README.md`](./documentation/README.md) (`PRD.md`, `DESIGN.md`, `ARCHITECTURE.md`, `DEPLOYMENT.md`, `WORKFLOW.md`, `SKILL.md`)
