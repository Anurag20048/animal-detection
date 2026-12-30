FROM python:3.11-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 WILDLIFE_DATA_DIR=/data
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 libgomp1 && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY wildlife wildlife
COPY web web
COPY reports reports
COPY yolov8s.pt .
RUN useradd -m wildlife && mkdir -p /data && chown -R wildlife:wildlife /data /app
USER wildlife
EXPOSE 8000
CMD ["python","-m","uvicorn","wildlife.api:app","--host","0.0.0.0","--port","8000"]
