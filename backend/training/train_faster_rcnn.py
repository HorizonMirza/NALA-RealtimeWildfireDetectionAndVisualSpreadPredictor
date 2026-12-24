"""
Trains Faster R-CNN as a baseline for YOLO26s and measures it on the test split.

Run from backend/:  python training/train_faster_rcnn.py
Pipeline check:     python training/train_faster_rcnn.py --quick   (numbers are meaningless)
"""

import argparse
import time
from pathlib import Path
import cv2
import pandas as pd
import torch
from torch.utils.data import Dataset, DataLoader
from torchvision.models.detection import fasterrcnn_resnet50_fpn_v2, FasterRCNN_ResNet50_FPN_V2_Weights
from torchvision.models.detection.faster_rcnn import FastRCNNPredictor
from torchmetrics.detection.mean_ap import MeanAveragePrecision
from tqdm import tqdm

DATASET_ROOT = Path("wildfire_dataset")
OUT_WEIGHTS = Path("weights/faster_rcnn_best.pth")
OUT_CSV = Path("outputs/benchmark_faster_rcnn.csv")
EPOCHS = 1
BATCH_SIZE = 4
LR = 1e-4
NUM_CLASSES = 3  # 0: background, 1: smoke, 2: fire


class YoloToFRCNNDataset(Dataset):
    def __init__(self, split_dir: Path):
        self.img_dir = split_dir / "images"
        self.lbl_dir = split_dir / "labels"
        self.imgs = sorted([p for p in self.img_dir.glob("*") if p.suffix.lower() in {".jpg", ".jpeg", ".png"}])

    def __len__(self):
        return len(self.imgs)

    def __getitem__(self, idx):
        img_path = self.imgs[idx]
        img = cv2.imread(str(img_path))
        img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        h, w = img.shape[:2]
        img_tensor = torch.from_numpy(img).permute(2, 0, 1).float() / 255.0

        boxes, labels = [], []
        lbl_path = self.lbl_dir / f"{img_path.stem}.txt"
        if lbl_path.exists():
            for line in lbl_path.read_text().strip().splitlines():
                parts = line.split()
                if len(parts) != 5:
                    continue
                cls_id, xc, yc, bw, bh = map(float, parts)
                x1 = max(0.0, (xc - bw / 2) * w)
                y1 = max(0.0, (yc - bh / 2) * h)
                x2 = min(float(w), (xc + bw / 2) * w)
                y2 = min(float(h), (yc + bh / 2) * h)
                if x2 > x1 + 1 and y2 > y1 + 1:
                    boxes.append([x1, y1, x2, y2])
                    labels.append(int(cls_id) + 1)  # Shift: 0->1 (smoke), 1->2 (fire)

        target = {
            "boxes": torch.tensor(boxes, dtype=torch.float32) if boxes else torch.zeros((0, 4), dtype=torch.float32),
            "labels": torch.tensor(labels, dtype=torch.int64) if labels else torch.zeros((0,), dtype=torch.int64),
        }
        return img_tensor, target


def collate_fn(batch):
    return tuple(zip(*batch))


def build_model():
    model = fasterrcnn_resnet50_fpn_v2(weights=FasterRCNN_ResNet50_FPN_V2_Weights.DEFAULT)
    in_features = model.roi_heads.box_predictor.cls_score.in_features
    model.roi_heads.box_predictor = FastRCNNPredictor(in_features, NUM_CLASSES)
    return model


@torch.no_grad()
def evaluate(model, loader, device):
    model.eval()
    metric = MeanAveragePrecision(iou_type="bbox")
    for imgs, targets in tqdm(loader, desc="Evaluating"):
        imgs = [img.to(device) for img in imgs]
        preds = model(imgs)
        preds_cpu = [{k: v.cpu() for k, v in p.items()} for p in preds]
        metric.update(preds_cpu, list(targets))
    return metric.compute()


@torch.no_grad()
def measure_fps(model, dataset, device, num_images: int = 200) -> float:
    model.eval()
    samples = [dataset[i][0].to(device) for i in range(min(num_images, len(dataset)))]
    for s in samples[:10]:
        model([s])
    if device.type == "cuda":
        torch.cuda.synchronize()

    start = time.perf_counter()
    for s in samples:
        model([s])
    if device.type == "cuda":
        torch.cuda.synchronize()
    return len(samples) / max(time.perf_counter() - start, 1e-6)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--quick", action="store_true", help="use only a few images, to check that it runs")
    args = parser.parse_args()

    OUT_WEIGHTS.parent.mkdir(parents=True, exist_ok=True)
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)

    device = torch.device("cuda" if torch.cuda.is_available() else "mps" if torch.backends.mps.is_available() else "cpu")
    print(f"Using device: {device}")

    train_ds = YoloToFRCNNDataset(DATASET_ROOT / "train")
    test_ds = YoloToFRCNNDataset(DATASET_ROOT / "test")
    if args.quick:
        train_ds.imgs = train_ds.imgs[:20]
        test_ds.imgs = test_ds.imgs[:10]
    train_loader = DataLoader(train_ds, batch_size=BATCH_SIZE, shuffle=True, num_workers=2, collate_fn=collate_fn)
    test_loader = DataLoader(test_ds, batch_size=BATCH_SIZE, shuffle=False, num_workers=2, collate_fn=collate_fn)

    model = build_model().to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=LR, weight_decay=1e-4)

    for epoch in range(1, EPOCHS + 1):
        model.train()
        total_loss = 0.0
        for imgs, targets in tqdm(train_loader, desc=f"Epoch {epoch}/{EPOCHS}"):
            imgs = [img.to(device) for img in imgs]
            targets = [{k: v.to(device) for k, v in t.items()} for t in targets]

            loss_dict = model(imgs, targets)
            loss = sum(loss for loss in loss_dict.values())

            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            total_loss += loss.item()

        print(f"Epoch {epoch} Loss: {total_loss / len(train_loader):.4f}")

    torch.save(model.state_dict(), OUT_WEIGHTS)
    res = evaluate(model, test_loader, device)
    fps = measure_fps(model, test_ds, device)

    df = pd.DataFrame([{
        "Model": "Faster R-CNN",
        "mAP@0.5": round(float(res["map_50"]), 4),
        "mAP@0.5:0.95": round(float(res["map"]), 4),
        "FPS": round(fps, 2),
        "Weights": str(OUT_WEIGHTS),
    }])
    print("\n=== Faster R-CNN Benchmark Results ===")
    print(df.to_string(index=False))
    df.to_csv(OUT_CSV, index=False)


if __name__ == "__main__":
    main()
