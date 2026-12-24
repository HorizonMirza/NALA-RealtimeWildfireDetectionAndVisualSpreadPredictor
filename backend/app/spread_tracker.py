import argparse
import json
import math
from collections import defaultdict, deque
from pathlib import Path
import cv2
import numpy as np
from ultralytics import YOLO
import time #temp

CLASS_COLORS = {"smoke": (0, 255, 255), "fire": (0, 0, 255)}  # BGR: Yellow, Red


def classify_wind_strength(mag: float) -> str:
    if mag < 1.0:
        return "Calm"
    elif mag < 3.0:
        return "Moderate"
    return "Strong"


EXPANDING_GROWTH_PCT = 10.0  # Area growth over the window that counts as "Expanding"
MIN_SPREAD_MAGNITUDE = 0.1  # px/frame; below this the direction is only box jitter


def fire_velocity(history):
    """Mean fire-box displacement (vx, vy) in px/frame over a history of (xc, yc, area)."""
    if len(history) < 2:
        return None
    x0, y0, _ = history[0]
    x1, y1, _ = history[-1]
    steps = len(history) - 1
    return (x1 - x0) / steps, (y1 - y0) / steps


def area_growth_percent(history) -> float:
    a0, a1 = history[0][2], history[-1][2]
    return ((a1 - a0) / max(a0, 1.0)) * 100.0


def fuse_spread_vector(fire_vec, wind_vec, alpha: float):
    """
    Blend apparent wind and fire momentum: alpha * wind + (1 - alpha) * fire.

    A source that is not available is left out and the other is used on its own.
    Returns None when no spread direction can be inferred.
    """
    alpha = min(1.0, max(0.0, alpha))
    sources = [(v, k) for v, k in ((wind_vec, alpha), (fire_vec, 1.0 - alpha)) if v is not None and k > 0.0]
    if not sources:
        return None
    total = sum(k for _, k in sources)
    vx = sum(v[0] * k for v, k in sources) / total
    vy = sum(v[1] * k for v, k in sources) / total
    if math.hypot(vx, vy) < MIN_SPREAD_MAGNITUDE:
        return None
    return vx, vy


def draw_risk_cone(frame, origin, angle_rad: float, length: float, half_angle_deg: float = 20.0):
    """Draw a semi-transparent orange risk cone projecting predicted fire spread."""
    cx, cy = origin
    half_rad = math.radians(half_angle_deg)
    p1 = (int(cx + length * math.cos(angle_rad - half_rad)), int(cy + length * math.sin(angle_rad - half_rad)))
    p2 = (int(cx + length * math.cos(angle_rad + half_rad)), int(cy + length * math.sin(angle_rad + half_rad)))

    overlay = frame.copy()
    pts = np.array([[int(cx), int(cy)], p1, p2], dtype=np.int32)
    cv2.fillPoly(overlay, [pts], (0, 140, 255))
    cv2.addWeighted(overlay, 0.30, frame, 0.70, 0, frame)

    tip = (int(cx + length * math.cos(angle_rad)), int(cy + length * math.sin(angle_rad)))
    cv2.arrowedLine(frame, (int(cx), int(cy)), tip, (0, 165, 255), 3, tipLength=0.25)


def estimate_smoke_wind(prev_gray, curr_gray, smoke_boxes):
    """Compute apparent wind vector (vx, vy) from Optical Flow inside smoke boxes."""
    if prev_gray is None or not smoke_boxes:
        return None

    h, w = curr_gray.shape[:2]
    vx_samples, vy_samples = [], []

    for x1, y1, x2, y2 in smoke_boxes:
        x1, y1 = max(0, x1), max(0, y1)
        x2, y2 = min(w, x2), min(h, y2)
        if x2 - x1 < 16 or y2 - y1 < 16:
            continue

        roi_prev = prev_gray[y1:y2, x1:x2]
        roi_curr = curr_gray[y1:y2, x1:x2]
        flow = cv2.calcOpticalFlowFarneback(roi_prev, roi_curr, None, 0.5, 3, 15, 3, 5, 1.2, 0)
        mag = np.hypot(flow[..., 0], flow[..., 1])

        # Ignore static background pixels inside the box corners
        moving = mag > 0.5
        if np.any(moving):
            vx_samples.append(float(np.median(flow[..., 0][moving])))
            vy_samples.append(float(np.median(flow[..., 1][moving])))

    if not vx_samples:
        return None
    return float(np.median(vx_samples)), float(np.median(vy_samples))


def process_video_with_spread(
    model_path: str,
    video_path: str,
    output_video_path: str,
    output_json_path: str,
    conf: float = 0.25,
    iou: float = 0.45,
    window_frames: int = 30,
    alpha: float = 0.7,
    show_live: bool = False, #nanti apus
    save_video: bool = True, #nanti apus
):
    model = YOLO(model_path)
    cap = cv2.VideoCapture(video_path)
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    cap.release()

    Path(output_video_path).parent.mkdir(parents=True, exist_ok=True)
    Path(output_json_path).parent.mkdir(parents=True, exist_ok=True)

    # writer = cv2.VideoWriter(output_video_path, cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
    writer = (
        cv2.VideoWriter(output_video_path, cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
        if save_video
        else None
    )
    fire_history = defaultdict(lambda: deque(maxlen=window_frames))
    wind_history = deque(maxlen=15)  # Smooth apparent wind over ~0.5s
    prev_gray = None
    alert_logs = []

    stream = model.track(
        source=video_path,
        tracker="botsort.yaml",
        conf=conf,
        iou=iou,
        persist=True,
        stream=True,
        verbose=False,
    )

    #temp
    warmup_frames = 10
    frame_times = []
    t_prev = time.perf_counter()

    for frame_idx, result in enumerate(stream):
        frame = result.orig_img.copy()
        curr_gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        timestamp_sec = round(frame_idx / fps, 2)

        smoke_boxes = []
        detections = []

        if result.boxes is not None and len(result.boxes) > 0:
            xyxy_list = result.boxes.xyxy.cpu().numpy()
            xywh_list = result.boxes.xywh.cpu().numpy()
            confs = result.boxes.conf.cpu().numpy()
            clss = result.boxes.cls.int().cpu().tolist()
            ids = result.boxes.id.int().cpu().tolist() if result.boxes.id is not None else [-1] * len(clss)

            for xyxy, xywh, score, cls_id, track_id in zip(xyxy_list, xywh_list, confs, clss, ids):
                cls_name = model.names[cls_id]
                x1, y1, x2, y2 = map(int, xyxy)
                if cls_name == "smoke":
                    smoke_boxes.append((x1, y1, x2, y2))
                detections.append((cls_name, (x1, y1, x2, y2), xywh, float(score), track_id))

        # Stage 2: Infer apparent wind from smoke boxes
        wind_vec = estimate_smoke_wind(prev_gray, curr_gray, smoke_boxes)
        if wind_vec is not None:
            wind_history.append(wind_vec)

        if wind_history:
            wind_vx = float(np.mean([v[0] for v in wind_history]))
            wind_vy = float(np.mean([v[1] for v in wind_history]))
            wind_mag = float(math.hypot(wind_vx, wind_vy))
            wind_angle_deg = round(math.degrees(math.atan2(wind_vy, wind_vx)), 1)
            wind_strength = classify_wind_strength(wind_mag)
            cv2.putText(
                frame,
                f"Inferred Wind: {wind_strength} ({wind_angle_deg} deg)",
                (20, 35),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.8,
                (0, 255, 255),
                2,
            )
        else:
            wind_vx, wind_vy, wind_mag, wind_angle_deg, wind_strength = None, None, 0.0, None, "Unknown"

        # Stage 3: Fire momentum + Wind fusion -> Risk Cone
        for cls_name, (x1, y1, x2, y2), (xc, yc, bw, bh), score, track_id in detections:
            color = CLASS_COLORS.get(cls_name, (255, 255, 255))
            spread_angle_deg = None
            area_growth_pct = None
            status = "Detected"

            if cls_name == "fire" and track_id != -1:
                area = float(bw * bh)
                fire_history[track_id].append((float(xc), float(yc), area))
                status = "Tracking"

                if len(fire_history[track_id]) == window_frames:
                    area_growth_pct = round(area_growth_percent(fire_history[track_id]), 1)

                    if area_growth_pct > EXPANDING_GROWTH_PCT:
                        status = "Expanding"
                    elif area_growth_pct < -EXPANDING_GROWTH_PCT:
                        status = "Receding"
                    else:
                        status = "Stable"

                    wind_mean = (wind_vx, wind_vy) if wind_vx is not None else None
                    spread_vec = fuse_spread_vector(fire_velocity(fire_history[track_id]), wind_mean, alpha)
                    if spread_vec is not None:
                        spread_rad = math.atan2(spread_vec[1], spread_vec[0])
                        spread_angle_deg = round(math.degrees(spread_rad), 1)
                        cone_len = min(max(60.0, max(bw, bh) * (1.0 + max(area_growth_pct, 0.0) / 100.0)), 220.0)
                        draw_risk_cone(frame, (xc, yc), spread_rad, cone_len)

            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
            label = f"ID:{track_id} {cls_name} {score:.2f} | {status}"
            cv2.putText(frame, label, (x1, max(y1 - 8, 20)), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)

            alert_logs.append({
                "timestamp_sec": timestamp_sec,
                "frame_id": frame_idx,
                "track_id": track_id,
                "class_name": cls_name,
                "confidence": round(score, 4),
                "bbox_xyxy": [x1, y1, x2, y2],
                "wind_vx": wind_vx,
                "wind_vy": wind_vy,
                "inferred_wind_angle_deg": wind_angle_deg,
                "inferred_wind_strength": wind_strength,
                "spread_angle_deg": spread_angle_deg,
                "area_growth_pct": area_growth_pct,
                "status": status,
            })

        prev_gray = curr_gray
        # writer.write(frame)
        #temp
        t_now = time.perf_counter()
        dt = t_now - t_prev
        t_prev = t_now

        if frame_idx >= warmup_frames:
            frame_times.append(dt)

        live_fps = 1.0 / max(dt, 1e-6)
        cv2.putText(frame, f"FPS: {live_fps:.1f}", (20, 70), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)

        if save_video:
            writer.write(frame)
        if show_live:
            cv2.imshow("Wildfire Real-Time Test (Press Q to quit)", frame)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break

    # writer.release()
    if writer is not None:
        writer.release()
    Path(output_json_path).write_text(json.dumps(alert_logs, indent=2))
    print(f"Saved tracked video to {output_video_path} and {len(alert_logs)} log entries to {output_json_path}")

    #temp
    if show_live:
        cv2.destroyAllWindows()

    if frame_times:
        avg_ms = (sum(frame_times) / len(frame_times)) * 1000
        avg_fps = 1000.0 / avg_ms
        verdict = "REAL-TIME PASS" if avg_fps >= fps else "BELOW REAL-TIME"
        print(f"[{verdict}] Video: {fps:.1f} FPS | Pipeline: {avg_fps:.2f} FPS ({avg_ms:.1f} ms/frame)")
    #---

    return alert_logs

def stream_video_with_spread(
    model,
    source,  # 0 for webcam, "rtsp://..." for drone, or path to .mp4
    conf: float = 0.25,
    iou: float = 0.45,
    window_frames: int = 30,
    alpha: float = 0.7,
):
    fire_history = defaultdict(lambda: deque(maxlen=window_frames))
    wind_history = deque(maxlen=15)
    prev_gray = None
    t_prev = time.perf_counter()

    stream = model.track(
        source=source,
        tracker="botsort.yaml",
        conf=conf,
        iou=iou,
        persist=True,
        stream=True,
        verbose=False,
    )

    for result in stream:
        frame = result.orig_img.copy()
        curr_gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

        smoke_boxes, detections = [], []
        if result.boxes is not None and len(result.boxes) > 0:
            for xyxy, xywh, score, cls_id, track_id in zip(
                result.boxes.xyxy.cpu().numpy(),
                result.boxes.xywh.cpu().numpy(),
                result.boxes.conf.cpu().numpy(),
                result.boxes.cls.int().cpu().tolist(),
                result.boxes.id.int().cpu().tolist() if result.boxes.id is not None else [-1] * len(result.boxes),
            ):
                cls_name = model.names[cls_id]
                x1, y1, x2, y2 = map(int, xyxy)
                if cls_name == "smoke":
                    smoke_boxes.append((x1, y1, x2, y2))
                detections.append((cls_name, (x1, y1, x2, y2), xywh, float(score), track_id))

        # Wind inference
        wind_vec = estimate_smoke_wind(prev_gray, curr_gray, smoke_boxes)
        if wind_vec is not None:
            wind_history.append(wind_vec)

        wind_vx = float(np.mean([v[0] for v in wind_history])) if wind_history else None
        wind_vy = float(np.mean([v[1] for v in wind_history])) if wind_history else None
        wind_strength = classify_wind_strength(math.hypot(wind_vx, wind_vy)) if wind_vx is not None else "Unknown"

        expanding_count = 0
        for cls_name, (x1, y1, x2, y2), (xc, yc, bw, bh), score, track_id in detections:
            color = CLASS_COLORS.get(cls_name, (255, 255, 255))
            status = "Detected"

            if cls_name == "fire" and track_id != -1:
                area = float(bw * bh)
                fire_history[track_id].append((float(xc), float(yc), area))
                status = "Tracking"
                if len(fire_history[track_id]) == window_frames:
                    growth = area_growth_percent(fire_history[track_id])
                    status = (
                        "Expanding" if growth > EXPANDING_GROWTH_PCT
                        else "Receding" if growth < -EXPANDING_GROWTH_PCT
                        else "Stable"
                    )
                    if status == "Expanding":
                        expanding_count += 1

                    wind_mean = (wind_vx, wind_vy) if wind_vx is not None else None
                    spread_vec = fuse_spread_vector(fire_velocity(fire_history[track_id]), wind_mean, alpha)
                    if spread_vec is not None:
                        cone_len = min(max(60.0, max(bw, bh) * (1.0 + max(growth, 0.0) / 100.0)), 220.0)
                        draw_risk_cone(frame, (xc, yc), math.atan2(spread_vec[1], spread_vec[0]), cone_len)

            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
            cv2.putText(frame, f"ID:{track_id} {cls_name} {score:.2f} | {status}", (x1, max(y1 - 8, 20)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)

        t_now = time.perf_counter()
        fps = 1.0 / max(t_now - t_prev, 1e-6)
        t_prev = t_now
        prev_gray = curr_gray

        yield frame, {
            "fps": round(fps, 1),
            "detections": len(detections),
            "expanding": expanding_count,
            "wind": wind_strength,
        }

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run Wildfire Tracking & Spread Prediction on a video.")
    parser.add_argument("--weights", type=str, default="runs/detect/benchmark_runs/YOLO26s/weights/best.pt")
    parser.add_argument("--video", type=str, required=True)
    parser.add_argument("--out-video", type=str, default="outputs/tracked_test.mp4")
    parser.add_argument("--out-json", type=str, default="outputs/tracked_alerts.json")
    parser.add_argument("--conf", type=float, default=0.25)
    # args = parser.parse_args()

    # process_video_with_spread(
    #     model_path=args.weights,
    #     video_path=args.video,
    #     output_video_path=args.out_video,
    #     output_json_path=args.out_json,
    #     conf=args.conf,
    # )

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