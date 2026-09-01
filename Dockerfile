# =============================================================================
# Nyra — Optimized Multi-Stage Production Dockerfile
# =============================================================================
# Stage 0: Frontend build
# Stage 1: Backend dependencies (cached layer)
# Stage 2: Production runtime (minimal image)
# Stage 3: Development (optional)
# =============================================================================

# ---------------------------------------------------------------------------
# Build arguments for metadata
# ---------------------------------------------------------------------------
ARG PYTHON_VERSION=3.12
ARG NODE_VERSION=24
ARG BUILD_DATE=""
ARG VCS_REF=""

# ---------------------------------------------------------------------------
# Stage 0: Frontend build
# ---------------------------------------------------------------------------
FROM node:${NODE_VERSION}-alpine AS frontend-builder

WORKDIR /frontend

COPY frontend/package.json frontend/pnpm-lock.yaml ./
RUN corepack enable pnpm && pnpm install --frozen-lockfile --prod=false

COPY frontend/ .
RUN pnpm build

# ---------------------------------------------------------------------------
# Stage 1: Builder — install dependencies in a throwaway layer
# ---------------------------------------------------------------------------
FROM python:3.12-slim AS builder

WORKDIR /build

# System deps for building wheels
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc libpq-dev libffi-dev && \
    rm -rf /var/lib/apt/lists/*

# Install Python dependencies (cached layer)
COPY pyproject.toml ./
RUN pip install --no-cache-dir --prefix=/install \
    --no-compile \
    fastapi>=0.115.0 \
    uvicorn[standard]>=0.30.0 \
    sqlalchemy[asyncio]>=2.0.0 \
    alembic>=1.13.0 \
    aiosqlite>=0.20.0 \
    asyncpg>=0.29.0 \
    pydantic>=2.0.0 \
    pydantic-settings>=2.0.0 \
    python-jose[cryptography]>=3.3.0 \
    passlib[bcrypt]>=1.7.4 \
    bcrypt==4.0.1 \
    python-multipart>=0.0.9 \
    httpx>=0.27.0 \
    python-dotenv>=1.0.0

# ---------------------------------------------------------------------------
# Stage 2: Production — minimal runtime image
# ---------------------------------------------------------------------------
FROM python:3.12-slim AS production

# Image metadata
LABEL org.opencontainers.image.title="Nyra" \
      org.opencontainers.image.description="Nyra — Premium AI Companion Platform" \
      org.opencontainers.image.vendor="Nyra" \
      org.opencontainers.image.source="https://github.com/nyra/nyra" \
      org.opencontainers.image.created="${BUILD_DATE}" \
      org.opencontainers.image.revision="${VCS_REF}"

# Security: non-root user
RUN groupadd -r nyra && useradd -r -g nyra -d /app -s /sbin/nologin nyra

# Runtime system deps only (no gcc, no dev headers)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 curl tini && \
    rm -rf /var/lib/apt/lists/* && \
    rm -rf /var/cache/apt/archives/*

WORKDIR /app

# Copy pre-built Python packages from builder
COPY --from=builder /install /usr/local

# Copy application code (order matters for layer caching)
COPY config/ ./config/
COPY database/ ./database/
COPY api/ ./api/
COPY services/ ./services/
COPY security/ ./security/
COPY agent_framework/ ./agent_framework/
COPY learning/ ./learning/
COPY skills/ ./skills/
COPY performance/ ./performance/
COPY observability/ ./observability/
COPY personality/ ./personality/
COPY emotion/ ./emotion/
COPY brain/ ./brain/
COPY memory/ ./memory/
COPY agent.py prompts.py tools.py ./
COPY nyra/ ./nyra/

# Copy Alembic for migrations
COPY alembic.ini ./
COPY alembic/ ./alembic/

# Copy built frontend
COPY --from=frontend-builder /frontend/.next ./frontend/.next
COPY --from=frontend-builder /frontend/public ./frontend/public
COPY --from=frontend-builder /frontend/package.json ./frontend/package.json
COPY --from=frontend-builder /frontend/next.config.ts ./frontend/next.config.ts
COPY --from=frontend-builder /frontend/tsconfig.json ./frontend/tsconfig.json
COPY --from=frontend-builder /frontend/app-config.ts ./frontend/app-config.ts
COPY --from=frontend-builder /frontend/app ./frontend/app
COPY --from=frontend-builder /frontend/components ./frontend/components
COPY --from=frontend-builder /frontend/hooks ./frontend/hooks
COPY --from=frontend-builder /frontend/lib ./frontend/lib
COPY --from=frontend-builder /frontend/styles ./frontend/styles
COPY --from=frontend-builder /frontend/fonts ./frontend/fonts

# Create upload directories
RUN mkdir -p /app/uploads/temp && chown -R nyra:nyra /app

# Health check
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# Environment: production defaults
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    ENVIRONMENT=production \
    APP_NAME=Nyra \
    PORT=8000 \
    PYTHONPATH=/app

# Switch to non-root
USER nyra

EXPOSE 8000

# Use tini as init process for proper signal handling
ENTRYPOINT ["tini", "--"]

# Run with production-grade settings
CMD ["uvicorn", "nyra.main:app", \
     "--host", "0.0.0.0", \
     "--port", "8000", \
     "--workers", "4", \
     "--loop", "uvloop", \
     "--http", "httptools", \
     "--limit-concurrency", "1000", \
     "--timeout-keep-alive", "65", \
     "--proxy-headers", \
     "--forwarded-allow-ips", "10.0.0.0/8,172.16.0.0/12,192.168.0.0/16"]

# ---------------------------------------------------------------------------
# Stage 3: Development (optional)
# ---------------------------------------------------------------------------
FROM python:${PYTHON_VERSION}-slim AS development

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc libpq-dev curl && \
    rm -rf /var/lib/apt/lists/*

COPY pyproject.toml ./
RUN pip install --no-cache-dir -e ".[dev,quality]"

COPY . .

RUN mkdir -p uploads/temp

EXPOSE 8000

CMD ["uvicorn", "nyra.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]
