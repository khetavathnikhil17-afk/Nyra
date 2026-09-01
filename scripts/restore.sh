#!/usr/bin/env bash
# =============================================================================
# Nyra — Backup Restore Script
# =============================================================================
# Restores PostgreSQL and Redis from backup files.
# Usage: ./scripts/restore.sh [postgres|redis] <backup_file>
# =============================================================================

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(dirname "$SCRIPT_DIR")"
BACKUP_DIR="${BACKUP_DIR:-$ROOT_DIR/backups}"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

log() { echo -e "${GREEN}[restore]${NC} $*"; }
warn() { echo -e "${YELLOW}[warn]${NC} $*"; }
err() { echo -e "${RED}[error]${NC} $*" >&2; exit 1; }

# Restore PostgreSQL
restore_postgres() {
    local backup_file="$1"

    if [ ! -f "$backup_file" ]; then
        err "Backup file not found: $backup_file"
    fi

    log "Restoring PostgreSQL from: $backup_file"

    local db_host="${DB_HOST:-localhost}"
    local db_port="${DB_PORT:-5432}"
    local db_name="${DB_NAME:-nyra}"
    local db_user="${DB_USER:-nyra}"

    if command -v psql &> /dev/null; then
        # Decompress and restore
        if [[ "$backup_file" == *.gz ]]; then
            gunzip -c "$backup_file" | PGPASSWORD="${DB_PASSWORD:-}" psql \
                -h "$db_host" \
                -p "$db_port" \
                -U "$db_user" \
                -d "$db_name" \
                --quiet
        else
            PGPASSWORD="${DB_PASSWORD:-}" psql \
                -h "$db_host" \
                -p "$db_port" \
                -U "$db_user" \
                -d "$db_name" \
                --quiet \
                -f "$backup_file"
        fi

        log "PostgreSQL restore complete"
    else
        err "psql not found"
    fi
}

# Restore Redis
restore_redis() {
    local backup_file="$1"

    if [ ! -f "$backup_file" ]; then
        err "Backup file not found: $backup_file"
    fi

    log "Restoring Redis from: $backup_file"

    local redis_host="${REDIS_HOST:-localhost}"
    local redis_port="${REDIS_PORT:-6379}"

    if command -v redis-cli &> /dev/null; then
        # Stop Redis, replace dump, restart
        redis-cli -h "$redis_host" -p "$redis_port" SHUTDOWN NOSAVE 2>/dev/null || true
        sleep 2

        local redis_data_dir
        redis_data_dir=$(redis-cli -h "$redis_host" -p "$redis_port" CONFIG GET dir 2>/dev/null | tail -1 || echo "/data")

        cp "$backup_file" "$redis_data_dir/dump.rdb"
        redis-server --daemonize yes

        log "Redis restore complete"
    else
        err "redis-cli not found"
    fi
}

# Verify backup integrity
verify_backup() {
    local backup_file="$1"

    if [[ "$backup_file" == *.gz ]]; then
        gzip -t "$backup_file" 2>/dev/null
    elif [[ "$backup_file" == *.sql ]]; then
        head -5 "$backup_file" | grep -q "PostgreSQL" 2>/dev/null
    fi
}

# List available backups
list_backups() {
    log "Available backups in $BACKUP_DIR:"
    echo ""
    ls -lht "$BACKUP_DIR"/ 2>/dev/null | head -20
}

# Main
main() {
    local restore_type="${1:-}"
    local backup_file="${2:-}"

    if [ "$restore_type" = "--help" ] || [ "$restore_type" = "-h" ] || [ -z "$restore_type" ]; then
        echo "Usage: $0 [postgres|redis|list] [backup_file]"
        echo ""
        echo "Commands:"
        echo "  postgres <file>  Restore PostgreSQL from backup"
        echo "  redis <file>     Restore Redis from backup"
        echo "  list             List available backups"
        exit 0
    fi

    case "$restore_type" in
        postgres|db)
            [ -z "$backup_file" ] && err "Backup file required"
            verify_backup "$backup_file" || err "Backup file verification failed"
            restore_postgres "$backup_file"
            ;;
        redis)
            [ -z "$backup_file" ] && err "Backup file required"
            restore_redis "$backup_file"
            ;;
        list)
            list_backups
            ;;
        *)
            err "Unknown restore type: $restore_type"
            ;;
    esac
}

main "$@"
