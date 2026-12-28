FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Install Linux libraries required by OpenCV
RUN apt-get update && apt-get install -y --no-install-recommends \
    libxcb1 \
    libgl1 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt /app/backend/requirements.txt

RUN pip install --no-cache-dir -r /app/backend/requirements.txt

COPY backend/app /app/backend/app
COPY ml/weights /app/ml/weights

COPY start.sh /app/start.sh
RUN chmod +x /app/start.sh

WORKDIR /app/backend

ENV DPD_DATABASE_URL=sqlite:////data/dpd.sqlite3
ENV DPD_YOLO_WEIGHTS=/app/ml/weights/best.pt
ENV DPD_STORAGE_DIR=/data/storage

CMD ["/app/start.sh"]
