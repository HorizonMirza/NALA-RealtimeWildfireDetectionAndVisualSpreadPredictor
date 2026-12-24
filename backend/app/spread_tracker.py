"""Offline and stream pipeline: YOLO + BoT-SORT tracking on top of the spread engine."""

import argparse
import json
import math
import time
from pathlib import Path

import cv2
import numpy as np

from app.spread_engine import (
    EXPANDING_GROWTH_PCT,
    Detection,
    SpreadEngine,
    classify_wind_strength,
)

CLASS_COLORS = {"smoke": (0, 255, 255), "fire": (0, 0, 255)}  # BGR: Yellow, Red


def normalize_class(raw_name: str) -> str:
    lower = raw_name.strip().lower()
    return "fire" if "fire" in lower or "flame" in lower else "smoke"


def detections_from_result(result, names):
    """Converts one Ultralytics result into engine detections."""
    boxes = result.boxes
    if boxes is None or len(boxes) == 0:
        return []
    ids = boxes.id.int().cpu().tolist() if getattr(boxes, "id", None) is not None else [None] * len(boxes)
    return [
        Detection(normalize_class(str(names[cls_id])), tuple(float(v) for v in xyxy), float(score), track_id)
        for xyxy, score, cls_id, track_id in zip(
            boxes.xyxy.cpu().numpy(), boxes.conf.cpu().numpy(), boxes.cls.int().cpu().tolist(), ids
        )
    ]


def draw_risk_cone(frame, origin, angle_rad: float, length: float, half_angle_deg: float = 20.0):
    """Draw a semi-transparent orange risk cone projecting predicted fire spread."""
    cx, cy = origin
    half_rad = math.radians(half_angle_deg)
    points = [[int(cx), int(cy)]]
    for angle in (angle_rad - half_rad, angle_rad + half_rad):
        points.append([int(cx + length * math.cos(angle)), int(cy + length * math.sin(angle))])

    overlay = frame.copy()
    cv2.fillPoly(overlay, [np.array(points, dtype=np.int32)], (0, 140, 255))
    cv2.addWeighted(overlay, 0.30, frame, 0.70, 0, frame)

    tip = (int(cx + length * math.cos(angle_rad)), int(cy + length * math.sin(angle_rad)))
    cv2.arrowedLine(frame, (int(cx), int(cy)), tip, (0, 165, 255), 3, tipLength=0.25)


def _status(det) -> str:
    if det.cls_type != "fire":
        return "Detected"
    if det.growth_pct is None:
        return "Tracking"
    if det.expanding:
        return "Expanding"
    return "Receding" if det.growth_pct < -EXPANDING_GROWTH_PCT else "Stable"


def _angle_deg(vec):
    return round(math.degrees(math.atan2(vec[1], vec[0])), 1) if vec is not None else None


def analyse_stream(model, source, conf: float, iou: float, window_frames: int, alpha: float):
    """Yields (frame with detections drawn, FrameAnalysis) for every frame of `source`."""
    engine = SpreadEngine()
    stream = model.track(
        source=source, tracker="botsort.yaml", conf=conf, iou=iou, persist=True, stream=True, verbose=False
    )
    for result in stream:
        frame = result.orig_img.copy()
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        analysis = engine.update(gray, detections_from_result(result, model.names), window_frames, alpha)

        for det in analysis.detections:
            x1, y1, x2, y2 = (int(v) for v in det.box)
            if det.spread is not None:
                growth = max(det.growth_pct or 0.0, 0.0)
                length = min(max(60.0, max(x2 - x1, y2 - y1) * (1.0 + growth / 100.0)), 220.0)
                center = ((x1 + x2) / 2.0, (y1 + y2) / 2.0)
                draw_risk_cone(frame, center, math.atan2(det.spread[1], det.spread[0]), length)
            color = CLASS_COLORS[det.cls_type]
            label = f"ID:{det.track_id} {det.cls_type} {det.score:.2f} | {_status(det)}"
            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
            cv2.putText(frame, label, (x1, max(y1 - 8, 20)), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)

        yield frame, analysis


def process_video_with_spread(
    model_path: str,
    video_path: str,
    output_video_path: str,
    output_json_path: str,
    conf: float = 0.25,
    iou: float = 0.45,
    window_frames: int = 30,
    alpha: float = 0.7,
    show_live: bool = False,
    save_video: bool = True,
):
    # Imported here so that the API can start, and be tested, without loading PyTorch
    from ultralytics import YOLO

    cap = cv2.VideoCapture(video_path)
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    size = (int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)))
    cap.release()

    Path(output_video_path).parent.mkdir(parents=True, exist_ok=True)
    Path(output_json_path).parent.mkdir(parents=True, exist_ok=True)
    writer = cv2.VideoWriter(output_video_path, cv2.VideoWriter_fourcc(*"mp4v"), fps, size) if save_video else None

    alert_logs = []
    frame_count = 0
    started = time.perf_counter()
    try:
        for frame_idx, (frame, analysis) in enumerate(
            analyse_stream(YOLO(model_path), video_path, conf, iou, window_frames, alpha)
        ):
            frame_count += 1
            wind = analysis.wind
            strength = classify_wind_strength(math.hypot(*wind)) if wind is not None else "Unknown"
            if wind is not None:
                text = f"Inferred Wind: {strength} ({_angle_deg(wind)} deg)"
                cv2.putText(frame, text, (20, 35), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2)

            for det in analysis.detections:
                alert_logs.append({
                    "timestamp_sec": round(frame_idx / fps, 2),
                    "frame_id": frame_idx,
                    "track_id": det.track_id,
                    "class_name": det.cls_type,
                    "confidence": round(det.score, 4),
                    "bbox_xyxy": [int(v) for v in det.box],
                    "wind_vx": wind[0] if wind is not None else None,
                    "wind_vy": wind[1] if wind is not None else None,
                    "inferred_wind_angle_deg": _angle_deg(wind),
                    "inferred_wind_strength": strength,
                    "spread_angle_deg": _angle_deg(det.spread),
                    "area_growth_pct": round(det.growth_pct, 1) if det.growth_pct is not None else None,
                    "status": _status(det),
                })

            if writer is not None:
                writer.write(frame)
            if show_live:
                cv2.imshow("Wildfire Real-Time Test (Press Q to quit)", frame)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break
    finally:
        if writer is not None:
            writer.release()
        if show_live:
            cv2.destroyAllWindows()

    Path(output_json_path).write_text(json.dumps(alert_logs, indent=2))
    pipeline_fps = frame_count / max(time.perf_counter() - started, 1e-6)
    print(f"Saved {len(alert_logs)} log entries to {output_json_path}")
    print(f"Video: {fps:.1f} FPS | Pipeline: {pipeline_fps:.2f} FPS including model load")
    return alert_logs


if __name__ == "__main__":
    # Run from backend/: python -m app.spread_tracker --video clip.mp4
    parser = argparse.ArgumentParser(description="Run wildfire tracking and spread prediction on a video.")
    parser.add_argument("--weights", default="models/yolo26s_best.pt")
    parser.add_argument("--video", required=True)
    parser.add_argument("--out-video", default="outputs/tracked_test.mp4")
    parser.add_argument("--out-json", default="outputs/tracked_alerts.json")
    parser.add_argument("--conf", type=float, default=0.25)
    parser.add_argument("--live", action="store_true", help="Show live OpenCV window")
    parser.add_argument("--no-save", action="store_true", help="Skip writing output video for pure FPS benchmark")
    args = parser.parse_args()

    process_video_with_spread(
        model_path=args.weights,
        video_path=args.video,
        output_video_path=args.out_video,
        output_json_path=args.out_json,
        conf=args.conf,
        show_live=args.live,
        save_video=not args.no_save,
    )
