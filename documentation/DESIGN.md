# DESIGN.md — NALA Pop-Art Comic UI System

## 1. Visual Direction & Aesthetic
- **Theme:** Classic American Comic Book / Pop-Art Halftone UI.
- **Core Rule:** Every container, button, badge, and viewport MUST look like an inked comic panel—high contrast, thick black borders, hard offset shadows, and zero soft gradients or glass blur.
- **Responsiveness:** Fully responsive (`desktop 16:9` 3-column grid → `tablet` 2-column → `mobile` single-column stacked panels).

## 2. Color Tokens
| Token Name | Hex | Usage |
| :--- | :--- | :--- |
| `--bg-paper` | `#FAF5E8` | Main canvas & panel background (warm comic paper) |
| `--bg-card` | `#FFFFFF` | Secondary inner cards & telemetry boxes |
| `--ink-black` | `#111111` | Borders, hard shadows, primary typography |
| `--pop-red` | `#D93829` | Top banner, active mode tab, `START CAMERA` button, Fire bounding box |
| `--pop-yellow` | `#FACC15` | `NALA` logo text, `EXPANDING HOTSPOTS` card, `EVENT LOG TABLE` header, Smoke box, spread cone |
| `--pop-blue` | `#2563EB` | `ACTIVE DETECTIONS` / `TOTAL LOGGED EVENTS` card, `SAVE RESULT` button |
| `--pop-blue-dark` | `#1E3A8A` | `EXPORT RESULT` button |
| `--halftone-dot` | `rgba(17,17,17,0.14)` | CSS radial-gradient dot pattern overlay |

## 3. Typography
- **Display / Comic Headers:** `'Bangers'`, cursive/sans-serif (Uppercase, letter-spacing `1px–2px`, `text-shadow: 2px 2px 0px #111111` on colored titles, 3D extrusion on `"NALA"`).
- **UI Labels & Buttons:** `'Comic Neue'`, Weight `700` (Bold), Uppercase.
- **Telemetry & Logs:** `'JetBrains Mono'`, Weight `600–700`, tabular numerals.

## 4. Signature CSS Primitives (`frontend/src/index.css`)
- **Comic Panel Box (`.comic-panel`):**
  ```css
  border: 3px solid #111111;
  box-shadow: 5px 5px 0px #111111;
  border-radius: 2px;
  ```
- **Press-Down Action Button (`.comic-shadow`):**
  Translates `(3px, 3px)` on `:active` while reducing shadow offset to `1px 1px 0px #111111`.
- **Halftone Overlay:** `.halftone-bg`.

## 5. Rules
- Take colors, spacing, and font sizes from `frontend/tailwind.config.js`, and reuse the classes in `frontend/src/index.css` (`.comic-panel`, `.comic-shadow`, `.comic-badge`, `.halftone-bg`).
- Do not use soft shadows (`shadow-lg`), `backdrop-blur`, or smooth gradients.
- `DetectionBox` coordinates are normalized (`0.0` to `1.0`), so the overlay fits any screen or video size. Handle `devicePixelRatio` whenever the canvas in `DroneViewport.tsx` is resized.
- Check every change on desktop (3 columns), tablet (2 columns), and mobile (1 column), in light and dark mode.
