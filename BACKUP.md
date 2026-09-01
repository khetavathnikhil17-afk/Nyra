# BACKUP.md — Nyra Backup Strategy

## Backup Types

| Type | Content | Frequency | Retention |
|------|---------|-----------|-----------|
| Full | DB + Redis + Config | Daily | 30 days |
| Database | PostgreSQL dump | Every 6 hours | 14 days |
| Config | Configuration files | On deploy | 90 days |
| Redis | RDB snapshot | Daily | 7 days |

## Automated Backups

### Database

```bash
# Manual backup
./scripts/backup.sh db

# Automated via cron (add to crontab)
0 */6 * * * /path/to/scripts/backup.sh db
0 2 * * * /path/to/scripts/backup.sh full
```

### Configuration

```bash
# Backup config on deploy
./scripts/backup.sh config
```

## Restore Procedures

### PostgreSQL Restore

```bash
# List available backups
./scripts/restore.sh list

# Restore specific backup
./scripts/restore.sh postgres backups/postgres_20240101_120000.sql.gz
```

### Redis Restore

```bash
./scripts/restore.sh redis backups/redis_20240101_120000.rdb
```

## Backup Verification

Backups are automatically verified:
1. File size > 0
2. Gzip integrity (for .gz files)
3. SQL header check (for .sql files)

## Storage Locations

| Location | Purpose |
|----------|---------|
| `./backups/` | Local backups |
| S3 Bucket | Remote backups (configure `BACKUP_S3_BUCKET`) |
| Kubernetes PVC | Persistent volume backups |

## S3 Upload (Optional)

```bash
# Set environment variables
export BACKUP_S3_BUCKET=nyra-backups
export AWS_REGION=us-east-1

# Upload to S3
aws s3 cp backups/postgres_latest.sql.gz s3://$BACKUP_S3_BUCKET/postgres/
```

## Disaster Recovery

1. Restore database from latest backup
2. Restore Redis if needed
3. Deploy latest stable version
4. Run validation script
5. Monitor for issues

See DISASTER_RECOVERY.md for full procedures.
