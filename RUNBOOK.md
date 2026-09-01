# RUNBOOK.md — Nyra Incident Response

## Severity Levels

| Level | Description | Response Time |
|-------|-------------|---------------|
| P1 | Complete service outage | 15 minutes |
| P2 | Major feature degraded | 1 hour |
| P3 | Minor issue | 4 hours |
| P4 | Cosmetic/low impact | 24 hours |

## Incident Response Steps

### 1. Detect & Assess

```bash
# Check service health
curl -f https://nyra.ai/health

# Check pod status
kubectl get pods -n nyra-production

# Check recent events
kubectl get events -n nyra-production --sort-by='.lastTimestamp' | tail -20
```

### 2. Mitigate

#### Service Down

```bash
# Check logs
kubectl logs -f deployment/nyra -n nyra-production --tail=100

# Restart service
kubectl rollout restart deployment/nyra -n nyra-production

# If needed, rollback
./scripts/rollback.sh
```

#### Database Issues

```bash
# Check PostgreSQL
kubectl exec -it postgres-0 -n nyra-production -- pg_isready

# Check connections
kubectl exec -it postgres-0 -n nyra-production -- psql -U nyra -c "SELECT count(*) FROM pg_stat_activity;"
```

#### High Memory/CPU

```bash
# Check resource usage
kubectl top pods -n nyra-production

# Scale up if needed
kubectl scale deployment/nyra --replicas=5 -n nyra-production
```

### 3. Communicate

- Update status page
- Notify stakeholders
- Document timeline

### 4. Resolve & Review

```bash
# Verify resolution
./scripts/validate-deployment.sh https://nyra.ai

# Run backup after resolution
./scripts/backup.sh full
```

## Common Issues

### 502 Bad Gateway

1. Check nginx is running: `docker compose ps nginx`
2. Check API is running: `curl localhost:8000/health`
3. Check nginx config: `nginx -t`

### Database Connection Pool Exhausted

1. Check active connections: `SELECT count(*) FROM pg_stat_activity;`
2. Restart API pods: `kubectl rollout restart deployment/nyra`
3. Consider increasing pool size in settings

### Redis Connection Refused

1. Check Redis is running: `redis-cli ping`
2. Check Redis memory: `redis-cli info memory`
3. Restart Redis if needed

### High LLM Costs

1. Check AI dashboard in Grafana
2. Review token usage patterns
3. Adjust rate limits if needed
4. Consider caching frequent requests
