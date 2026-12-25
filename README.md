# Realtime Wildfire Detection & Visual Spread Predictor

**Live:** [nala-wildfire.vercel.app](https://nala-wildfire.vercel.app)  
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

## Results

YOLO26s on the D-Fire test set (4,306 images):

| Class | mAP@0.5 | mAP@0.5:0.95 | Precision | Recall |
|---|---:|---:|---:|---:|
| **All** | **0.746** | **0.428** | **0.786** | **0.692** |
| Smoke | 0.791 | 0.480 | 0.846 | 0.735 |
| Fire | 0.701 | 0.376 | 0.726 | 0.648 |

Details are in [EVALUATION.md](documentation/EVALUATION.md).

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
├── .github/workflows/ci.yml             # Tests & builds on every push
├── backend/                             # FastAPI + YOLO26s AI inference server
│   ├── app/
│   │   ├── main.py                      # REST & WebSocket (/ws/frame) API
│   │   ├── detection.py                 # Class names, wind values & IoU tracker
│   │   ├── spread_tracker.py            # Optical Flow wind, video tracking & command-line tool
│   │   └── video_export.py              # Annotated MP4 rendering
│   ├── models/                          # Trained weights folder (auto-downloaded on deploy)
│   ├── tests/                           # Pytest suite (model stubbed)
│   ├── training/                        # Dataset prep, training & evaluation scripts
│   ├── .env.example                     # Server settings template
│   ├── Dockerfile                       # Production container for Railway
│   └── requirements*.txt                # Pinned dependencies (server, tests, training)
├── frontend/                            # React + Vite Pop-Art web dashboard
│   ├── .env.example                     # Website settings template
│   ├── public/assets/                   # NALA drone mascot, BGM audio & sunburst SVG
│   ├── src/
│   │   ├── components/                  # Cover, Header, ControlPanel, DroneViewport, Telemetry, 404
│   │   ├── i18n/translations.ts         # Complete EN / ID dictionary
│   │   ├── services/nalaApi.ts          # WebSocket & REST API client
│   │   ├── types/nala.ts                # Strict TypeScript interfaces
│   │   ├── utils/soundEffects.ts        # Web Audio API Comic Pop SFX
│   │   ├── App.tsx                      # Routing, theme, export & state orchestration
│   │   ├── main.tsx                     # React entry point
│   │   └── index.css                    # Pop-Art styles, halftone & page transitions
│   ├── index.html                       # HTML entry page
│   ├── package.json                     # Dependencies & scripts
│   ├── *.config.*                       # Vite, Tailwind & PostCSS settings
│   ├── tsconfig*.json                   # TypeScript settings
│   └── vercel.json                      # SPA rewrite rules for Vercel
├── documentation/                       # Project docs & visual guides
│   ├── Manual Book - NALA.pdf           # Official 16-page Vintage Comic Manual Book (ID)
│   ├── MANUAL_BOOK.md                   # Markdown version of the User Manual Book
│   ├── screenshots/                     # HD Retina previews (welcome, 404, live, offline)
│   ├── README.md                        # Documentation index
│   ├── ARCHITECTURE.md                  # System architecture & API contracts
│   ├── DEPLOYMENT.md                    # Local & cloud deployment guide
│   ├── EVALUATION.md                    # Training & accuracy measurement
│   ├── DESIGN.md                        # Comic Pop-Art design system
│   ├── PRD.md                           # Product requirements & scope
│   ├── SKILL.md                         # Frontend & canvas conventions
│   └── WORKFLOW.md                      # Development & model integration phases
├── AGENTS.md                            # Repository engineering guardrails
├── LICENSE                              # Copyright & terms of use
└── README.md                            # Project overview
```

© Muhammad Mirza Wirya & Nathan Valliant. [All rights reserved](LICENSE).
