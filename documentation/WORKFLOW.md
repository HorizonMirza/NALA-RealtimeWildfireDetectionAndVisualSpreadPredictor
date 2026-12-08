# WORKFLOW.md — NALA Development & ML Integration Workflow

## 1. Current Development Phase
- **Phase 1 (Active):** Pop-Art Frontend Dashboard with Mock Simulation Mode + FastAPI/PostgreSQL scaffolds.
- **Phase 2 (Next — Post-Training):** Plug trained wildfire/smoke detection weights into `backend/models/` and wire real inference + PostgreSQL persistence.
- **Phase 3 (Visual Spread Predictor):** Combine wind vector telemetry + terrain/hotspot history to render predicted fire spread contours on `DroneViewport`.

## 2. How to Plug In Your Trained Model Later
1. Drop your trained weight file (e.g., `best.pt` or `best.onnx`) into `backend/models/`.
2. Uncomment ML inference dependencies in `backend/requirements.txt` (`ultralytics`, `opencv-python-headless`, `torch`).
3. Replace the placeholder response in `backend/app/main.py` (`detect_upload` and `telemetry_websocket`) with your model's inference pipeline.
4. Pass `availableModels`, `selectedModel`, `confidenceThreshold`, and `iouThreshold` props into:
   - `frontend/src/components/slots/ModelArchitectureSlot.tsx`
   - `frontend/src/components/slots/DetectionParametersSlot.tsx`
5. Set `VITE_USE_MOCK=false` in `frontend/.env`.

## 3. Verification Checklist Before Merging
- `cd frontend && npm run build` passes with zero TypeScript errors.
- Responsive layout verified on Desktop (3-column), Tablet (2-column), and Mobile (1-column).
- All comic UI rules from `DESIGN.md` preserved (3px `#111111` borders, hard offset shadows, zero blur).
