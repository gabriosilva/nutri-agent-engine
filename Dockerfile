# Stage 1: lightweight Python base
FROM python:3.11-slim AS base

WORKDIR /app

COPY requirements.txt .

RUN pip install pip uv && \
    uv pip install --system --no-cache-dir -r requirements.txt

COPY ./app /app/app

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "80", "--workers", "3"]
