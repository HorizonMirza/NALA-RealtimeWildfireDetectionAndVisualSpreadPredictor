"""Merges D-Fire and FLAME into one YOLO dataset. Run from backend/: python training/prepare_dataset.py"""

import re
import shutil
from pathlib import Path
import cv2
import yaml

#config
RAW_DFIRE = Path("raw_data/D-Fire/archive/data")
RAW_FLAME_IMG = Path("raw_data/FLAME/Images")
RAW_FLAME_MASK = Path("raw_data/FLAME/Masks")
OUT_DIR = Path("wildfire_dataset")

FLAME_FIRE_CLASS_ID = 1  #sesuai class D-Fire: 0 = smoke, 1 = fire
MIN_CONTOUR_AREA = 50    #ini buat ignore noise dari mask nya
VAL_RATIO_FROM_DFIRE_TRAIN = 0.15


def natural_sort_key(path: Path):
    #ngesort image di dataset FLAME biar berurutan, biar pas split ga overfit
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", path.name)]


def setup_dirs():
    for split in ["train", "val", "test"]:
        (OUT_DIR / split / "images").mkdir(parents=True, exist_ok=True)
        (OUT_DIR / split / "labels").mkdir(parents=True, exist_ok=True)


def mask_to_yolo_lines(mask_path: Path, class_id: int = 1, min_area: int = 50):
    #ubah mask nya FLAME jadi bound box YOLO
    mask = cv2.imread(str(mask_path), cv2.IMREAD_GRAYSCALE)
    if mask is None:
        return []

    h, w = mask.shape
    _, binary = cv2.threshold(mask, 0, 255, cv2.THRESH_BINARY)
    contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    lines = []
    for cnt in contours:
        if cv2.contourArea(cnt) < min_area:
            continue
        x, y, bw, bh = cv2.boundingRect(cnt)
        xc = (x + bw / 2.0) / w
        yc = (y + bh / 2.0) / h
        nw = bw / w
        nh = bh / h
        lines.append(f"{class_id} {xc:.6f} {yc:.6f} {nw:.6f} {nh:.6f}")
    return lines


def copy_dfire():
    print("Copying D-Fire...")
    train_imgs = sorted((RAW_DFIRE / "train" / "images").glob("*"), key=natural_sort_key)
    val_cutoff = int(len(train_imgs) * (1 - VAL_RATIO_FROM_DFIRE_TRAIN))

    splits = [
        ("train", train_imgs[:val_cutoff], RAW_DFIRE / "train" / "labels"),
        ("val", train_imgs[val_cutoff:], RAW_DFIRE / "train" / "labels"),
        ("test", sorted((RAW_DFIRE / "test" / "images").glob("*"), key=natural_sort_key), RAW_DFIRE / "test" / "labels"),
    ]

    for split_name, img_list, lbl_dir in splits:
        for img_path in img_list:
            if img_path.suffix.lower() not in {".jpg", ".jpeg", ".png"}:
                continue
            dst_img = OUT_DIR / split_name / "images" / f"dfire_{img_path.name}"
            dst_lbl = OUT_DIR / split_name / "labels" / f"dfire_{img_path.stem}.txt"
            src_lbl = lbl_dir / f"{img_path.stem}.txt"

            shutil.copy2(img_path, dst_img)
            if src_lbl.exists():
                shutil.copy2(src_lbl, dst_lbl)
            else:
                dst_lbl.touch()  # Empty .txt for background-only negative images


def process_flame():
    print("Converting and copying FLAME...")
    flame_imgs = sorted(
        [p for p in RAW_FLAME_IMG.glob("*") if p.suffix.lower() in {".jpg", ".jpeg", ".png"}],
        key=natural_sort_key,
    )

    n = len(flame_imgs)
    train_end = int(n * 0.70)
    val_end = int(n * 0.85)

    split_map = [
        ("train", flame_imgs[:train_end]),
        ("val", flame_imgs[train_end:val_end]),
        ("test", flame_imgs[val_end:]),
    ]

    for split_name, img_list in split_map:
        for img_path in img_list:
            mask_path = RAW_FLAME_MASK / f"{img_path.stem}.png"
            if not mask_path.exists():
                mask_path = RAW_FLAME_MASK / f"{img_path.stem}.jpg"

            yolo_lines = mask_to_yolo_lines(mask_path, FLAME_FIRE_CLASS_ID, MIN_CONTOUR_AREA) if mask_path.exists() else []

            dst_img = OUT_DIR / split_name / "images" / f"flame_{img_path.name}"
            dst_lbl = OUT_DIR / split_name / "labels" / f"flame_{img_path.stem}.txt"

            shutil.copy2(img_path, dst_img)
            dst_lbl.write_text("\n".join(yolo_lines))


def write_yaml():
    config = {
        "path": str(OUT_DIR.resolve()),
        "train": "train/images",
        "val": "val/images",
        "test": "test/images",
        "names": {0: "smoke", 1: "fire"},
    }
    with open(OUT_DIR / "dataset.yaml", "w") as f:
        yaml.dump(config, f, sort_keys=False)

    for split in ["train", "val", "test"]:
        n_imgs = len(list((OUT_DIR / split / "images").glob("*")))
        n_lbls = len(list((OUT_DIR / split / "labels").glob("*.txt")))
        print(f"  {split}: {n_imgs} images, {n_lbls} labels")
    print(f"Done! Created {OUT_DIR / 'dataset.yaml'}")


if __name__ == "__main__":
    setup_dirs()
    copy_dfire()
    process_flame()
    write_yaml()
