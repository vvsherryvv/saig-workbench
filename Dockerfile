FROM python:3.12-slim

WORKDIR /workspace
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg && rm -rf /var/lib/apt/lists/*

COPY app/ ./app/
COPY configs/ ./configs/
COPY eval/reports/ ./eval/reports/
COPY media/ ./media/
COPY scripts/ ./scripts/
COPY ui/ ./ui/

EXPOSE 8000
CMD ["python3", "-m", "app.server"]
