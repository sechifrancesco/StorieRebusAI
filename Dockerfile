FROM python:3.13-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY agents/ ./agents/
COPY core/ ./core/
COPY locales/ ./locales/
COPY utils/ ./utils/
COPY web/ ./web/
COPY web_app.py ./

# Use a single worker so in-memory JobManager state and SSE streams stay consistent
CMD ["sh", "-c", "uvicorn web.app:app --host 0.0.0.0 --port ${PORT:-8080} --workers 1"]
