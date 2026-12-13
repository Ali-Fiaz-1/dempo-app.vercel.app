FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

RUN apt-get update && apt-get install -y --no-install-recommends libglib2.0-0 libgl1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# CPU-only PyTorch keeps the image small; use a CUDA image on a GPU server.
RUN pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

# Download the pose model at build time so the container starts offline.
RUN python -c "from ultralytics import YOLO; YOLO('yolov8n-pose.pt')"

CMD ["python", "-m", "dempo_ai.demo", "--frames", "30"]
