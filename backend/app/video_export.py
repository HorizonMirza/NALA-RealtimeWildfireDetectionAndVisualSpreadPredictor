"""Renders an uploaded video to an annotated MP4 that looks like the website."""

import math
from collections import deque
from pathlib import Path
from typing import Any, List

import cv2
import numpy as np

from app.detection import IouTracker, normalize_class, vector_to_wind
from app.spread_tracker import estimate_smoke_wind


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
    """Exact OpenCV replica of the website's BX3 yellow cone + yellow shaft + red arrowhead + spread pill."""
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
    spread_txt = f"SPREAD -> {direction_label} ({speed_kmh} KM/H)"
    font_scale = 0.45
    (tw, th), _ = cv2.getTextSize(spread_txt, cv2.FONT_HERSHEY_SIMPLEX, font_scale, 1)
    pad_x, pad_y = 7, 5
    tag_w = tw + pad_x * 2
    tag_h = th + pad_y * 2
    ox = math.cos(rad) * 16.0
    oy = math.sin(rad) * 16.0
    tx = int(max(8, min(frame_w - tag_w - 8, tip_x + ox - tag_w / 2)))
    ty = int(max(8, min(frame_h - tag_h - 8, tip_y + oy - tag_h / 2)))
    cv2.rectangle(frame, (tx, ty), (tx + tag_w, ty + tag_h), yellow_bgr, -1)
    cv2.rectangle(frame, (tx, ty), (tx + tag_w, ty + tag_h), ink_bgr, 2)
    cv2.putText(frame, spread_txt, (tx + pad_x, ty + tag_h - pad_y), cv2.FONT_HERSHEY_SIMPLEX, font_scale, ink_bgr, 1, cv2.LINE_AA)


def render_full_annotated_video(
    model,
    video_path: str,
    output_video_path: str,
    conf: float,
    iou: float,
    window_frames: int,
    alpha: float,
    progress_cb=None,
) -> int:
    """
    Processes 100% of the uploaded video duration with YOLO26s + isolated IoU tracking
    + Farneback Optical Flow + spread risk cones and writes an annotated MP4.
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

    wind_history: deque = deque(maxlen=15)
    tracker = IouTracker()
    prev_gray = None
    frame_count = 0
    # Run YOLO26s every 2nd frame on >=24 FPS videos for ~2.5x faster full-duration CPU rendering
    detect_stride = 2 if fps >= 24.0 else 1
    last_frame_dets: List[Any] = []
    last_wind_info = vector_to_wind(None, None)

    try:
        while True:
            ok, frame = cap.read()
            if not ok or frame is None:
                break

            if frame_count % detect_stride == 0:
                curr_gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                results = model.predict(source=frame, conf=conf, iou=iou, imgsz=640, verbose=False)

                smoke_boxes = []
                frame_dets = []
                tracker.start_frame()

                if results and results[0].boxes is not None and len(results[0].boxes) > 0:
                    boxes = results[0].boxes
                    xyxy_list = boxes.xyxy.cpu().numpy()
                    confs = boxes.conf.cpu().numpy()
                    clss = boxes.cls.int().cpu().tolist()

                    for xyxy, score, cls_id in zip(xyxy_list, confs, clss):
                        x1, y1, x2, y2 = map(int, xyxy)
                        cls_type = normalize_class(str(model.names[cls_id]))
                        if cls_type == "smoke":
                            smoke_boxes.append((x1, y1, x2, y2))

                        box_tuple = (float(x1), float(y1), float(x2), float(y2))
                        track_id = tracker.assign(box_tuple)
                        frame_dets.append((cls_type, (x1, y1, x2, y2), float(score), track_id))

                # Farneback Optical Flow Wind Estimation
                wind_vec = estimate_smoke_wind(prev_gray, curr_gray, smoke_boxes)
                if wind_vec is not None:
                    wind_history.append(wind_vec)

                wind_vx = float(np.mean([v[0] for v in wind_history])) if wind_history else None
                wind_vy = float(np.mean([v[1] for v in wind_history])) if wind_history else None
                last_wind_info = vector_to_wind(wind_vx, wind_vy)
                last_frame_dets = frame_dets
                prev_gray = curr_gray

            # Draw detections identical to website (BX5 Heatmap Box + BX3 Spread Vector)
            min_dim = min(w, h)
            wind_deg = float(last_wind_info.get("degrees", 0))
            wind_speed = int(last_wind_info.get("speedKmh", 0))
            wind_dir = str(last_wind_info.get("directionLabel", "N"))
            rad_default = math.radians(wind_deg - 90.0)
            base_reach = min_dim * (0.14 + (wind_speed / 45.0) * 0.12)
            window_factor = 0.75 + (window_frames / 120.0) * 0.45
            alpha_factor = 0.8 + alpha * 0.35
            arrow_len = min(min_dim * 0.28, base_reach * window_factor * alpha_factor)

            for cls_type, (x1, y1, x2, y2), score, track_id in last_frame_dets:
                is_fire = cls_type == "fire"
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
                tag_txt = f"ID:{track_id:02d} {cls_type.upper()} [{int(score * 100)}%]"
                (tw, th), _ = cv2.getTextSize(tag_txt, cv2.FONT_HERSHEY_SIMPLEX, 0.48, 1)
                ty = max(th + 10, y1 - 4)
                # Drop shadow + pill
                cv2.rectangle(frame, (x1 + 2, ty - th - 6), (x1 + tw + 14, ty + 4), (17, 17, 17), -1)
                cv2.rectangle(frame, (x1, ty - th - 8), (x1 + tw + 12, ty + 2), box_bgr, -1)
                cv2.rectangle(frame, (x1, ty - th - 8), (x1 + tw + 12, ty + 2), (17, 17, 17), 2)
                cv2.putText(frame, tag_txt, (x1 + 6, ty - 3), cv2.FONT_HERSHEY_SIMPLEX, 0.48, text_bgr, 1, cv2.LINE_AA)

                # BX3: Exact same yellow cone + yellow shaft + red arrowhead + spread pill as website
                if is_fire:
                    _draw_bx3_spread_vector(
                        frame,
                        float(x1 + (x2 - x1) / 2.0),
                        float(y1 + (y2 - y1) / 2.0),
                        rad_default,
                        arrow_len,
                        w,
                        h,
                        wind_dir,
                        wind_speed,
                    )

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
