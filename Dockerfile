FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    PIPELINE_DATA_DIR=/tmp/premier-league-analytics-data

WORKDIR /app

COPY requirements.txt ./

RUN pip install --no-cache-dir -r requirements.txt

COPY backend ./backend
COPY pipeline ./pipeline
COPY db ./db
COPY frontend ./frontend
COPY scripts ./scripts

EXPOSE 8000

# Railway injects PORT; fall back to 8000 for local Docker runs.
CMD ["sh", "-c", "uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
