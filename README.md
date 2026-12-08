# NALA — Realtime Wildfire Detection & Visual Spread Predictor

A bold **Classic American Comic Book Pop-Art** aerial drone surveillance dashboard for early wildfire & smoke detection, real-time telemetry monitoring, wind vector tracking, and spread risk alerting.

## Repository Structure

```
NALA-RealtimeWildfireDetectionAndVisualSpreadPredictor/
├── frontend/        # React + Vite + TypeScript + Tailwind CSS (Pop-Art Dashboard)
├── backend/         # FastAPI + WebSocket API & trained ML weights slot (backend/models/)
├── database/        # PostgreSQL 15+ schema (schema.sql) and seed scripts (seed.sql)
├── documentation/   # PRD, DESIGN, ARCHITECTURE, DEPLOYMENT, WORKFLOW, SKILL, Stitch ref
├── AGENTS.md        # AI coding agent instructions & repo rules
└── README.md        # Project overview
```

## Quick Start (Frontend with Mock Simulation Mode)

The frontend ships with **Mock Simulation Mode** enabled by default (`VITE_USE_MOCK=true`), so you can run and interact with the full dashboard immediately without starting the backend or database:

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

## Connecting FastAPI & PostgreSQL (Post-Training)

1. Apply PostgreSQL schema:
   ```bash
   createdb nala_db
   psql -d nala_db -f database/schema.sql
   psql -d nala_db -f database/seed.sql
   ```
2. Drop your trained model weights (e.g., `best.pt` / `best.onnx`) into `backend/models/` and start FastAPI:
   ```bash
   cd backend
   pip install -r requirements.txt
   uvicorn app.main:app --reload --port 8000
   ```
3. Set `VITE_USE_MOCK=false` in `frontend/.env`.

## Documentation
See [`documentation/README.md`](./documentation/README.md) for the full documentation suite (`PRD.md`, `DESIGN.md`, `ARCHITECTURE.md`, `DEPLOYMENT.md`, `WORKFLOW.md`, `SKILL.md`).
