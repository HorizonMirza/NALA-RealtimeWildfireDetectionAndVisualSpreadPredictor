# Realtime Wildfire Detection & Visual Spread Predictor

**Live:** [nala-wildfire.vercel.app](https://nala-wildfire.vercel.app)  
**API Health:** [Railway Backend](https://nala-realtimewildfiredetectionandvisualspreadpre-production.up.railway.app/health)  
**Manual Book:** [Download PDF](https://raw.githubusercontent.com/HorizonMirza/NALA-RealtimeWildfireDetectionAndVisualSpreadPredictor/main/documentation/Manual%20Book%20-%20NALA.pdf)

<table>
  <tr>
    <td width="50%" align="center">
      <img src="documentation/screenshots/welcome.png" alt="NALA Welcome Screen" width="100%" /><br />
      <sub><b>Welcome Screen</b></sub>
    </td>
    <td width="50%" align="center">
      <img src="documentation/screenshots/notfound.png" alt="NALA 404 Comic Page" width="100%" /><br />
      <sub><b>404 Comic Page</b></sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="documentation/screenshots/dashboard.png" alt="NALA Live Stream" width="100%" /><br />
      <sub><b>Live Stream</b></sub>
    </td>
    <td width="50%" align="center">
      <img src="documentation/screenshots/offline.png" alt="NALA Offline Upload" width="100%" /><br />
      <sub><b>Offline Upload</b></sub>
    </td>
  </tr>
</table>

## Quick Start

You need Node.js 22 or newer, and Python 3.11 or newer for the backend.

**Interface only, with simulated detections:**
```bash
cd frontend
npm install
echo "VITE_USE_MOCK=true" > .env
npm run dev
```

**With the real model**, start the backend first. It downloads the YOLO26s weights the first time it needs them.
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --port 8000
```
Then start the interface in a second terminal:
```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```
Open <http://localhost:5173>. Tests and production setup are described in [DEPLOYMENT.md](documentation/DEPLOYMENT.md).

## Accuracy and Limits

- On the D-Fire test set (4,306 images), the deployed YOLO26s weights reach mAP@0.5 = 0.75, precision 0.79, and recall 0.69, so some fires and smoke are missed. See [EVALUATION.md](documentation/EVALUATION.md).
- Wind and spread are estimates from movement in the picture. The km/h values are not calibrated measurements.
- Compass points take the top of the picture as north. Camera movement counts as wind, so a moving drone changes the wind reading.
- The spread arrow follows the inferred wind. Without a wind reading, such as on a photo, it shows `N (0 KM/H)`.

NALA is a decision aid, not a replacement for official fire warnings.

## Modules

| Module | What's there |
|---|---|
| **Cover (`/welcome`)** | Pop-Art landing card with Zoom Blast transition into `/app` |
| **Live Stream (`/app`)** | Real-time webcam/drone WebSocket feed & mobile front/back camera switch |
| **Offline Upload (`/app`)** | Photo & video analysis with synced playback and live slider re-detection |
| **Detection Settings** | Confidence, IoU, Spread Window, Wind Weight ($\alpha$), and `RESET DEFAULT` |
| **Telemetry & Event Log** | Live FPS, active detections, expanding hotspots, wind vector, and log table |
| **Save & Export** | Annotated `.mp4` / `.png` download (`0%`–`100%`) and Pop-Art Excel `.xls` export |
| **404 Page** | Custom Pop-Art radar signal-lost fallback with quick return to `/welcome` |

## Tech Stack

| Layer | Tools |
|---|---|
| **Frontend** | React 19, Vite 6, TypeScript, Tailwind CSS 3, Canvas 2D |
| **AI & Vision** | PyTorch (CPU), Ultralytics YOLO26s, OpenCV (Optical Flow), NumPy |
| **Backend API** | FastAPI, Uvicorn, WebSockets, Pydantic |
| **Motion & Audio** | Pure CSS Comic Transitions & Web Audio API Pop SFX |
| **Deployment** | Vercel (Frontend) & Railway Docker (Backend) |

## Project Structure

```text
NALA-RealtimeWildfireDetectionAndVisualSpreadPredictor/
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
│   ├── ARCHITECTURE.md                   # System architecture & API contracts
│   ├── DEPLOYMENT.md                     # Local & cloud deployment guide
│   ├── EVALUATION.md                     # Training & accuracy measurement
│   ├── DESIGN.md                         # Comic Pop-Art design system
│   ├── PRD.md                            # Product requirements & scope
│   ├── SKILL.md                          # Frontend & canvas conventions
│   └── WORKFLOW.md                       # Development & model integration phases
├── AGENTS.md                             # Repository engineering guardrails
├── LICENSE                               # Copyright & terms of use
└── README.md                             # Project overview
```

© Muhammad Mirza Wirya & Nathan Valliant. [All rights reserved](LICENSE).
