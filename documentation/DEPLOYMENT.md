# DEPLOYMENT.md — NALA Local & Production Deployment Guide

## 1. Frontend (Mock Simulation Mode — No Backend Needed)
```bash
cd frontend
cp .env.example .env
npm install
npm run dev
# Open http://localhost:5173
```

### Production Static Build
```bash
cd frontend
npm run build
# Output bundle in frontend/dist/
```

## 2. Database (PostgreSQL 15+)
```bash
createdb nala_db
psql -d nala_db -f database/schema.sql
psql -d nala_db -f database/seed.sql
```

## 3. Backend (FastAPI + WebSocket)
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

## 4. Switching Frontend from Mock to Live Backend
Update `frontend/.env`:
```env
VITE_USE_MOCK=false
VITE_API_BASE_URL=http://localhost:8000
VITE_WS_URL=ws://localhost:8000/ws/telemetry
```
Restart Vite (`npm run dev`).
