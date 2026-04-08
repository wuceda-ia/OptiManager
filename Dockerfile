# Render (y similares) inyectan PORT. Un solo servicio: React (web/dist) + API.

FROM node:20-bookworm-slim AS frontend
WORKDIR /app/web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
RUN npm run build

FROM python:3.12-slim-bookworm
WORKDIR /app

ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app/src

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt requirements-api.txt ./
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt -r requirements-api.txt \
    && playwright install --with-deps chromium

COPY src ./src
COPY --from=frontend /app/web/dist ./web/dist

RUN mkdir -p signatures data

EXPOSE 8000

CMD ["sh", "-c", "exec uvicorn mantenimiento_saas.api.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
