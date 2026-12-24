# DEPLOYMENT.md — NALA Local & Production Deployment Guide

## 1. Frontend (Mock Simulation Mode — No Backend Needed)
```bash
cd frontend
echo "VITE_USE_MOCK=true" > .env
npm install
npm run dev
# Open http://localhost:5173
```
Do not copy `frontend/.env.example` for mock mode: it sets `VITE_USE_MOCK=false` (live backend, see section 3).

### Production Static Build
```bash
cd frontend
npm run build
# Output bundle in frontend/dist/
```

## 2. Backend (FastAPI + WebSocket)
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

## 3. Switching Frontend from Mock to Live Backend
Set `frontend/.env` to the following (the same values as `frontend/.env.example`):
```env
VITE_USE_MOCK=false
VITE_API_BASE_URL=http://localhost:8000
VITE_WS_URL=ws://localhost:8000/ws/frame
```
Restart Vite (`npm run dev`).

## 4. Production
- **Vercel** builds `frontend/`, and **Railway** builds `backend/Dockerfile`. Both deploy every push to `main`.
- The deployed API uses the limits in `backend/.env.example`. Change them with Railway variables. They are kept in memory, so they apply per server instance.
- Python packages are pinned in `backend/requirements-api.txt` and `backend/requirements.txt`; PyTorch is pinned in the Dockerfile and in `backend/requirements-training.txt`. Keep these two PyTorch versions the same.

## 5. Tests
```bash
cd frontend && npm test && npm run build
```
```bash
cd backend && pip install -r requirements-dev.txt && ruff check . && python -m pytest
```
GitHub Actions (`.github/workflows/ci.yml`) runs the same checks on every push to `main`. To hold a deploy until they pass, turn on **Wait for CI** in the Railway service settings.
