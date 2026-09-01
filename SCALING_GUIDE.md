# SCALING_GUIDE.md — Nyra Scaling Guide

## Horizontal Scaling

### Architecture

```
                    ┌─────────────┐
                    │ Load Balancer│
                    │  (nginx)    │
                    └──────┬──────┘
                           │
              ┌────────────┼────────────┐
              │            │            │
         ┌────▼────┐ ┌────▼────┐ ┌────▼────┐
         │  API-1  │ │  API-2  │ │  API-N  │
         └────┬────┘ └────┬────┘ └────┬────┘
              │            │            │
    ┌─────────┼────────────┼────────────┘
    │         │            │
┌───▼───┐ ┌──▼──┐   ┌────▼────┐
│Postgres│ │Redis│   │Shared FS│
│Primary │ │     │   │(uploads)│
└───┬───┘ └─────┘   └─────────┘
    │
┌───▼───┐
│Postgres│
│Replica │
└────────┘
```

### Kubernetes Scaling

**Horizontal Pod Autoscaler:**
```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: nyra-hpa
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: nyra
  minReplicas: 3
  maxReplicas: 20
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 70
    - type: Resource
      resource:
        name: memory
        target:
          type: Utilization
          averageUtilization: 80
```

**Scaling Triggers:**
- CPU > 70% for 2 minutes → Scale up
- Memory > 80% for 2 minutes → Scale up
- CPU < 30% for 10 minutes → Scale down
- Requests per second > 1000 → Scale up

### Database Scaling

**Read Replicas:**
```python
# Configure read replicas in settings
DATABASE_URL=postgresql+asyncpg://nyra:pass@primary:5432/nyra
DATABASE_READ_URL=postgresql+asyncpg://nyra:pass@replica:5432/nyra
```

**Connection Pool Sizing:**
```
Pool Size = (2 * CPU cores) + effective_spindle_count
For SSD: Pool Size = 2 * CPU cores + 1
```

### Redis Scaling

**Redis Cluster:**
```bash
# Create cluster
redis-cli --cluster create \
  node1:6379 node2:6379 node3:6379 \
  node4:6379 node5:6379 node6:6379 \
  --cluster-replicas 1
```

## Vertical Scaling

### Resource Recommendations

| Users | CPU | Memory | Connections | Workers |
|-------|-----|--------|-------------|---------|
| < 100 | 1 | 2GB | 10 | 2 |
| 100-500 | 2 | 4GB | 20 | 4 |
| 500-1000 | 4 | 8GB | 40 | 8 |
| 1000+ | 8 | 16GB | 80 | 16 |

### Database Tuning

```sql
-- PostgreSQL performance tuning
ALTER SYSTEM SET shared_buffers = '2GB';
ALTER SYSTEM SET effective_cache_size = '6GB';
ALTER SYSTEM SET work_mem = '16MB';
ALTER SYSTEM SET maintenance_work_mem = '512MB';
ALTER SYSTEM SET max_connections = 200;
ALTER SYSTEM SET random_page_cost = 1.1;
ALTER SYSTEM SET effective_io_concurrency = 200;
SELECT pg_reload_conf();
```

## Capacity Planning

### Request Capacity

| Metric | Single Node | 3 Nodes | 10 Nodes |
|--------|-------------|---------|----------|
| Requests/sec | 100 | 300 | 1000 |
| Concurrent users | 500 | 1500 | 5000 |
| WebSocket connections | 200 | 600 | 2000 |
| AI conversations/min | 50 | 150 | 500 |

### Storage Capacity

| Data Type | Per User/Month | 1000 Users | 10000 Users |
|-----------|---------------|------------|-------------|
| Messages | 50MB | 50GB | 500GB |
| Embeddings | 10MB | 10GB | 100GB |
| Uploads | 100MB | 100GB | 1TB |
| Backups | 20MB | 20GB | 200GB |

### Cost Estimation (AWS)

| Component | Small | Medium | Large |
|-----------|-------|--------|-------|
| EKS | $73/mo | $73/mo | $73/mo |
| EC2 (3 nodes) | $150/mo | $300/mo | $600/mo |
| RDS | $100/mo | $200/mo | $400/mo |
| ElastiCache | $30/mo | $60/mo | $120/mo |
| S3 | $5/mo | $20/mo | $100/mo |
| **Total** | **$358/mo** | **$653/mo** | **$1293/mo** |

## Performance Monitoring

### Key Metrics

1. **Latency**
   - API response time (p50, p95, p99)
   - Database query time
   - Cache hit time
   - AI pipeline time

2. **Throughput**
   - Requests per second
   - Concurrent connections
   - Active conversations

3. **Resources**
   - CPU utilization
   - Memory usage
   - Disk I/O
   - Network I/O

4. **Errors**
   - Error rate
   - Timeout rate
   - 5xx responses
   - Connection failures

### Alerting Rules

```yaml
groups:
  - name: nyra-alerts
    rules:
      - alert: HighLatency
        expr: histogram_quantile(0.95, rate(http_request_duration_seconds_bucket[5m])) > 2
        for: 5m
        labels:
          severity: warning
      - alert: HighErrorRate
        expr: rate(http_requests_total{status=~"5.."}[5m]) / rate(http_requests_total[5m]) > 0.05
        for: 5m
        labels:
          severity: critical
      - alert: HighMemory
        expr: process_resident_memory_bytes / 1024 / 1024 > 2048
        for: 10m
        labels:
          severity: warning
```
