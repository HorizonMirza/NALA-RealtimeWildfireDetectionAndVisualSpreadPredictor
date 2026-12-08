# AGENTS.md — AI Coding Agent Guide for NALA

Read this file before making changes to the **NALA** repository.

## 1. Repository Layout
- `frontend/`: React 19 + Vite + TypeScript + Tailwind CSS dashboard.
- `backend/`: FastAPI + WebSocket inference server (`backend/app/main.py`, weights in `backend/models/`).
- `database/`: PostgreSQL 15+ schema (`database/schema.sql`) and seed data (`database/seed.sql`).
- `documentation/`: Authoritative project specs (`PRD.md`, `DESIGN.md`, `ARCHITECTURE.md`, `WORKFLOW.md`, `SKILL.md`, `DEPLOYMENT.md`, `stitch_reference.html`).

## 2. Design & Engineering Rules
1. **Strict Pop-Art Comic Aesthetic (`documentation/DESIGN.md`):**
   - Preserve `#FAF5E8` paper background, `#111111` 3px borders, hard offset shadows (`4px–5px 0px #111111`), Ben-Day halftone patterns, and press-down button physics.
   - Never add glassmorphism, soft blur shadows, or smooth gradients.
2. **Modular ML Slots:**
   - Keep model selection in `frontend/src/components/slots/ModelArchitectureSlot.tsx` and threshold controls in `frontend/src/components/slots/DetectionParametersSlot.tsx`.
3. **API Adapter Boundary:**
   - Route all REST and WebSocket communication through `frontend/src/services/nalaApi.ts` and keep Mock Simulation Mode working when `VITE_USE_MOCK=true`.
4. **Type & Schema Consistency:**
   - Keep `frontend/src/types/nala.ts`, `backend/app/main.py`, and `database/schema.sql` aligned whenever adding new telemetry fields.

## 3. Verification Commands
- Frontend typecheck & production build:
  ```bash
  cd frontend && npm run build
  ```
- Backend syntax check:
  ```bash
  python3 -m py_compile backend/app/main.py
  ```
