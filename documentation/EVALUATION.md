# EVALUATION.md — Model Training & Measured Results

## 1. Status
**The deployed weights (`yolo26s_best.pt`) reach mAP@0.5 = 0.746 on the official D-Fire test set.** This is the number to quote. Details are in section 5.

The validation numbers below were read from the training records stored inside the published weight files. That split mixes D-Fire and FLAME and was also used to pick the best epoch, so do not present these as test accuracy.

| Validation split | YOLO26s (deployed) | RT-DETR-L |
|---|---:|---:|
| mAP@0.5 | 0.621 | 0.580 |
| mAP@0.5:0.95 | 0.330 | 0.316 |
| Precision | 0.714 | 0.720 |
| Recall | 0.579 | 0.526 |
| F1-Score (from precision and recall) | 0.640 | 0.608 |
| Best epoch | 46 | 24 |
| Epochs trained | 60 of 60 | 24 of 60 |

Both were trained at 640 px on the full training split (batch 16 for YOLO26s, 8 for RT-DETR-L). RT-DETR-L was still improving when its record stops, so this is not a fair comparison of the two models.

## 2. Prepare
Python 3.11 and an NVIDIA GPU are recommended.
```bash
cd backend
pip install -r requirements-training.txt
python training/prepare_dataset.py
```
`prepare_dataset.py` merges the datasets into `backend/wildfire_dataset/` with `train`, `val`, and `test` splits. See the top of the script for the folders it expects.

## 3. Measure the deployed weights
```bash
cd backend
mkdir -p models
curl -L -o models/yolo26s_best.pt https://huggingface.co/nvalliant/wildfire-detection-weights/resolve/main/yolo26s_best.pt
python training/evaluate.py --weights models/yolo26s_best.pt
```
This writes `outputs/evaluation.md` with mAP@0.5, mAP@0.5:0.95, precision, recall, F1, per-class results, FPS, and the device used. Copy the tables into section 5.

The result is only fair if none of the test images were used to train those weights. If the original split is gone, retrain first.

## 4. Train and compare models
```bash
cd backend
python training/train_ultralytics.py     # YOLO26s and RT-DETR-L, 60 epochs at 640 px
python training/train_faster_rcnn.py     # Faster R-CNN baseline, 1 epoch
```
Add `--quick` to check that a script runs from start to finish. Numbers from a `--quick` run mean nothing. Results are saved as CSV files in `backend/outputs/`.

## 5. Test results
Measured on 2026-12-24 with `training/evaluate.py` settings (640 px) on the D-Fire test set: 4,306 images, of which 4 were skipped because their label files contain invalid coordinates.

| Class | Labelled objects | mAP@0.5 | mAP@0.5:0.95 | Precision | Recall |
|---|---:|---:|---:|---:|---:|
| **All** | 5,186 | **0.746** | **0.428** | **0.786** | **0.692** |
| Smoke | 2,311 | 0.791 | 0.480 | 0.846 | 0.735 |
| Fire | 2,875 | 0.701 | 0.376 | 0.726 | 0.648 |

F1-Score for all classes: 0.736.

What to keep in mind:
- A recall of 0.69 means that about 3 in 10 labelled fire and smoke objects are missed at that operating point. NALA must not be the only means of detection.
- Only the D-Fire part of the test split was measured. The FLAME drone images in `prepare_dataset.py` were not available, so results on drone footage may differ.
- According to `prepare_dataset.py`, D-Fire test images are never used for training. This could not be checked against the original training run.
- The images came from a public mirror of [D-Fire](https://github.com/gaiasd/DFireDataset) (Venâncio et al., 2022).
