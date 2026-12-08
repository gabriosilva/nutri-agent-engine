FROM python:3.11-slim AS base

WORKDIR /usr/src/

COPY requirements.txt .

RUN pip install pip uv && \
    uv pip install --system --no-cache-dir -r requirements.txt

COPY . .
