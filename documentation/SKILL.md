# SKILL.md — NALA Project Technical Skills & Conventions

This document defines reusable domain procedures for developers and AI assistants working on NALA.

## 1. Pop-Art Comic UI Skill
- Always use design tokens from `frontend/tailwind.config.js` and utility classes from `frontend/src/index.css` (`.comic-panel`, `.comic-shadow`, `.comic-badge`, `.halftone-bg`, `.halftone-red`, `.halftone-yellow`).
- Never introduce soft blur shadows (`shadow-lg`, `backdrop-blur`) or smooth gradients — every component must retain crisp `3px solid #111111` ink borders and hard offset shadows.
- Use `Bangers` for display/section headers, `Comic Neue` (Bold, Uppercase) for UI labels/buttons, and `JetBrains Mono` (`tabular-nums`) for telemetry numbers.

## 2. Canvas 2D Detection Overlay Skill
- All bounding box coordinates in `DetectionBox` are normalized (`0.0` to `1.0`) so overlays scale cleanly across any viewport size or uploaded video aspect ratio.
- Always handle `devicePixelRatio` scaling when resizing `<canvas>` inside `DroneViewport.tsx`.

## 3. Telemetry & API Contract Skill
- Keep `frontend/src/types/nala.ts` synchronized with the Pydantic models and `/ws/frame` payload in `backend/app/main.py`, and with the wind values in `backend/app/detection.py`.
- Never hardcode backend URLs inside UI components; route all HTTP/WS calls through `frontend/src/services/nalaApi.ts`.
