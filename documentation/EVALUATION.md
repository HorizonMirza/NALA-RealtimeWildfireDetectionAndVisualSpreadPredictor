# EVALUATION.md — Model Training & Measured Results

## 1. Status
**No test results have been recorded for the deployed weights (`yolo26s_best.pt`) yet.** Until they are, do not quote an accuracy for NALA. Earlier versions of the training scripts used shortened trial settings (a few epochs on a small part of the data), so any numbers from those runs are not a benchmark either.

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
python training/evaluate.py --weights models/yolo26s_best.pt
```
This writes `outputs/evaluation.md` with mAP@0.5, mAP@0.5:0.95, precision, recall, F1, per-class results, FPS, and the device used. Copy the tables into section 5.

The result is only fair if none of the test images were used to train those weights. If the original split is gone, retrain first.

## 4. Train and compare models
```bash
cd backend
python training/train_ultralytics.py     # YOLO26s and RT-DETR-L, 60 epochs at 640 px
python training/train_faster_rcnn.py     # Faster R-CNN baseline, 12 epochs
```
Add `--quick` to check that a script runs from start to finish. Numbers from a `--quick` run mean nothing. Results are saved as CSV files in `backend/outputs/`.

## 5. Results
Not measured yet.
