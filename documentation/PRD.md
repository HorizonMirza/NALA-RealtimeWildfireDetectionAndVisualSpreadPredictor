# PRD.md — NALA: Early Wildfire & Smoke Detection System

## 1. Product Overview
**NALA (Realtime Wildfire Detection & Visual Spread Predictor)** is an aerial drone surveillance dashboard designed for early wildfire and smoke detection, real-time hotspot tracking, wind vector monitoring, and telemetry event logging.

## 2. Target Users
- **Drone Patrol Operators (e.g., OP: MIRZA):** Monitor live optical/thermal aerial feeds, verify Fire & Smoke bounding boxes, and respond rapidly to extreme-risk alerts.
- **ML Engineers & Researchers:** Upload offline drone footage/images, plug in newly trained detection architectures, tune confidence/IoU thresholds, and export annotated clips & CSV logs.

## 3. Core Functional Requirements
1. **Mission Briefing Intro Modal:**
   - Comic-book cover modal (`NALA: MISSION BRIEFING`) displaying drone callsign, operator ID, coordinates, and active hotspot count with an `ENTER MISSION!` CTA.
   - Re-openable anytime from the `BRIEFING` button in the header.
2. **Control Panel (Left Column):**
   - Input feed toggle: `LIVE STREAM` (simulated drone feed + optional browser Webcam) vs `OFFLINE UPLOAD` (drag-and-drop video/image).
   - Modular placeholder slots for `MODEL ARCHITECTURE` and `DETECTION PARAMETERS` ready for post-training plug-in.
   - Stacked actions: `START PATROL!` / `PATROL ACTIVE!`, `DOWNLOAD TRACKED VIDEO`, and `DOWNLOAD LOG` (CSV).
3. **Main Drone Viewport (Center Column):**
   - Video/image/webcam display with HTML5 Canvas 2D comic bounding boxes for Fire (`#D93829`) and Smoke (`#FACC15`).
   - Tactical corner brackets, crosshair HUD, dynamic speech bubble (`SMOKE DETECTED!`), and starburst risk badge (`ALERT! EXTREME RISK!`).
   - Inline-editable `ALTITUDE` and `LAT / LON` HUD telemetry tags.
4. **Telemetry & Analytics (Right Column):**
   - `ACTIVE HOTSPOTS` and `TOTAL EVENTS` high-contrast metric cards.
   - Dynamic SVG `WIND VECTOR` compass dial with spread risk indicator.
   - Auto-scrolling `TELEMETRY EVENT LOG` with one-click CSV export.
5. **Mock-First Service Layer:**
   - Interactive out-of-the-box via Mock Simulation Mode (`VITE_USE_MOCK=true`), cleanly switchable to FastAPI REST + WebSocket (`VITE_USE_MOCK=false`).
