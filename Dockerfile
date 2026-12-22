# Single-container production build for ReadyReach Mumbai (SIMULATED prototype)
# Runs FastAPI + built React SPA + WebSockets on a SINGLE backend worker (--workers 1)
# because demo SQLite state and readyreach_v4 InboundLedger are single-process.

FROM node:22-alpine AS frontend-build
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim AS runtime
WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_ENV=production \
    SIMULATED_MODE=true \
    SERVE_STATIC=true \
    STATIC_DIR=/app/frontend/dist \
    DB_PATH=/tmp/readyreach.sqlite3 \
    ROUTING_PROVIDER=demo \
    SIM_DEFAULT_SCENARIO=canonical_stroke_monsoon \
    SIM_DEFAULT_SEED=2026 \
    SIM_START_UTC=2026-12-21T13:00:00Z \
    PORT=8000

COPY readyreach_v4 /app/readyreach_v4
COPY backend /app/backend
COPY data /app/data
COPY simulator /app/simulator
COPY docs/results /app/simulator/outputs/full_eval
COPY --from=frontend-build /app/frontend/dist /app/frontend/dist

RUN pip install --no-cache-dir -e /app/readyreach_v4 \
    && pip install --no-cache-dir fastapi uvicorn[standard] pydantic httpx pyyaml python-dotenv numpy pandas matplotlib

WORKDIR /app/backend
EXPOSE 8000
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1"]
