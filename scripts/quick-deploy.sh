#!/usr/bin/env bash
# =============================================================================
# Nyra — Quick Deploy Script
# =============================================================================
# Usage: ./scripts/quick-deploy.sh <environment>
# Environments: dev, staging, production
# =============================================================================

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

RED='\033[0;31m'
GREEN='\033[0;32m'
BLUE='\033[0;34m'
NC='\033[0m'

log() { echo -e "${BLUE}[quick-deploy]${NC} $*"; }
ok()  { echo -e "${GREEN}[  ok ]${NC} $*"; }
fail(){ echo -e "${RED}[FAIL]${NC} $*"; exit 1; }

ENV="${1:-dev}"

case $ENV in
  dev)
    log "Deploying to local development..."
    cd "$PROJECT_DIR"
    docker compose up -d
    ok "Dev environment running at http://localhost:8000"
    ;;
  staging)
    log "Deploying to staging..."
    cd "$PROJECT_DIR"
    docker compose -f docker-compose.prod.yml --env-file env/staging.env up -d --build
    ok "Staging deployed"
    ;;
  production)
    log "Deploying to production (blue-green)..."
    bash "$SCRIPT_DIR/deploy.sh" blue-green --namespace=nyra-production
    ok "Production deployed"
    ;;
  *)
    fail "Unknown environment: $ENV (use: dev, staging, production)"
    ;;
esac
