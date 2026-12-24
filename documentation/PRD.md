# PRD.md — NALA: Early Wildfire & Smoke Detection System

## 1. Product Overview
**NALA (Realtime Wildfire Detection & Visual Spread Predictor)** is a web dashboard that finds fire and smoke in drone or webcam footage and estimates, from the movement in the picture, where the fire is likely to spread.

## 2. Target Users
- **Drone patrol operators:** watch a live feed, check fire and smoke detections, and see the estimated spread direction.
- **ML engineers and researchers:** run footage through trained weights, tune thresholds, and export annotated media and logs.

## 3. Core Functional Requirements
1. **Cover (`/welcome`):** Pop-Art landing card with a `START MONITORING!` button that opens `/app`.
2. **Control Panel (left column):**
   - `LIVE STREAM` (browser camera) or `OFFLINE UPLOAD` (drag-and-drop photo or video).
   - Sliders for Confidence, IoU Threshold, Spread Window, and Wind Weight, with `RESET DEFAULT`.
   - Optional `DRONE DATA`: camera heading, altitude, latitude, and longitude. Nothing is assumed when a field is empty.
   - `START CAMERA` in live mode; `SAVE RESULT` and `EXPORT RESULT` in offline mode.
3. **Viewport (center column):**
   - Fire (`#D93829`) and smoke (`#FACC15`) boxes drawn on a Canvas 2D overlay, with a spread cone and arrow for moving fires.
   - Directions are relative to the screen until a camera heading is entered, then they become compass points.
   - A comic banner explains problems: camera access, failed uploads or exports, lost connection, busy server.
4. **Telemetry (right column):** FPS and active detections (live) or total logged events (offline), expanding hotspots, inferred wind, and the event log.
5. **Export:** annotated `.png` and `.mp4`, and an `.xls` event log.
6. **Languages and theme:** English and Indonesian, light and dark mode.
7. **Mock Simulation Mode:** the interface runs without a backend when `VITE_USE_MOCK=true`.

## 4. Known Limits
- Wind and spread speeds are relative estimates from pixel movement, not calibrated measurements.
- Camera movement is removed using the background. This is unreliable when the background has no texture or smoke fills the picture.
- `Total Logged Events` counts detections per analysed frame, not separate fires.
- The API is public. Rate limits protect it, but there are no user accounts.
- The deployed weights reach mAP@0.5 = 0.62 and recall 0.58 on the validation split. Test results are not measured yet. See [`EVALUATION.md`](./EVALUATION.md).
