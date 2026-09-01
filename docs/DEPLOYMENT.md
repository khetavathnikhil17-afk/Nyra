# Deployment Guide

## Prerequisites

- Python 3.10+
- Docker & Docker Compose (for containerized deployment)
- PostgreSQL 15+ (production) or SQLite (development)
- Redis 7+ (optional, for production security state)

---

## Quick Start (Development)

```bash
# Clone and setup
git clone <repo-url>
cd nyra
python -m venv .venv
.venv\Scripts\activate  # Windows
pip install -r requirements.txt

# Configure
cp .env.example .env
# Edit .env with your SECRET_KEY (required)

# Run
python -m uvicorn nyra.main:app --reload --host 0.0.0.0 --port 8000
```

App available at `http://localhost:8000`. Docs at `http://localhost:8000/docs` (DEBUG mode).

---

## Environment Variables

### Required

| Variable | Description | Example |
|----------|-------------|---------|
| `SECRET_KEY` | JWT signing secret (64 hex chars) | `python -c "import secrets; print(secrets.token_hex(32))"` |

### Database

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | `sqlite+aiosqlite:///./nyra.db` | Async SQLAlchemy URL |

**Production PostgreSQL:**
```
DATABASE_URL=postgresql+asyncpg://user:pass@localhost:5432/nyra
```

### Redis (Optional but Recommended)

| Variable | Default | Description |
|----------|---------|-------------|
| `REDIS_URL` | "" | Redis connection URL |

```
REDIS_URL=redis://localhost:6379/0
```

When configured, security state (tokens, sessions, rate limits, audit logs) persists across restarts.

### Storage

| Variable | Default | Description |
|----------|---------|-------------|
| `STORAGE_ROOT` | `./uploads` | File upload root |
| `TEMP_STORAGE_ROOT` | `./uploads/temp` | Temporary file root |
| `MAX_UPLOAD_SIZE_MB` | 50 | Max upload size |

### External Services

| Variable | Description |
|----------|-------------|
| `LIVEKIT_URL` | LiveKit server URL for voice |
| `LIVEKIT_API_KEY` | LiveKit API key |
| `LIVEKIT_API_SECRET` | LiveKit API secret |
| `GOOGLE_API_KEY` | Google API key |
| `MEM0_API_KEY` | Mem0 memory service key |

### CORS

| Variable | Default | Description |
|----------|---------|-------------|
| `CORS_ORIGINS` | `["http://localhost:3000", "http://localhost:8000"]` | Allowed origins |

---

## Docker Deployment

### Development

```bash
docker-compose up
```

### Production

```bash
docker-compose -f docker-compose.prod.yml up -d
```

### Dockerfile

Multi-stage build:

```dockerfile
FROM python:3.11-slim AS builder
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

FROM python:3.11-slim
WORKDIR /app
COPY --from=builder /usr/local/lib/python3.11/site-packages /usr/local/lib/python3.11/site-packages
COPY . .
EXPOSE 8000
CMD ["uvicorn", "nyra.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4"]
```

---

## Production Checklist

### Security

- [ ] Set strong `SECRET_KEY` (64+ hex chars)
- [ ] Configure `REDIS_URL` for persistent security state
- [ ] Set `ENVIRONMENT=production`
- [ ] Set `DEBUG=false`
- [ ] Configure `CORS_ORIGINS` for your domain
- [ ] Enable HTTPS (reverse proxy or load balancer)
- [ ] Review `TERMINAL_BLOCKED_PATTERNS`

### Database

- [ ] Use PostgreSQL in production (`postgresql+asyncpg://...`)
- [ ] Run `alembic upgrade head` for migrations
- [ ] Configure connection pool: `pool_size=20, max_overflow=10, pool_pre_ping=True`

### Infrastructure

- [ ] Set up Redis for security state persistence
- [ ] Configure reverse proxy (nginx/ALB) with TLS termination
- [ ] Set up monitoring (Prometheus/Grafana)
- [ ] Configure log aggregation
- [ ] Set up backup strategy for database

### Performance

- [ ] Enable response compression
- [ ] Configure CDN for static files
- [ ] Set `MAX_CONCURRENT_TASKS` based on available CPU
- [ ] Monitor connection pool usage

---

## Kubernetes Deployment

Helm charts and Kubernetes manifests are available in:
- `helm/` — Helm chart
- `k8s/` — Raw Kubernetes manifests
- `terraform/` — Infrastructure as Code

---

## Database Migrations

```bash
# Generate migration after model changes
alembic revision --autogenerate -m "description"

# Apply migrations
alembic upgrade head

# Rollback
alembic downgrade -1
```

---

## Monitoring

### Health Checks

- `GET /health` — Basic health check (public)
- `GET /health/ready` — Readiness probe (public)
- `GET /admin/health` — Detailed health with DB check (admin only)

### Metrics

- `GET /admin/metrics` — System counters (admin only)

### Observability Stack

Pre-configured in `observability/`:
- OpenTelemetry tracing
- Prometheus metrics
- Sentry error tracking
- Custom dashboards

---

## Architecture Diagram

```
                    ┌──────────────────┐
                    │   Load Balancer   │
                    │   (HTTPS term)    │
                    └────────┬─────────┘
                             │
              ┌──────────────┼──────────────┐
              │              │              │
     ┌────────▼──────┐ ┌────▼──────┐ ┌────▼──────┐
     │  Nyra Pod 1   │ │ Nyra Pod 2│ │ Nyra Pod 3│
     │  (Uvicorn)    │ │           │ │           │
     └────────┬──────┘ └────┬──────┘ └────┬──────┘
              │              │              │
              └──────────────┼──────────────┘
                             │
              ┌──────────────┼──────────────┐
              │              │              │
     ┌────────▼──────┐ ┌────▼──────┐ ┌────▼──────┐
     │  PostgreSQL   │ │   Redis   │ │  Storage  │
     │  (Primary)    │ │  (Cache)  │ │  (S3/NFS) │
     └───────────────┘ └───────────┘ └───────────┘
```
