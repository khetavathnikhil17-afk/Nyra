#!/usr/bin/env bash
# =============================================================================
# Nyra — Backup Script
# =============================================================================
# Backs up PostgreSQL, Redis, and configuration files.
# Usage: ./scripts/backup.sh [full|db|redis|config]
# =============================================================================

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(dirname "$SCRIPT_DIR")"
BACKUP_DIR="${BACKUP_DIR:-$ROOT_DIR/backups}"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
RETENTION_DAYS="${RETENTION_DAYS:-30}"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

log() { echo -e "${GREEN}[backup]${NC} $*"; }
warn() { echo -e "${YELLOW}[warn]${NC} $*"; }
err() { echo -e "${RED}[error]${NC} $*" >&2; exit 1; }

# Create backup directory
mkdir -p "$BACKUP_DIR"

# PostgreSQL backup
backup_postgres() {
    local backup_file="$BACKUP_DIR/postgres_${TIMESTAMP}.sql.gz"

    if [ -n "${DATABASE_URL:-}" ]; then
        log "Backing up PostgreSQL..."
        # Extract connection details from DATABASE_URL
        local db_host="${DB_HOST:-localhost}"
        local db_port="${DB_PORT:-5432}"
        local db_name="${DB_NAME:-nyra}"
        local db_user="${DB_USER:-nyra}"

        if command -v pg_dump &> /dev/null; then
            PGPASSWORD="${DB_PASSWORD:-}" pg_dump \
                -h "$db_host" \
                -p "$db_port" \
                -U "$db_user" \
                -d "$db_name" \
                --no-owner \
                --no-acl \
                | gzip > "$backup_file"
            log "PostgreSQL backup: $backup_file"
        else
            warn "pg_dump not found, skipping PostgreSQL backup"
        fi
    else
        warn "DATABASE_URL not set, skipping PostgreSQL backup"
    fi
}

# Redis backup
backup_redis() {
    local backup_file="$BACKUP_DIR/redis_${TIMESTAMP}.rdb"

    if command -v redis-cli &> /dev/null; then
        log "Backing up Redis..."
        local redis_host="${REDIS_HOST:-localhost}"
        local redis_port="${REDIS_PORT:-6379}"

        redis-cli -h "$redis_host" -p "$redis_port" BGSAVE
        sleep 2

        local redis_data_dir
        redis_data_dir=$(redis-cli -h "$redis_host" -p "$redis_port" CONFIG GET dir | tail -1)

        if [ -f "$redis_data_dir/dump.rdb" ]; then
            cp "$redis_data_dir/dump.rdb" "$backup_file"
            log "Redis backup: $backup_file"
        else
            warn "Redis dump.rdb not found"
        fi
    else
        warn "redis-cli not found, skipping Redis backup"
    fi
}

# Configuration backup
backup_config() {
    local backup_file="$BACKUP_DIR/config_${TIMESTAMP}.tar.gz"

    log "Backing up configuration..."
    tar czf "$backup_file" \
        -C "$ROOT_DIR" \
        --exclude='.git' \
        --exclude='__pycache__' \
        --exclude='.venv' \
        --exclude='node_modules' \
        --exclude='.next' \
        --exclude='nyra.db' \
        --exclude='backups' \
        .env.production \
        .env.staging \
        docker-compose.prod.yml \
        nginx/nginx.conf \
        prometheus/prometheus.yml \
        prometheus/alert_rules.yml \
        grafana/ \
        k8s/ \
        helm/ \
        scripts/init-db.sql \
        2>/dev/null || true

    log "Config backup: $backup_file"
}

# Cleanup old backups
cleanup_old_backups() {
    log "Cleaning up backups older than $RETENTION_DAYS days..."
    find "$BACKUP_DIR" -name "*.sql.gz" -mtime +"$RETENTION_DAYS" -delete 2>/dev/null || true
    find "$BACKUP_DIR" -name "*.rdb" -mtime +"$RETENTION_DAYS" -delete 2>/dev/null || true
    find "$BACKUP_DIR" -name "*.tar.gz" -mtime +"$RETENTION_DAYS" -delete 2>/dev/null || true
    log "Cleanup complete"
}

# Verify backup integrity
verify_backup() {
    local backup_file="$1"
    if [ -f "$backup_file" ]; then
        local size
        size=$(stat -f%z "$backup_file" 2>/dev/null || stat -c%s "$backup_file" 2>/dev/null || echo "0")
        if [ "$size" -gt 0 ]; then
            log "Verified: $backup_file ($size bytes)"
            return 0
        fi
    fi
    warn "Backup verification failed: $backup_file"
    return 1
}

# Main
main() {
    local backup_type="${1:-full}"

    log "Starting $backup_type backup (timestamp: $TIMESTAMP)"

    case "$backup_type" in
        full)
            backup_postgres
            backup_redis
            backup_config
            upload_to_s3
            ;;
        db|postgres)
            backup_postgres
            ;;
        redis)
            backup_redis
            ;;
        config)
            backup_config
            ;;
        --help|-h)
            echo "Usage: $0 [full|db|redis|config]"
            exit 0
            ;;
        *)
            err "Unknown backup type: $backup_type"
            ;;
    esac

    cleanup_old_backups

    log ""
    log "Backup complete! Files in: $BACKUP_DIR"
    ls -lh "$BACKUP_DIR"/*_"$TIMESTAMP"* 2>/dev/null || true
}

# Upload backups to S3
upload_to_s3() {
    if [ -n "${S3_BUCKET:-}" ] && command -v aws &> /dev/null; then
        log "Uploading backups to S3 bucket: $S3_BUCKET..."
        aws s3 cp "$BACKUP_DIR" "s3://$S3_BUCKET/" --recursive --exclude "*" \
          --include "*_${TIMESTAMP}*" || warn "S3 upload failed"
        log "S3 upload complete"
    else
        warn "S3_BUCKET not set or aws-cli not found, skipping S3 upload"
    fi
}

main "$@"
