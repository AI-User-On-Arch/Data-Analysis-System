# syntax=docker/dockerfile:1

# --- Stage 1: build the TypeScript dashboard -------------------------------
FROM node:20-alpine AS dashboard-build
WORKDIR /build/dashboard
# Copy the full dashboard source in one layer so any change invalidates the
# cached build and the image always ships the freshly built assets.
COPY dashboard/ ./
RUN npm ci && rm -rf dist && npm run build

# --- Stage 2: Python runtime serving API + static dashboard ----------------
FROM python:3.12-slim AS runtime
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    COMPANY_DASHBOARD_DIR=/app/dashboard/dist
COPY pyproject.toml uv.lock ./
COPY src ./src
RUN pip install --no-cache-dir .
COPY --from=dashboard-build /build/dashboard/dist ./dashboard/dist
EXPOSE 8020
CMD ["company", "serve", "--host", "0.0.0.0", "--port", "8020"]
