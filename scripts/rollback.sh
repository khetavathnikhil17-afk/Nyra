#!/usr/bin/env bash
# =============================================================================
# Nyra — Rollback Script
# =============================================================================
# Usage: ./scripts/rollback.sh [--revision=N] [--namespace=NS]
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

log()   { echo -e "${BLUE}[rollback]${NC} $*"; }
ok()    { echo -e "${GREEN}[  ok ]${NC} $*"; }
warn()  { echo -e "${YELLOW}[warn]${NC} $*"; }
fail()  { echo -e "${RED}[FAIL]${NC} $*"; exit 1; }

# ─── Parse Arguments ──────────────────────────────────────────────────────────
NAMESPACE="$DEFAULT_NAMESPACE"
REVISION=""

for arg in "$@"; do
  case $arg in
    --revision=*) REVISION="${arg#*=}" ;;
    --namespace=*) NAMESPACE="${arg#*=}" ;;
    *) fail "Unknown argument: $arg" ;;
  esac
done

# ─── Main ─────────────────────────────────────────────────────────────────────
main() {
  command -v kubectl >/dev/null 2>&1 || fail "kubectl not found"

  log "Rolling back $DEPLOYMENT_NAME in $NAMESPACE..."

  # Show current revision history
  log "Current revision history:"
  kubectl rollout history deployment/"$DEPLOYMENT_NAME" -n "$NAMESPACE"

  # Perform rollback
  if [ -n "$REVISION" ]; then
    log "Rolling back to revision $REVISION..."
    kubectl rollout undo deployment/"$DEPLOYMENT_NAME" -n "$NAMESPACE" --to-revision="$REVISION"
  else
    log "Rolling back to previous revision..."
    kubectl rollout undo deployment/"$DEPLOYMENT_NAME" -n "$NAMESPACE"
  fi

  # Wait for rollback to complete
  kubectl rollout status deployment/"$DEPLOYMENT_NAME" -n "$NAMESPACE" --timeout=300s

  # Verify health
   log "Verifying health after rollback..."
   local retries=15
   local wait=10

   local svc_host
   svc_host=$(kubectl get svc "$DEPLOYMENT_NAME" -n "$NAMESPACE" -o jsonpath='{.status.loadBalancer.ingress[0].hostname}' 2>/dev/null || echo 'localhost')

   for i in $(seq 1 $retries); do
     if curl -sf "https://$svc_host/health" > /dev/null 2>&1; then
       ok "Rollback complete — application healthy"
       return 0
     fi
     sleep "$wait"
   done

  warn "Health check inconclusive — please verify manually"
  kubectl get pods -n "$NAMESPACE" -l app="$DEPLOYMENT_NAME"
}

main
