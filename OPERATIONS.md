# OPERATIONS.md — Nyra Operations Guide

## Service Architecture

```
                    ┌─────────────┐
                    │   Nginx     │
                    │  (80/443)   │
                    └──────┬──────┘
                           │
              ┌────────────┼────────────┐
              │            │            │
         ┌────▼────┐ ┌────▼────┐ ┌────▼────┐
         │  Nyra   │ │ Frontend│ │Prometheus│
         │  API    │ │  (3000) │ │ (9090)  │
         │ (8000)  │ └─────────┘ └─────────┘
         └────┬────┘
              │
    ┌─────────┼─────────┐
    │                   │
┌───▼───┐          ┌───▼───┐
│Postgres│          │ Redis │
│ (5432) │          │ (6379)│
└────────┘          └───────┘
```

## Common Operations

### Check Service Status

```bash
# Docker Compose
docker compose -f docker-compose.prod.yml ps

# Kubernetes
kubectl get pods -n nyra-production
kubectl get svc -n nyra-production
```

### View Logs

```bash
# Docker Compose
docker compose -f docker-compose.prod.yml logs -f nyra

# Kubernetes
kubectl logs -f deployment/nyra -n nyra-production
```

### Scale Services

```bash
# Docker Compose
docker compose -f docker-compose.prod.yml up -d --scale nyra=3

# Kubernetes
kubectl scale deployment/nyra --replicas=5 -n nyra-production
```

### Database Operations

```bash
# Run migrations
alembic upgrade head

# Create backup
./scripts/backup.sh db

# Restore from backup
./scripts/restore.sh postgres backups/postgres_20240101_120000.sql.gz
```

### Redis Operations

```bash
# Check Redis status
redis-cli ping

# Flush cache
redis-cli FLUSHDB

# Create backup
./scripts/backup.sh redis
```

## Monitoring

### Grafana Dashboards

- API Dashboard: Request rates, latency, errors
- AI Dashboard: LLM usage, costs, latency
- Error Dashboard: Error rates, stack traces

### Alert Rules

| Alert | Condition | Severity |
|-------|-----------|----------|
| HighErrorRate | 5xx > 5% for 5min | Critical |
| HighLatency | p99 > 2s for 5min | Warning |
| PodCrashLooping | Restart > 3 in 1h | Critical |
| HighMemory | Usage > 85% for 10min | Warning |

## Security

### Secret Management

Production secrets should be stored in:
- Kubernetes Secrets
- HashiCorp Vault
- AWS Secrets Manager

Never commit secrets to version control.

### Network Policies

Kubernetes NetworkPolicy restricts:
- Ingress: Only from nginx ingress controller
- Egress: DNS, PostgreSQL, Redis, HTTPS

## Troubleshooting

### Pod Not Starting

```bash
kubectl describe pod <pod-name> -n nyra-production
kubectl logs <pod-name> -n nyra-production --previous
```

### Database Connection Issues

```bash
# Check PostgreSQL is running
kubectl exec -it postgres-0 -n nyra-production -- pg_isready

# Check connection from API pod
kubectl exec -it <api-pod> -n nyra-production -- curl localhost:8000/health/ready
```

### High Memory Usage

```bash
# Check current usage
kubectl top pods -n nyra-production

# Restart if needed
kubectl rollout restart deployment/nyra -n nyra-production
```
