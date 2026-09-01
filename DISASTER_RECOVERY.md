# DISASTER_RECOVERY.md — Nyra DR Procedures

## Recovery Time Objectives

| Metric | Target |
|--------|--------|
| RPO (Recovery Point Objective) | 6 hours |
| RTO (Recovery Time Objective) | 1 hour |
| Availability Target | 99.9% |

## Disaster Scenarios

### Complete Database Loss

1. **Assess damage**: Check PostgreSQL logs and status
2. **Restore from backup**:
   ```bash
   # Find latest backup
   ls -lt backups/postgres_*.sql.gz | head -1

   # Restore
   ./scripts/restore.sh postgres backups/postgres_YYYYMMDD_HHMMSS.sql.gz
   ```
3. **Run migrations**: `alembic upgrade head`
4. **Verify data**: Check critical tables
5. **Resume service**: Restart API pods

### Complete Service Loss

1. **Provision infrastructure**:
   ```bash
   # Docker Compose
   docker compose -f docker-compose.prod.yml up -d

   # Kubernetes
   kubectl apply -f k8s/
   ```
2. **Restore database**: Follow database recovery
3. **Verify deployment**: `./scripts/validate-deployment.sh`
4. **Update DNS**: Point to new infrastructure

### Redis Data Loss

1. Redis is cache-only; data will rebuild
2. Restart Redis: `docker compose restart redis`
3. Monitor cache hit rates

### Configuration Loss

1. Restore from git: `git checkout -- .env.production`
2. Or restore from backup:
   ```bash
   tar xzf backups/config_YYYYMMDD_HHMMSS.tar.gz
   ```

## Communication Plan

| Stakeholder | Method | Timing |
|-------------|--------|--------|
| Internal team | Slack/Email | Immediate |
| Users | Status page | Within 15 min |
| Partners | Email | Within 1 hour |

## Post-Incident

1. Document timeline
2. Identify root cause
3. Implement fixes
4. Update runbook
5. Schedule review meeting
