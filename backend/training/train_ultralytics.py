"""
Trains YOLO26s and RT-DETR-L on the same data and compares them on the test split.

Run from backend/:  python training/train_ultralytics.py
Pipeline check:     python training/train_ultralytics.py --quick   (numbers are meaningless)
"""

import argparse
from pathlib import Path

import pandas as pd
from ultralytics import RTDETR, YOLO

from evaluate import measure_fps, summarise

DATA_YAML = "wildfire_dataset/dataset.yaml"
TEST_IMG_DIR = Path("wildfire_dataset/test/images")
OUT_CSV = Path("outputs/benchmark_ultralytics.csv")

MODELS = [
    ("YOLO26s", YOLO, "yolo26s.pt", 16),
    ("RT-DETR-L", RTDETR, "rtdetr-l.pt", 8),
]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--epochs", type=int, default=60)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--quick", action="store_true", help="1 epoch on 1%% of the data, only to check that it runs")
    args = parser.parse_args()
    epochs, imgsz, fraction = (1, 320, 0.01) if args.quick else (args.epochs, args.imgsz, 1.0)

    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    results = []

    for name, cls, weights, batch_size in MODELS:
        print(f"\n=== Training {name} ===")
        model = cls(weights)
        model.train(
            data=DATA_YAML,
            epochs=epochs,
            imgsz=imgsz,
            batch=batch_size,
            fraction=fraction,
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
        metrics = best_model.val(data=DATA_YAML, split="test", imgsz=imgsz)
        results.append({
            "Model": name,
            **summarise(metrics),
            "FPS": round(measure_fps(best_model, TEST_IMG_DIR, imgsz), 2),
            "Epochs": epochs,
            "Image size": imgsz,
            "Weights": str(best_weights),
        })

    df = pd.DataFrame(results)
    print("\n=== Ultralytics Benchmark Results ===")
    print(df.to_string(index=False))
    df.to_csv(OUT_CSV, index=False)


if __name__ == "__main__":
    main()
