# AGENTS.md — AI Coding Agent Guide for NALA

Read this file before making changes to the **NALA** repository.

## 1. Repository Layout
- `frontend/`: React 19 + Vite + TypeScript + Tailwind CSS dashboard.
- `backend/`: FastAPI + WebSocket inference server (`backend/app/main.py`, weights in `backend/models/`, tests in `backend/tests/`, training scripts in `backend/training/`).
- `documentation/`: Authoritative project specs (`PRD.md`, `DESIGN.md`, `ARCHITECTURE.md`, `WORKFLOW.md`, `SKILL.md`, `DEPLOYMENT.md`, `EVALUATION.md`).

## 2. Design & Engineering Rules
1. **Strict Pop-Art Comic Aesthetic (`documentation/DESIGN.md`):**
   - Preserve `#FAF5E8` paper background, `#111111` 3px borders, hard offset shadows (`4px–5px 0px #111111`), Ben-Day halftone patterns, and press-down button physics.
   - Never add glassmorphism, soft blur shadows, or smooth gradients.
2. **Modular ML Slots:**
   - Keep threshold controls in `frontend/src/components/slots/DetectionParametersSlot.tsx`. The model is chosen on the backend via `MODEL_WEIGHTS_PATH`; there is no model selector in the UI.
3. **API Adapter Boundary:**
   - Route all REST and WebSocket communication through `frontend/src/services/nalaApi.ts` and keep Mock Simulation Mode working when `VITE_USE_MOCK=true`.
4. **Type Consistency:**
   - Keep `frontend/src/types/nala.ts`, `backend/app/main.py`, and `backend/app/detection.py` aligned whenever adding new telemetry fields.

## 3. Verification Commands
- Frontend typecheck & production build:
  ```bash
  cd frontend && npm run build
  ```
- Frontend tests:
  ```bash
  cd frontend && npm test
  ```
- Backend lint & tests (`pip install -r backend/requirements-dev.txt` first; the model is stubbed):
  ```bash
  cd backend && ruff check . && python -m pytest
  ```
