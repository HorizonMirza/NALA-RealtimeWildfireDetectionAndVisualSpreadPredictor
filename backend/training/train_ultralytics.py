import time
from pathlib import Path
import cv2
import pandas as pd
import torch
from ultralytics import YOLO, RTDETR

DATA_YAML = "wildfire_dataset/dataset.yaml"
TEST_IMG_DIR = Path("wildfire_dataset/test/images")
OUT_CSV = Path("outputs/benchmark_ultralytics.csv")
EPOCHS = 2 #ganti 60 lagi nanti
IMGSZ = 320 #ganti 640 lagi nanti

MODELS = [
    ("YOLO26s", YOLO, "yolo26s.pt", 8), #nanti ganti 16
    ("RT-DETR-L", RTDETR, "rtdetr-l.pt", 4), #nanti ganti 8
]


def measure_fps(model, img_dir: Path, num_images: int = 20) -> float: #num_images nanti jadi 200
    img_paths = [p for p in img_dir.glob("*") if p.suffix.lower() in {".jpg", ".jpeg", ".png"}][:num_images]
    frames = [cv2.imread(str(p)) for p in img_paths]
    frames = [f for f in frames if f is not None]

    for f in frames[:10]:
        model.predict(f, imgsz=IMGSZ, verbose=False)
    if torch.cuda.is_available():
        torch.cuda.synchronize()

    start = time.perf_counter()
    for f in frames:
        model.predict(f, imgsz=IMGSZ, verbose=False)
    if torch.cuda.is_available():
        torch.cuda.synchronize()
    return len(frames) / max(time.perf_counter() - start, 1e-6)


def main():
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    results = []

    for name, cls, weights, batch_size in MODELS:
        print(f"\n=== Training {name} ===")
        model = cls(weights)
        model.train(
            data=DATA_YAML,
            epochs=EPOCHS,
            imgsz=IMGSZ,
            batch=batch_size,
            fraction=[40, 10, 10], #nanti apus
            patience=15,
            seed=42,
            project="benchmark_runs",
            name=name,
            exist_ok=True,
        )

        best_weights = Path(model.trainer.best)
        if not best_weights.exists():
            best_weights = Path(model.trainer.last)

        best_model = cls(str(best_weights))
        m = best_model.val(data=DATA_YAML, split="test", imgsz=IMGSZ)
        fps = measure_fps(best_model, TEST_IMG_DIR)

        p, r = float(m.box.mp), float(m.box.mr)
        f1 = 2 * p * r / (p + r + 1e-9)
        results.append({
            "Model": name,
            "mAP@0.5": round(float(m.box.map50), 4),
            "mAP@0.5:0.95": round(float(m.box.map), 4),
            "Precision": round(p, 4),
            "Recall": round(r, 4),
            "F1-Score": round(f1, 4),
            "FPS": round(fps, 2),
            "Weights": str(best_weights),
        })

    df = pd.DataFrame(results)
    print("\n=== Ultralytics Benchmark Results ===")
    print(df.to_string(index=False))
    df.to_csv(OUT_CSV, index=False)


if __name__ == "__main__":
    main()