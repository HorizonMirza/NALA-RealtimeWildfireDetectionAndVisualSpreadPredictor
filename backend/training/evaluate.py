"""
Measures trained YOLO weights on the held-out test split and writes a Markdown report.

Run from backend/:
    python training/evaluate.py --weights models/yolo26s_best.pt --data wildfire_dataset/dataset.yaml
"""

import argparse
import platform
import time
from datetime import date
from pathlib import Path

import cv2
import torch
from ultralytics import YOLO

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png"}


def measure_fps(model, img_dir: Path, imgsz: int, num_images: int = 200) -> float:
    """Average predict() throughput on single images, after a short warm-up."""
    # "[!.]*" skips the hidden "._name.jpg" files that macOS adds to archives
    paths = sorted(p for p in Path(img_dir).glob("[!.]*") if p.suffix.lower() in IMAGE_SUFFIXES)[:num_images]
    frames = [f for f in (cv2.imread(str(p)) for p in paths) if f is not None]
    if not frames:
        raise FileNotFoundError(f"No readable images in {img_dir}")
    for frame in frames[:10]:
        model.predict(frame, imgsz=imgsz, verbose=False)
    if torch.cuda.is_available():
        torch.cuda.synchronize()
    start = time.perf_counter()
    for frame in frames:
        model.predict(frame, imgsz=imgsz, verbose=False)
    if torch.cuda.is_available():
        torch.cuda.synchronize()
    return len(frames) / max(time.perf_counter() - start, 1e-6)


def summarise(metrics) -> dict:
    precision, recall = float(metrics.box.mp), float(metrics.box.mr)
    return {
        "mAP@0.5": round(float(metrics.box.map50), 4),
        "mAP@0.5:0.95": round(float(metrics.box.map), 4),
        "Precision": round(precision, 4),
        "Recall": round(recall, 4),
        "F1-Score": round(2 * precision * recall / (precision + recall + 1e-9), 4),
    }


def per_class_rows(metrics, names) -> list:
    rows = []
    for i, class_id in enumerate(metrics.box.ap_class_index):
        p, r, ap50, ap = (float(v) for v in metrics.box.class_result(i))
        rows.append((names[int(class_id)], ap50, ap, p, r))
    return rows


def write_report(path: Path, args, summary: dict, class_rows: list, fps: float) -> None:
    device = torch.cuda.get_device_name(0) if torch.cuda.is_available() else f"CPU ({platform.processor() or 'unknown'})"
    lines = [
        "# YOLO26s test results",
        "",
        f"Measured on {date.today().isoformat()} with `training/evaluate.py`.",
        "",
        f"- Weights: `{args.weights}`",
        f"- Dataset: `{args.data}`, split `test`",
        f"- Image size: {args.imgsz} px",
        f"- Device: {device}",
        "",
        "| Metric | Value |",
        "|---|---:|",
        *(f"| {name} | {value:.4f} |" for name, value in summary.items()),
        f"| FPS | {fps:.1f} |",
        "",
        "| Class | mAP@0.5 | mAP@0.5:0.95 | Precision | Recall |",
        "|---|---:|---:|---:|---:|",
        *(f"| {name} | {ap50:.4f} | {ap:.4f} | {p:.4f} | {r:.4f} |" for name, ap50, ap, p, r in class_rows),
        "",
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--weights", default="models/yolo26s_best.pt")
    parser.add_argument("--data", default="wildfire_dataset/dataset.yaml")
    parser.add_argument("--test-images", default="wildfire_dataset/test/images")
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--report", type=Path, default=Path("outputs/evaluation.md"))
    args = parser.parse_args()

    model = YOLO(args.weights)
    # Speed first: it is quick, so a wrong path shows up before the long accuracy run
    fps = measure_fps(model, Path(args.test_images), args.imgsz)
    metrics = YOLO(args.weights).val(data=args.data, split="test", imgsz=args.imgsz)
    write_report(args.report, args, summarise(metrics), per_class_rows(metrics, model.names), fps)
    print(args.report.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
