FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    MPLCONFIGDIR=/tmp/matplotlib \
    YOLO_CONFIG_DIR=/tmp/ultralytics

WORKDIR /app

# System libraries required by OpenCV & video processing
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    ffmpeg \
    libglib2.0-0 \
    libgl1 \
    && rm -rf /var/lib/apt/lists/*

# Install CPU PyTorch first for a smaller, faster image build, then backend requirements
COPY requirements.txt requirements-api.txt ./
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir torch==2.16.0 torchvision==0.29.1 --index-url https://download.pytorch.org/whl/cpu && \
    pip install --no-cache-dir -r requirements.txt

# Copy backend source code
COPY app ./app

# Pre-download trained YOLO26s weights so cold-starts are fast
RUN mkdir -p /app/models /app/outputs && \
    curl -fL -o /app/models/yolo26s_best.pt \
      https://huggingface.co/nvalliant/wildfire-detection-weights/resolve/main/yolo26s_best.pt

ENV MODEL_WEIGHTS_PATH=/app/models/yolo26s_best.pt \
    CORS_ORIGINS=*

# Supports Railway/Render dynamic $PORT and defaults to 7860
EXPOSE 7860

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-7860}"]
