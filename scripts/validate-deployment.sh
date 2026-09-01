#!/usr/bin/env bash
# =============================================================================
# Nyra — Production Deployment Validation Script
# =============================================================================
# Validates all critical services after deployment.
# Usage: ./scripts/validate-deployment.sh [BASE_URL]
# =============================================================================

set -euo pipefail

BASE_URL="${1:-http://localhost:8000}"
PASS=0
FAIL=0
TOTAL=0

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

check() {
    local name="$1"
    local result="$2"
    TOTAL=$((TOTAL + 1))

    if [ "$result" = "pass" ]; then
        echo -e "  ${GREEN}✓${NC} $name"
        PASS=$((PASS + 1))
    else
        echo -e "  ${RED}✗${NC} $name"
        FAIL=$((FAIL + 1))
    fi
}

http_check() {
    local endpoint="$1"
    local expected="${2:-200}"
    local status
    status=$(curl -s -o /dev/null -w '%{http_code}' --max-time 10 "$BASE_URL$endpoint" 2>/dev/null || echo "000")
    [ "$status" = "$expected" ]
}

# ── Database ─────────────────────────────────────────────────────────────────
echo -e "\n${YELLOW}Database Checks${NC}"
if http_check "/health/ready" "200"; then
    check "Database connectivity" "pass"
else
    check "Database connectivity" "fail"
fi

# ── Redis ────────────────────────────────────────────────────────────────────
echo -e "\n${YELLOW}Redis Checks${NC}"
if http_check "/health/ready" "200"; then
    check "Redis connectivity" "pass"
else
    check "Redis connectivity" "fail"
fi

# ── API Health ───────────────────────────────────────────────────────────────
echo -e "\n${YELLOW}API Health Checks${NC}"
if http_check "/health" "200"; then
    check "Basic health endpoint" "pass"
else
    check "Basic health endpoint" "fail"
fi

if http_check "/health/live" "200"; then
    check "Liveness probe" "pass"
else
    check "Liveness probe" "fail"
fi

if http_check "/health/ready" "200"; then
    check "Readiness probe" "pass"
else
    check "Readiness probe" "fail"
fi

# ── Authentication ───────────────────────────────────────────────────────────
echo -e "\n${YELLOW}Authentication Checks${NC}"
AUTH_STATUS=$(curl -s -o /dev/null -w '%{http_code}' --max-time 10 "$BASE_URL/api/auth/me" 2>/dev/null || echo "000")
if [ "$AUTH_STATUS" = "401" ] || [ "$AUTH_STATUS" = "403" ]; then
    check "Auth endpoint (expects 401/403 without token)" "pass"
else
    check "Auth endpoint" "fail"
fi

# ── Metrics ──────────────────────────────────────────────────────────────────
echo -e "\n${YELLOW}Metrics Checks${NC}"
if http_check "/metrics" "200"; then
    check "Prometheus metrics endpoint" "pass"
else
    check "Prometheus metrics endpoint" "fail"
fi

# ── AI Engines ───────────────────────────────────────────────────────────────
echo -e "\n${YELLOW}AI Engine Checks${NC}"
if http_check "/api/brain/status" "200"; then
    check "Brain engine status" "pass"
else
    check "Brain engine status" "fail"
fi

# ── Memory ───────────────────────────────────────────────────────────────────
echo -e "\n${YELLOW}Memory Checks${NC}"
MEMORY_STATUS=$(curl -s -o /dev/null -w '%{http_code}' --max-time 10 "$BASE_URL/api/memory/search?q=test" 2>/dev/null || echo "000")
if [ "$MEMORY_STATUS" = "200" ] || [ "$MEMORY_STATUS" = "401" ] || [ "$MEMORY_STATUS" = "403" ]; then
    check "Memory search endpoint" "pass"
else
    check "Memory search endpoint" "fail"
fi

# ── Voice ────────────────────────────────────────────────────────────────────
echo -e "\n${YELLOW}Voice Checks${NC}"
VOICE_STATUS=$(curl -s -o /dev/null -w '%{http_code}' --max-time 10 "$BASE_URL/api/voice/status" 2>/dev/null || echo "000")
if [ "$VOICE_STATUS" = "200" ] || [ "$VOICE_STATUS" = "401" ] || [ "$VOICE_STATUS" = "403" ]; then
    check "Voice status endpoint" "pass"
else
    check "Voice status endpoint" "fail"
fi

# ── Summary ──────────────────────────────────────────────────────────────────
echo -e "\n${YELLOW}═══════════════════════════════════════${NC}"
echo -e "  Total: $TOTAL | ${GREEN}Pass: $PASS${NC} | ${RED}Fail: $FAIL${NC}"
echo -e "${YELLOW}═══════════════════════════════════════${NC}"

if [ "$FAIL" -gt 0 ]; then
    echo -e "\n${RED}Deployment validation FAILED${NC}"
    exit 1
else
    echo -e "\n${GREEN}Deployment validation PASSED${NC}"
    exit 0
fi
