#!/usr/bin/env bash
# =============================================================================
# Nyra — Production Deployment Script
# =============================================================================
# Usage: ./scripts/deploy.sh <strategy> [--image=IMAGE] [--namespace=NS]
# Strategies: blue-green, canary, rolling
# =============================================================================

set -euo pipefail

# ─── Configuration ────────────────────────────────────────────────────────────
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
DEFAULT_NAMESPACE="nyra-production"
DEFAULT_IMAGE="ghcr.io/nyra/nyra:latest"
DEPLOYMENT_NAME="nyra"

# ─── Colors ───────────────────────────────────────────────────────────────────
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

log()   { echo -e "${BLUE}[deploy]${NC} $*"; }
ok()    { echo -e "${GREEN}[  ok ]${NC} $*"; }
warn()  { echo -e "${YELLOW}[warn]${NC} $*"; }
fail()  { echo -e "${RED}[FAIL]${NC} $*"; exit 1; }

# ─── Parse Arguments ──────────────────────────────────────────────────────────
STRATEGY="${1:-rolling}"
shift || true

IMAGE="$DEFAULT_IMAGE"
NAMESPACE="$DEFAULT_NAMESPACE"
CANARY_WEIGHT=10

for arg in "$@"; do
  case $arg in
    --image=*)      IMAGE="${arg#*=}" ;;
    --namespace=*)  NAMESPACE="${arg#*=}" ;;
    --canary-weight=*) CANARY_WEIGHT="${arg#*=}" ;;
    *)              fail "Unknown argument: $arg" ;;
  esac
done

# ─── Pre-flight Checks ───────────────────────────────────────────────────────
preflight() {
  log "Running pre-flight checks..."
  command -v kubectl >/dev/null 2>&1 || fail "kubectl not found"
  command -v curl >/dev/null 2>&1 || fail "curl not found"

  kubectl get namespace "$NAMESPACE" >/dev/null 2>&1 || fail "Namespace $NAMESPACE not found"
  kubectl get deployment "$DEPLOYMENT_NAME" -n "$NAMESPACE" >/dev/null 2>&1 || fail "Deployment $DEPLOYMENT_NAME not found in $NAMESPACE"

  ok "Pre-flight checks passed"
}

# ─── Health Check ─────────────────────────────────────────────────────────────
health_check() {
  local url="http://$(kubectl get svc "$DEPLOYMENT_NAME" -n "$NAMESPACE" -o jsonpath='{.status.loadBalancer.ingress[0].hostname}' 2>/dev/null || echo 'localhost')/health"
  local retries=30
  local wait=10

  log "Running health check against $url..."

  for i in $(seq 1 $retries); do
    if curl -sf "$url" > /dev/null 2>&1; then
      ok "Health check passed (attempt $i/$retries)"
      return 0
    fi
    warn "Health check attempt $i/$retries failed, waiting ${wait}s..."
    sleep "$wait"
  done

  fail "Health check failed after $retries attempts"
}

# ─── Blue/Green Deployment ───────────────────────────────────────────────────
deploy_blue_green() {
  log "Starting Blue/Green deployment..."

  # Get current color
  local current_color
  current_color=$(kubectl get deployment "$DEPLOYMENT_NAME-blue" -n "$NAMESPACE" -o jsonpath='{.metadata.labels.color}' 2>/dev/null || echo "")

  if [ "$current_color" = "blue" ]; then
    NEW_COLOR="green"
    OLD_COLOR="blue"
  else
    NEW_COLOR="blue"
    OLD_COLOR="green"
  fi

  log "Current: $OLD_COLOR → Deploying: $NEW_COLOR"

  # Deploy new color
  cat <<EOF | kubectl apply -n "$NAMESPACE" -f -
apiVersion: apps/v1
kind: Deployment
metadata:
  name: ${DEPLOYMENT_NAME}-${NEW_COLOR}
  labels:
    app: $DEPLOYMENT_NAME
    color: $NEW_COLOR
spec:
  replicas: 3
  selector:
    matchLabels:
      app: $DEPLOYMENT_NAME
      color: $NEW_COLOR
  template:
    metadata:
      labels:
        app: $DEPLOYMENT_NAME
        color: $NEW_COLOR
    spec:
      containers:
        - name: nyra
          image: $IMAGE
          ports:
            - containerPort: 8000
          envFrom:
            - configMapRef:
                name: nyra-config
            - secretRef:
                name: nyra-secrets
          livenessProbe:
            httpGet:
              path: /health
              port: 8000
            initialDelaySeconds: 15
            periodSeconds: 30
          readinessProbe:
            httpGet:
              path: /health
              port: 8000
            initialDelaySeconds: 5
            periodSeconds: 10
EOF

  # Wait for rollout
  kubectl rollout status deployment/"$DEPLOYMENT_NAME-$NEW_COLOR" -n "$NAMESPACE" --timeout=300s

  # Switch traffic
  log "Switching traffic to $NEW_COLOR..."
  kubectl patch service "$DEPLOYMENT_NAME" -n "$NAMESPACE" -p "{\"spec\":{\"selector\":{\"color\":\"$NEW_COLOR\"}}}"

  # Verify
  health_check

  # Scale down old
  if kubectl get deployment "$DEPLOYMENT_NAME-$OLD_COLOR" -n "$NAMESPACE" > /dev/null 2>&1; then
    log "Scaling down $OLD_COLOR..."
    kubectl scale deployment "$DEPLOYMENT_NAME-$OLD_COLOR" -n "$NAMESPACE" --replicas=0
  fi

  ok "Blue/Green deployment complete — traffic on $NEW_COLOR"
}

# ─── Canary Deployment ───────────────────────────────────────────────────────
deploy_canary() {
  log "Starting Canary deployment (${CANARY_WEIGHT}% traffic)..."

  # Create canary deployment
  cat <<EOF | kubectl apply -n "$NAMESPACE" -f -
apiVersion: apps/v1
kind: Deployment
metadata:
  name: ${DEPLOYMENT_NAME}-canary
  labels:
    app: $DEPLOYMENT_NAME
    track: canary
spec:
  replicas: 1
  selector:
    matchLabels:
      app: $DEPLOYMENT_NAME
      track: canary
  template:
    metadata:
      labels:
        app: $DEPLOYMENT_NAME
        track: canary
    spec:
      containers:
        - name: nyra
          image: $IMAGE
          ports:
            - containerPort: 8000
          envFrom:
            - configMapRef:
                name: nyra-config
            - secretRef:
                name: nyra-secrets
EOF

  kubectl rollout status deployment/"$DEPLOYMENT_NAME-canary" -n "$NAMESPACE" --timeout=120s

  # Gradually increase traffic
  for weight in 10 25 50 75 100; do
    log "Canary weight: ${weight}%"
    # In production, this would configure Istio/NGINX traffic splitting
    # For now, we just wait and verify
    sleep 30
    health_check
  done

  # Promote canary to stable
  log "Promoting canary to stable..."
  kubectl set image deployment/"$DEPLOYMENT_NAME" nyra="$IMAGE" -n "$NAMESPACE"
  kubectl rollout status deployment/"$DEPLOYMENT_NAME" -n "$NAMESPACE" --timeout=300s

  # Remove canary
  kubectl delete deployment "$DEPLOYMENT_NAME-canary" -n "$NAMESPACE" --ignore-not-found

  ok "Canary deployment complete"
}

# ─── Rolling Update ──────────────────────────────────────────────────────────
deploy_rolling() {
  log "Starting Rolling update..."

  kubectl set image deployment/"$DEPLOYMENT_NAME" nyra="$IMAGE" -n "$NAMESPACE"
  kubectl rollout status deployment/"$DEPLOYMENT_NAME" -n "$NAMESPACE" --timeout=600s

  health_check

  ok "Rolling update complete"
}

# ─── Main ─────────────────────────────────────────────────────────────────────
main() {
  log "Deploying Nyra ($STRATEGY)..."
  log "Image: $IMAGE"
  log "Namespace: $NAMESPACE"

  preflight

  case $STRATEGY in
    blue-green) deploy_blue_green ;;
    canary)     deploy_canary ;;
    rolling)    deploy_rolling ;;
    *)          fail "Unknown strategy: $STRATEGY (use: blue-green, canary, rolling)" ;;
  esac

  ok "Deployment complete!"
}

main
