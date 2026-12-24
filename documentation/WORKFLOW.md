# WORKFLOW.md — NALA Development & ML Integration Workflow

## 1. Current Development Phase
- **Phase 1 (Done):** Pop-Art Frontend Dashboard with Mock Simulation Mode + FastAPI backend.
- **Phase 2 (Done):** Real inference with trained YOLO26s wildfire/smoke weights in `backend/models/`. Nothing is persisted to a database.
- **Phase 3 (Next — Visual Spread Predictor):** Combine wind vector telemetry + terrain/hotspot history to render predicted fire spread contours on `DroneViewport`.

## 2. How to Plug In Your Trained Model
1. Drop your trained weight file (e.g., `best.pt`) into `backend/models/`.
2. Install the inference dependencies: `pip install -r backend/requirements.txt`.
3. Set `MODEL_WEIGHTS_PATH` in `backend/.env` to that file (e.g., `models/best.pt`). `get_model` in `backend/app/main.py` loads it for both `detect_upload` and `live_frame_inference` (`/ws/frame`).
4. If your model needs different default thresholds, adjust the values passed to `frontend/src/components/slots/DetectionParametersSlot.tsx`.
5. Set `VITE_USE_MOCK=false` in `frontend/.env`.

## 3. Verification Checklist Before Merging
- `cd frontend && npm test && npm run build` passes.
- `cd backend && ruff check . && python -m pytest` passes.
- Responsive layout verified on Desktop (3-column), Tablet (2-column), and Mobile (1-column).
- All comic UI rules from `DESIGN.md` preserved (3px `#111111` borders, hard offset shadows, zero blur).
