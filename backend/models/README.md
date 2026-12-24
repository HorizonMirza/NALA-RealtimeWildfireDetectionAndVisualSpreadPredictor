# Trained Model Weights (`backend/models/`)

Place the trained **YOLO26s** wildfire & smoke detection weights in this directory as:

```
backend/models/yolo26s_best.pt
```

### Download Pre-Trained Weights
The server downloads this file by itself the first time it needs the model. You can also download `yolo26s_best.pt` (~19.35 MB) directly from Hugging Face:

```bash
curl -L -o backend/models/yolo26s_best.pt \
  https://huggingface.co/nvalliant/wildfire-detection-weights/resolve/main/yolo26s_best.pt
```

> Large weight files (`*.pt`, `*.pth`, `*.onnx`, `*.engine`, `*.weights`) are ignored by `.gitignore` so the Git repository stays lightweight and clean.
