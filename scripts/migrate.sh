#!/usr/bin/env bash
# =============================================================================
# Nyra — Database Migration Script
# =============================================================================
# Usage: ./scripts/migrate.sh <action> [--revision=REV] [--namespace=NS]
# Actions: upgrade, downgrade, history, current
# =============================================================================

set -euo pipefail

# ─── Configuration ────────────────────────────────────────────────────────────
DEFAULT_NAMESPACE="nyra-production"
DEPLOYMENT_NAME="nyra"

# ─── Colors ───────────────────────────────────────────────────────────────────
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

log()   { echo -e "${BLUE}[migrate]${NC} $*"; }
ok()    { echo -e "${GREEN}[  ok ]${NC} $*"; }
warn()  { echo -e "${YELLOW}[warn]${NC} $*"; }
fail()  { echo -e "${RED}[FAIL]${NC} $*"; exit 1; }

# ─── Parse Arguments ──────────────────────────────────────────────────────────
ACTION="${1:-}"
shift || true

NAMESPACE="$DEFAULT_NAMESPACE"
REVISION="head"

for arg in "$@"; do
  case $arg in
    --revision=*) REVISION="${arg#*=}" ;;
    --namespace=*) NAMESPACE="${arg#*=}" ;;
    *) fail "Unknown argument: $arg" ;;
  esac
done

[ -z "$ACTION" ] && fail "Usage: $0 <upgrade|downgrade|history|current> [--revision=REV] [--namespace=NS]"

# ─── Run Migration ───────────────────────────────────────────────────────────
run_migration() {
  local cmd="$1"
  log "Running: $cmd"

  # Get the nyra pod name
  local pod
  pod=$(kubectl get pod -n "$NAMESPACE" -l app="$DEPLOYMENT_NAME" -o jsonpath='{.items[0].metadata.name}' 2>/dev/null)
  [ -z "$pod" ] && fail "No nyra pod found in $NAMESPACE"

  kubectl exec -n "$NAMESPACE" "$pod" -- python -m alembic "$cmd"
}

# ─── Main ─────────────────────────────────────────────────────────────────────
main() {
  command -v kubectl >/dev/null 2>&1 || fail "kubectl not found"

  case $ACTION in
    upgrade)
      log "Upgrading database to $REVISION..."
      run_migration "upgrade $REVISION"
      ok "Migration upgrade complete"
      ;;
    downgrade)
      log "Downgrading database to $REVISION..."
      run_migration "downgrade $REVISION"
      ok "Migration downgrade complete"
      ;;
    history)
      log "Migration history:"
      run_migration "history"
      ;;
    current)
      log "Current migration head:"
      run_migration "heads"
      ;;
    *)
      fail "Unknown action: $ACTION (use: upgrade, downgrade, history, current)"
      ;;
  esac
}

main
