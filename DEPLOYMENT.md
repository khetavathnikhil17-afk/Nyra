# DEPLOYMENT.md — Nyra Deployment Guide

## Quick Start

### Local Development

```bash
# Clone and setup
git clone https://github.com/nyra/nyra.git
cd nyra

# Copy environment file
cp .env.development .env

# Install dependencies
pip install -e ".[dev,quality]"

# Run database migrations
alembic upgrade head

# Start the server
uvicorn nyra.main:app --reload
```

### Docker Development

```bash
# Build and run
docker compose up -d

# Access at http://localhost:8000
```

### Production Deployment

```bash
# Using Docker Compose
docker compose -f docker-compose.prod.yml up -d

# Using Kubernetes
kubectl apply -f k8s/

# Using Helm
helm install nyra helm/nyra/ --values helm/nyra/values.yaml
```

## Environment Profiles

| Profile | File | Purpose |
|---------|------|---------|
| Development | `.env.development` | Local development with SQLite |
| Testing | `.env.testing` | CI/CD test runs |
| Staging | `.env.staging` | Pre-production validation |
| Production | `.env.production` | Live deployment |

## Prerequisites

- Python 3.12+
- PostgreSQL 16+
- Redis 7+ (optional, for caching)
- Docker & Docker Compose
- Kubernetes 1.28+ (for K8s deployment)
- Helm 3.12+ (for Helm deployment)

## Deployment Strategies

### Blue-Green

Zero-downtime deployment with instant rollback:

```bash
./scripts/deploy.sh blue-green --image=ghcr.io/nyra/nyra:v1.0.0
```

### Canary

Gradual rollout with traffic shifting:

```bash
./scripts/deploy.sh canary --image=ghcr.io/nyra/nyra:v1.0.0 --canary-weight=10
```

### Rolling Update

Standard Kubernetes rolling update:

```bash
kubectl set image deployment/nyra nyra=ghcr.io/nyra/nyra:v1.0.0
```

## Health Checks

| Endpoint | Purpose | Expected |
|----------|---------|----------|
| `/health` | Basic health | 200 |
| `/health/live` | Liveness probe | 200 |
| `/health/ready` | Readiness probe | 200/503 |
| `/metrics` | Prometheus metrics | 200 |

## Validation

```bash
# Run full deployment validation
./scripts/validate-deployment.sh https://nyra.ai
```

## Rollback

```bash
# Kubernetes rollback
./scripts/rollback.sh

# Docker Compose rollback
docker compose -f docker-compose.prod.yml down
docker compose -f docker-compose.prod.yml up -d
```

## Monitoring

```bash
# Start monitoring stack
docker compose -f docker-compose.prod.yml --profile monitoring up -d

# Access Grafana at http://localhost:3001
# Access Prometheus at http://localhost:9090
```
