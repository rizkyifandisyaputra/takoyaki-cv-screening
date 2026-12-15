FROM python:3.12-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1

COPY api/requirements.txt api-requirements.txt
COPY backend/requirements.txt backend-requirements.txt
RUN pip install --upgrade pip && pip install -r api-requirements.txt -r backend-requirements.txt

COPY api ./api
COPY backend ./backend

CMD ["sh", "-c", "(cd /app/api && uvicorn api:app --host 127.0.0.1 --port 8001 &) && cd /app/backend && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
