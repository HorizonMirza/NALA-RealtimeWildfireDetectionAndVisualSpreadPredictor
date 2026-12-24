"""Renders the full annotated MP4 with the same visuals as the website."""

import math
from pathlib import Path
from typing import Callable, List, Optional

import cv2
import numpy as np

from app.spread_engine import (
    Detection,
    SpreadEngine,
    TrackedDetection,
    direction_label,
    vector_to_spread,
)


def _draw_dashed_line(img, p1, p2, color, thickness=2, dash_len=8, gap_len=5):
    x1, y1 = float(p1[0]), float(p1[1])
    x2, y2 = float(p2[0]), float(p2[1])
    dist = math.hypot(x2 - x1, y2 - y1)
    if dist < 1.0:
        return
    ux, uy = (x2 - x1) / dist, (y2 - y1) / dist
    pos = 0.0
    while pos < dist:
        end = min(pos + dash_len, dist)
        a = (int(round(x1 + ux * pos)), int(round(y1 + uy * pos)))
        b = (int(round(x1 + ux * end)), int(round(y1 + uy * end)))
        cv2.line(img, a, b, color, thickness, cv2.LINE_AA)
        pos += dash_len + gap_len


PILL_FONT_SCALE = 0.45
PILL_PAD_X, PILL_PAD_Y = 7, 5


def _spread_pill_size(text: str):
    (text_w, text_h), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, PILL_FONT_SCALE, 1)
    return text_w + PILL_PAD_X * 2, text_h + PILL_PAD_Y * 2


def _draw_spread_pill(frame, text: str, x: float, y: float, frame_w: int, frame_h: int):
    """Yellow direction tag, kept inside the frame."""
    yellow_bgr, ink_bgr = (21, 204, 250), (17, 17, 17)
    tag_w, tag_h = _spread_pill_size(text)
    tx = int(max(8, min(frame_w - tag_w - 8, x)))
    ty = int(max(8, min(frame_h - tag_h - 8, y)))
    cv2.rectangle(frame, (tx, ty), (tx + tag_w, ty + tag_h), yellow_bgr, -1)
    cv2.rectangle(frame, (tx, ty), (tx + tag_w, ty + tag_h), ink_bgr, 2)
    cv2.putText(
        frame,
        text,
        (tx + PILL_PAD_X, ty + tag_h - PILL_PAD_Y),
        cv2.FONT_HERSHEY_SIMPLEX,
        PILL_FONT_SCALE,
        ink_bgr,
        1,
        cv2.LINE_AA,
    )


def _draw_bx3_spread_vector(
    frame,
    start_x: float,
    start_y: float,
    rad: float,
    length: float,
    frame_w: int,
    frame_h: int,
    direction_label: str,
    speed_kmh: int,
):
    """OpenCV replica of the website's BX3 yellow cone + yellow shaft + red arrowhead + spread pill."""
    yellow_bgr = (21, 204, 250)  # #FACC15
    red_bgr = (41, 56, 217)      # #D93829
    ink_bgr = (17, 17, 17)       # #111111

    tip_x = start_x + math.cos(rad) * length
    tip_y = start_y + math.sin(rad) * length

    # 1. Semi-transparent yellow spread cone (same 0.30 rad half-angle as DroneViewport.tsx)
    cone_r = length * 1.04
    arc_pts = [(int(round(start_x)), int(round(start_y)))]
    steps = 12
    for i in range(steps + 1):
        a = (rad - 0.30) + (0.60 * i / steps)
        arc_pts.append((int(round(start_x + math.cos(a) * cone_r)), int(round(start_y + math.sin(a) * cone_r))))
    poly = np.array(arc_pts, dtype=np.int32)

    xs = [p[0] for p in arc_pts]
    ys = [p[1] for p in arc_pts]
    rx1, ry1 = max(0, min(xs) - 2), max(0, min(ys) - 2)
    rx2, ry2 = min(frame_w, max(xs) + 3), min(frame_h, max(ys) + 3)
    if rx2 > rx1 and ry2 > ry1:
        roi = frame[ry1:ry2, rx1:rx2]
        cone_layer = roi.copy()
        shifted_poly = poly - np.array([rx1, ry1], dtype=np.int32)
        cv2.fillPoly(cone_layer, [shifted_poly], yellow_bgr)
        cv2.addWeighted(cone_layer, 0.18, roi, 0.82, 0, roi)

    # Dashed yellow cone outline
    _draw_dashed_line(frame, arc_pts[0], arc_pts[1], yellow_bgr, 2)
    _draw_dashed_line(frame, arc_pts[0], arc_pts[-1], yellow_bgr, 2)
    for i in range(1, len(arc_pts) - 1, 2):
        cv2.line(frame, arc_pts[i], arc_pts[i + 1], yellow_bgr, 2, cv2.LINE_AA)

    # 2. Yellow vector shaft
    cv2.line(
        frame,
        (int(round(start_x)), int(round(start_y))),
        (int(round(tip_x)), int(round(tip_y))),
        yellow_bgr,
        3,
        cv2.LINE_AA,
    )

    # 3. Pop-Art Red triangle arrowhead with black outline
    head_len = 14.0
    a1 = rad + math.pi * 0.82
    a2 = rad - math.pi * 0.82
    head_pts = np.array(
        [
            [int(round(tip_x)), int(round(tip_y))],
            [int(round(tip_x + math.cos(a1) * head_len)), int(round(tip_y + math.sin(a1) * head_len))],
            [int(round(tip_x + math.cos(a2) * head_len)), int(round(tip_y + math.sin(a2) * head_len))],
        ],
        dtype=np.int32,
    )
    cv2.fillPoly(frame, [head_pts], red_bgr)
    cv2.polylines(frame, [head_pts], True, ink_bgr, 2, cv2.LINE_AA)

    # 4. Yellow spread pill tag past the arrow tip (matching website SPREAD -> DIR (XX KM/H))
    text = f"SPREAD -> {direction_label} ({speed_kmh} KM/H)"
    tag_w, tag_h = _spread_pill_size(text)
    # Far enough along the arrow that the pill clears the arrowhead at every angle
    clearance = 10.0 + abs(math.cos(rad)) * tag_w / 2 + abs(math.sin(rad)) * tag_h / 2
    _draw_spread_pill(
        frame,
        text,
        tip_x + math.cos(rad) * clearance - tag_w / 2,
        tip_y + math.sin(rad) * clearance - tag_h / 2,
        frame_w,
        frame_h,
    )


def render_annotated_video(
    detect: Callable[[np.ndarray], List[Detection]],
    video_path: str,
    output_video_path: str,
    window_frames: int,
    alpha: float,
    progress_cb: Optional[Callable[[int], None]] = None,
) -> int:
    """
    Processes the whole video with `detect` and the spread engine and writes an annotated MP4.
    """
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise RuntimeError("Could not open uploaded video for export.")

    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    if fps <= 1.0 or fps > 120.0:
        fps = 25.0
    total_frames = max(1, int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 1)
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)) or 640
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)) or 360

    Path(output_video_path).parent.mkdir(parents=True, exist_ok=True)
    writer = cv2.VideoWriter(output_video_path, cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))

    # Detecting on every 2nd frame of >=24 FPS videos keeps CPU rendering bearable
    detect_stride = 2 if fps >= 24.0 else 1
    # The engine only sees detection passes, so scale the window by the stride
    engine_window = max(5, window_frames // detect_stride)
    engine = SpreadEngine()
    tracked: List[TrackedDetection] = []
    frame_count = 0

    try:
        while True:
            ok, frame = cap.read()
            if not ok or frame is None:
                break

            if frame_count % detect_stride == 0:
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                tracked = engine.update(gray, detect(frame), engine_window, alpha).detections

            # Draw detections identical to website (BX5 Heatmap Box + BX3 Spread Vector)
            min_dim = min(w, h)
            window_factor = 0.75 + (window_frames / 120.0) * 0.45

            for det in tracked:
                x1, y1, x2, y2 = (int(v) for v in det.box)
                is_fire = det.cls_type == "fire"
                box_bgr = (41, 56, 217) if is_fire else (21, 204, 250)
                text_bgr = (255, 255, 255) if is_fire else (17, 17, 17)

                # BX5: Soft heatmap tint inside box
                rx1, ry1 = max(0, x1), max(0, y1)
                rx2, ry2 = min(w, x2), min(h, y2)
                if rx2 > rx1 and ry2 > ry1:
                    roi = frame[ry1:ry2, rx1:rx2]
                    tint = np.full_like(roi, box_bgr)
                    cv2.addWeighted(tint, 0.18 if is_fire else 0.16, roi, 0.82 if is_fire else 0.84, 0, roi)

                # BX5: Double ink border + clean label pill (same format as website: ID:01 FIRE [93%])
                cv2.rectangle(frame, (x1, y1), (x2, y2), (17, 17, 17), 5)
                cv2.rectangle(frame, (x1, y1), (x2, y2), box_bgr, 2)
                tag_txt = f"ID:{det.track_id:02d} {det.cls_type.upper()} [{int(det.score * 100)}%]"
                (tw, th), _ = cv2.getTextSize(tag_txt, cv2.FONT_HERSHEY_SIMPLEX, 0.48, 1)
                ty = max(th + 10, y1 - 4)
                # Drop shadow + pill
                cv2.rectangle(frame, (x1 + 2, ty - th - 6), (x1 + tw + 14, ty + 4), (17, 17, 17), -1)
                cv2.rectangle(frame, (x1, ty - th - 8), (x1 + tw + 12, ty + 2), box_bgr, -1)
                cv2.rectangle(frame, (x1, ty - th - 8), (x1 + tw + 12, ty + 2), (17, 17, 17), 2)
                cv2.putText(frame, tag_txt, (x1 + 6, ty - 3), cv2.FONT_HERSHEY_SIMPLEX, 0.48, text_bgr, 1, cv2.LINE_AA)

                # BX3: Exact same yellow cone + yellow shaft + red arrowhead + spread pill as website
                spread = vector_to_spread(det.spread)
                if spread is not None:
                    base_reach = min_dim * (0.14 + (spread["speedKmh"] / 45.0) * 0.12)
                    _draw_bx3_spread_vector(
                        frame,
                        float(x1 + (x2 - x1) / 2.0),
                        float(y1 + (y2 - y1) / 2.0),
                        math.radians(spread["degrees"] - 90.0),
                        min(min_dim * 0.28, base_reach * window_factor),
                        w,
                        h,
                        direction_label(spread["degrees"]),
                        spread["speedKmh"],
                    )
                elif is_fire:
                    # Every fire keeps its direction tag; "?" means that no movement was measured yet
                    _draw_spread_pill(frame, "SPREAD -> ?", x1, y2 + 8, w, h)

            writer.write(frame)
            frame_count += 1
            if progress_cb is not None and (frame_count % 5 == 0 or frame_count == total_frames):
                pct = min(99, max(1, int((frame_count / total_frames) * 99)))
                progress_cb(pct)
    finally:
        cap.release()
        writer.release()

    if progress_cb is not None:
        progress_cb(100)
    return frame_count
