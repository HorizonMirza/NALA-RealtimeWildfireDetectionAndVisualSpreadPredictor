# Realtime Wildfire Detection & Visual Spread Predictor

**Live:** [nala-wildfire.vercel.app](https://nala-wildfire.vercel.app)  
**API Health:** [Railway Backend](https://nala-realtimewildfiredetectionandvisualspreadpre-production.up.railway.app/health)  
**Manual Book:** [PDF Comic Edition (ID)](documentation/Manual%20Book%20-%20NALA.pdf) · [Markdown (ID)](documentation/MANUAL_BOOK.md)

![Dashboard of nala-wildfire.vercel.app: Classic American Comic Book Pop-Art interface for wildfire detection and spread prediction](documentation/screenshots/dashboard.png)

## Modules

Every screen comes in Indonesian and English, supports Light and Dark themes, and is built responsive across desktop, tablet, and mobile.

| Module | What's there |
|---|---|
| **Cover (`/welcome`)** | Pop-Art sunburst landing card, project overview, and `START MONITORING!` Zoom Blast transition |
| **Live Stream (`/app`)** | Real-time webcam/drone feed over WebSocket (`/ws/frame`), mobile & tablet front/back camera switch with synced mirroring |
| **Offline Upload (`/app`)** | Photo & video drag-and-drop analysis with real-time synced playback, timeline scrubbing, and debounced slider re-detection |
| **Detection Settings** | Live controls for Confidence, IoU Threshold, Spread Window (frames), Wind Weight ($\alpha$), plus one-click `RESET DEFAULT` |
| **Telemetry & Event Log** | Live FPS, active/total detections, expanding hotspots, inferred wind vector, and scrollable event log table |
| **Save & Export** | Full-duration annotated `.mp4` / `.png` download with live percentage bar (`SAVE RESULT`) and Pop-Art formatted Excel `.xls` table (`EXPORT RESULT`) |
| **404 Page** | Custom Pop-Art radar signal-lost fallback with quick return to `/welcome` |

## AI & Inference Highlights

Powered by a **YOLO26s** (`yolo26s_best.pt`) object detector fused with **Farneback Optical Flow**.

- **Real-time tracking:** non-blocking FastAPI WebSocket (`/ws/frame`) with isolated per-session IoU tracking and backpressure control so frames never lag
- **Visual spread prediction:** blends fire bounding-box growth momentum with apparent smoke wind vectors ($\alpha$) to draw yellow spread cones, red arrowheads, and directional speed tags
- **Full-duration video export:** server-side async render jobs (`/api/export/annotated-video/start`, `/status`, `/download`) with real frame-by-frame progress (`0%`–`100%`) and identical BX5/BX3 overlays
- **Structured Excel reporting:** exports styled Pop-Art `.xls` tables (`Nala - HH.MM - D Month YYYY.xls`) with color-coded `FIRE`/`SMOKE` cells and summary metrics
- **Zero-backend fallback:** set `VITE_USE_MOCK=true` to preview the complete dashboard offline with simulated telemetry

## Tech Stack

| Layer | Tools |
|---|---|
| **Frontend** | React 18, Vite 6, TypeScript (strict), Tailwind CSS 3, Canvas 2D |
| **AI & Vision** | PyTorch (CPU), Ultralytics YOLO26s, OpenCV (Farneback Optical Flow), NumPy |
| **Backend API** | FastAPI, Uvicorn, WebSockets, Pydantic |
| **Motion & Audio** | Pure CSS animations (Zoom Blast, Diagonal Comic Curtain, Smooth Theme Morph, Stamp Pop) and Web Audio API Comic Pop SFX |
| **Deployment** | Frontend on Vercel (auto-deploy from `main`), Backend Docker container on Railway |

## Repository

| Path | Contents |
|---|---|
| `frontend/` | React + Vite Pop-Art dashboard: components, Canvas 2D renderer, WebSocket client, EN/ID i18n, Vercel config |
| `backend/` | FastAPI server, YOLO26s + Farneback Optical Flow engine, training scripts, and production `Dockerfile` |
| `documentation/` | [Manual Book PDF](documentation/Manual%20Book%20-%20NALA.pdf), [Manual Book MD](documentation/MANUAL_BOOK.md), [PRD](documentation/PRD.md), [design](documentation/DESIGN.md), [architecture](documentation/ARCHITECTURE.md), [workflow](documentation/WORKFLOW.md), [deployment](documentation/DEPLOYMENT.md), [skill](documentation/SKILL.md) |
| `AGENTS.md` | Repository conventions and engineering guardrails |

© Muhammad Mirza Wirya & Nathan Valliant. All rights reserved.
