# EVALUATION.md — Model Training & Measured Results

## 1. Status
**Validation results are known; test results are not.** The numbers below were read from the training records stored inside the published weight files. They were measured on the validation split, which was also used to pick the best epoch, so they are likely a little optimistic. Do not present them as test accuracy.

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

In practice, a recall of 0.58 means that the model misses about 4 in 10 labelled fire and smoke objects at that operating point. NALA must not be the only means of detection.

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

## 5. Test results
Not measured yet.
