# CAPACITY_PLANNING.md — Nyra Capacity Planning Guide

## Current Capacity

### Single Node (Default Configuration)

| Resource | Capacity | Utilization |
|----------|----------|-------------|
| CPU | 4 cores | 25% avg |
| Memory | 8GB | 40% avg |
| Database Connections | 20 | 30% avg |
| Cache Items | 50000 | 20% avg |
| Background Workers | 10 | 15% avg |

### Supported Load

| Metric | Maximum | Recommended |
|--------|---------|-------------|
| Concurrent Users | 500 | 300 |
| Requests/second | 1000 | 500 |
| WebSocket Connections | 200 | 100 |
| AI Conversations/minute | 50 | 30 |
| Active Conversations | 100 | 50 |

## Growth Projections

### 3-Month Projection

| Metric | Current | Projected | Growth |
|--------|---------|-----------|--------|
| Daily Active Users | 100 | 500 | 400% |
| API Requests/day | 100K | 500K | 400% |
| Storage | 10GB | 50GB | 400% |
| Database Size | 5GB | 25GB | 400% |

### 6-Month Projection

| Metric | Current | Projected | Growth |
|--------|---------|-----------|--------|
| Daily Active Users | 100 | 2000 | 1900% |
| API Requests/day | 100K | 2M | 1900% |
| Storage | 10GB | 200GB | 1900% |
| Database Size | 5GB | 100GB | 1900% |

## Scaling Thresholds

### Scale Up Triggers

| Metric | Threshold | Action |
|--------|-----------|--------|
| CPU > 70% | 5 minutes | Add 1 replica |
| Memory > 80% | 5 minutes | Add 1 replica |
| DB Connections > 80% | 5 minutes | Increase pool size |
| Cache Hit Ratio < 70% | 10 minutes | Increase cache size |
| Error Rate > 1% | 5 minutes | Add 2 replicas |
| Latency P95 > 500ms | 5 minutes | Add 1 replica |

### Scale Down Triggers

| Metric | Threshold | Action |
|--------|-----------|--------|
| CPU < 30% | 15 minutes | Remove 1 replica |
| Memory < 40% | 15 minutes | Remove 1 replica |
| DB Connections < 30% | 15 minutes | Decrease pool size |

## Resource Planning

### CPU Planning

| Users | CPU Cores | Calculation |
|-------|-----------|-------------|
| 100 | 2 | 100 * 20ms * 0.1 = 2 |
| 500 | 4 | 500 * 20ms * 0.04 = 4 |
| 1000 | 8 | 1000 * 20ms * 0.04 = 8 |
| 5000 | 16 | 5000 * 20ms * 0.016 = 16 |

### Memory Planning

| Users | Memory | Calculation |
|-------|--------|-------------|
| 100 | 2GB | 100 * 10MB + 1GB base |
| 500 | 4GB | 500 * 5MB + 1.5GB base |
| 1000 | 8GB | 1000 * 5MB + 3GB base |
| 5000 | 16GB | 5000 * 2MB + 6GB base |

### Database Planning

| Users | Connections | Storage/Month |
|-------|-------------|---------------|
| 100 | 10 | 5GB |
| 500 | 20 | 25GB |
| 1000 | 40 | 50GB |
| 5000 | 80 | 250GB |

## Cost Optimization

### Reserved Instances

| Instance | On-Demand | 1-Year Reserved | 3-Year Reserved |
|----------|-----------|------------------|-----------------|
| t3.medium | $30/mo | $19/mo | $12/mo |
| t3.large | $60/mo | $38/mo | $24/mo |
| t3.xlarge | $120/mo | $76/mo | $48/mo |
| m5.large | $70/mo | $44/mo | $28/mo |
| m5.xlarge | $140/mo | $88/mo | $56/mo |

### Storage Optimization

| Storage Type | Cost/GB/Month | Use Case |
|-------------|---------------|----------|
| gp3 | $0.08 | General purpose |
| io1 | $0.125 | High performance |
| s3-standard | $0.023 | Backups |
| s3-ia | $0.0125 | Archival |

### Cost Projections

| Scale | Monthly Cost | Cost/User |
|-------|-------------|-----------|
| 100 users | $358 | $3.58 |
| 500 users | $653 | $1.31 |
| 1000 users | $1293 | $1.29 |
| 5000 users | $3500 | $0.70 |

## Disaster Recovery Capacity

### Backup Strategy

| Backup Type | Frequency | Retention | Storage |
|------------|-----------|-----------|---------|
| Database | Every 6 hours | 30 days | S3 |
| Redis | Daily | 7 days | S3 |
| Configuration | On deploy | 90 days | Git |
| Full System | Weekly | 90 days | S3 |

### Recovery Objectives

| Metric | Target | Measurement |
|--------|--------|-------------|
| RPO | 6 hours | Max data loss |
| RTO | 1 hour | Max downtime |
| Availability | 99.9% | Uptime SLA |

## Monitoring and Alerting

### Key Metrics to Track

1. **Performance**: Latency, throughput, error rate
2. **Resources**: CPU, memory, disk, network
3. **Business**: Active users, conversations, API calls
4. **Cost**: Infrastructure spend, cost per user

### Dashboards

- API Performance Dashboard
- Infrastructure Dashboard
- Business Metrics Dashboard
- Cost Dashboard

### Alert Escalation

| Severity | Response Time | Escalation |
|----------|---------------|------------|
| P1 (Critical) | 15 minutes | Immediate |
| P2 (High) | 1 hour | 30 minutes |
| P3 (Medium) | 4 hours | 2 hours |
| P4 (Low) | 24 hours | 8 hours |
