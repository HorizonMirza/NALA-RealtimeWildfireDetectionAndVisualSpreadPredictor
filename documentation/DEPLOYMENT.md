# DEPLOYMENT.md — NALA Local & Production Deployment Guide

## 1. Production
Every push to `main` deploys both parts and runs the [CI checks](../.github/workflows/ci.yml).

| Part | Platform | Built from | Address |
|---|---|---|---|
| Website | Vercel | `frontend/` | [nala-wildfire.vercel.app](https://nala-wildfire.vercel.app) |
| API | Railway | `backend/Dockerfile` | [Health check](https://nala-realtimewildfiredetectionandvisualspreadpre-production.up.railway.app/health) |

Deploys do not wait for CI by default. To hold the API deploy until the checks pass, turn on **Wait for CI** in the Railway service settings.

### Settings
| Platform | Setting | Value |
|---|---|---|
| Vercel | Root Directory | `frontend` |
| Vercel | Build Command | `npm run build` |
| Vercel | Output Directory | `dist` |
| Vercel | `VITE_USE_MOCK` | `false` |
| Vercel | `VITE_API_BASE_URL` | `https://<railway-domain>` |
| Vercel | `VITE_WS_URL` | `wss://<railway-domain>/ws/frame` |
| Railway | Root Directory | `backend` |

The Dockerfile already downloads the YOLO26s weights and reads the port from Railway. Vercel reads the `VITE_` values during the build, so deploy again after changing them.

### Return to an earlier version
Revert the commit that caused the problem and push. Both parts deploy again.
```bash
git revert <commit>
git push origin main
```

## 2. Run Locally
You need Node.js 22 or newer, and Python 3.11 or newer for the backend.

### Interface only, with simulated detections
```bash
cd frontend
npm install
echo "VITE_USE_MOCK=true" > .env
npm run dev
```

### With the real model
Start the backend first. It downloads the YOLO26s weights the first time it needs them.
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --port 8000
```
Then start the interface in a second terminal. `.env.example` points it to the local backend.
```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```
Open <http://localhost:5173>.

### Use another model
The weights are not stored in this repository. To use your own, put the file in `backend/models/` and set `MODEL_WEIGHTS_PATH` in `backend/.env`, for example `models/best.pt`. The model needs the classes `fire` and `smoke`.

## 3. Tests
```bash
cd frontend && npm test && npm run build
```
```bash
cd backend && pip install -r requirements-dev.txt && ruff check . && python -m pytest
```

## 4. Package Versions
Python packages are pinned in `backend/requirements-api.txt` and `backend/requirements.txt`. PyTorch is pinned in the Dockerfile and in `backend/requirements-training.txt`; keep these two versions the same.

## 5. Common Problems
| Problem | Cause and fix |
|---|---|
| The website shows simulated detections | `VITE_USE_MOCK` is missing or `true`. Set it to `false` and build again |
| The website cannot reach a local backend | Start the backend on port 8000, and check that `CORS_ORIGINS` in `backend/.env` contains the website address |
| The live stream does not connect in production | `VITE_WS_URL` must start with `wss://` and end with `/ws/frame` |
| The first detection on a local backend is slow | The weights are still being downloaded and loaded |
