"""
Health Routes — Comprehensive health check endpoints.

Provides /health, /health/live, /health/ready with real subsystem checks.
"""

from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from observability.interfaces import HealthStatus

router = APIRouter(prefix="/health", tags=["health"])


def _status_code(status: HealthStatus) -> int:
    """Map health status to HTTP status code."""
    return {
        HealthStatus.HEALTHY: 200,
        HealthStatus.DEGRADED: 200,
        HealthStatus.UNHEALTHY: 503,
        HealthStatus.UNKNOWN: 503,
    }.get(status, 503)


@router.get("")
async def health_check(request: Request) -> JSONResponse:
    """
    Basic health check — liveness probe.

    Returns 200 if the process is running.
    """
    return JSONResponse(
        content={
            "status": "healthy",
            "service": "nyra",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
        status_code=200,
    )


@router.get("/live")
async def liveness(request: Request) -> JSONResponse:
    """
    Liveness probe — Kubernetes/Docker compatible.

    Returns 200 if the process is alive and responsive.
    """
    return JSONResponse(
        content={
            "status": "alive",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
        status_code=200,
    )


@router.get("/ready")
async def readiness(request: Request) -> JSONResponse:
    """
    Readiness probe — checks all critical subsystems.

    Returns 200 only if ALL critical checks pass.
    Returns 503 if any critical check fails.
    """
    health_registry = getattr(request.app.state, "health_registry", None)

    if not health_registry:
        return JSONResponse(
            content={
                "status": "not_ready",
                "message": "Health registry not initialized",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
            status_code=503,
        )

    results = await health_registry.run_all()
    aggregate = health_registry.get_aggregate_status()

    components = {}
    for name, result in results.items():
        components[name] = {
            "status": result.status.value,
            "message": result.message,
            "duration_ms": round(result.duration_ms, 2),
        }

    response = {
        "status": aggregate.value,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "uptime_seconds": round(health_registry.get_uptime(), 2),
        "components": components,
    }

    return JSONResponse(
        content=response,
        status_code=_status_code(aggregate),
    )


@router.get("/history")
async def health_history(request: Request) -> JSONResponse:
    """Get last health check results without re-running checks."""
    health_registry = getattr(request.app.state, "health_registry", None)

    if not health_registry:
        return JSONResponse(
            content={"status": "no_data", "components": {}},
            status_code=200,
        )

    results = health_registry.get_last_results()
    aggregate = health_registry.get_aggregate_status()

    components = {}
    for name, result in results.items():
        components[name] = {
            "status": result.status.value,
            "message": result.message,
            "duration_ms": round(result.duration_ms, 2),
            "timestamp": result.timestamp,
        }

    return JSONResponse(
        content={
            "status": aggregate.value,
            "uptime_seconds": round(health_registry.get_uptime(), 2),
            "components": components,
        },
        status_code=200,
    )
