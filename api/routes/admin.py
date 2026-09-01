"""
Admin API Routes — Secure endpoints for platform administration.

Provides health, metrics, analytics, user statistics,
logs, and system management.

Requires admin role via RBAC checks.
"""

from __future__ import annotations

import asyncio
import time
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from api.auth import get_current_user, get_audit_logger, _get_client_ip
from database.engine import get_db
from database.models import (
    UserModel,
    ConversationModel,
    FileUploadModel,
    NotificationModel,
    BackgroundJobModel,
    AuditLogModel,
    AnalyticsEventModel,
    FeatureFlagModel,
)
from security.interfaces import AuditAction, Role

router = APIRouter(prefix="/admin", tags=["admin"])


async def require_admin(
    current_user: UserModel = Depends(get_current_user),
) -> UserModel:
    """Dependency that requires admin role. Checks is_admin flag."""
    if not current_user.is_admin:
        raise HTTPException(
            status_code=403,
            detail="Admin access required",
        )
    return current_user


async def require_super_admin(
    current_user: UserModel = Depends(get_current_user),
) -> UserModel:
    """Dependency that requires super admin role."""
    if not current_user.is_admin:
        raise HTTPException(
            status_code=403,
            detail="Super admin access required",
        )
    # Additional check: super_admin could be a separate flag in the future
    # For now, admin is sufficient
    return current_user


# ----------------------------------------------------------
# Health & Status
# ----------------------------------------------------------


@router.get("/health")
async def admin_health(
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: UserModel = Depends(require_admin),
) -> Dict[str, Any]:
    """Detailed system health check."""
    # Audit log admin action
    al = get_audit_logger()
    ip = _get_client_ip(request)
    await al.log(
        AuditAction.ADMIN_ACTION,
        user_id=admin.id,
        resource_type="system",
        ip_address=ip,
        details={"action": "health_check"},
    )

    # Database check
    try:
        await db.execute(select(func.count()).select_from(UserModel))
        db_status = "healthy"
    except Exception as exc:
        db_status = f"unhealthy: {exc}"

    return {
        "status": "healthy" if db_status == "healthy" else "degraded",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "database": db_status,
    }


@router.get("/metrics")
async def admin_metrics(
    db: AsyncSession = Depends(get_db),
    admin: UserModel = Depends(require_admin),
) -> Dict[str, Any]:
    """System metrics and counters."""
    # Parallelize all COUNT queries (avoids sequential await chain)
    user_count_r, active_users_r, conv_count_r, file_count_r, notif_count_r, job_count_r = (
        await asyncio.gather(
            db.execute(select(func.count()).select_from(UserModel)),
            db.execute(select(func.count()).select_from(UserModel).where(UserModel.is_active == True)),
            db.execute(select(func.count()).select_from(ConversationModel)),
            db.execute(select(func.count()).select_from(FileUploadModel)),
            db.execute(select(func.count()).select_from(NotificationModel)),
            db.execute(select(func.count()).select_from(BackgroundJobModel).where(BackgroundJobModel.status == "pending")),
        )
    )

    return {
        "users": {
            "total": user_count_r.scalar_one(),
            "active": active_users_r.scalar_one(),
        },
        "conversations": {"total": conv_count_r.scalar_one()},
        "files": {"total": file_count_r.scalar_one()},
        "notifications": {"total": notif_count_r.scalar_one()},
        "background_jobs": {"pending": job_count_r.scalar_one()},
    }


# ----------------------------------------------------------
# User Statistics
# ----------------------------------------------------------


@router.get("/users/stats")
async def user_statistics(
    db: AsyncSession = Depends(get_db),
    admin: UserModel = Depends(require_admin),
) -> Dict[str, Any]:
    """User registration and activity statistics."""
    now = datetime.now(timezone.utc)

    total_r, active_r, verified_r, admins_r = await asyncio.gather(
        db.execute(select(func.count()).select_from(UserModel)),
        db.execute(select(func.count()).select_from(UserModel).where(UserModel.is_active == True)),
        db.execute(select(func.count()).select_from(UserModel).where(UserModel.is_verified == True)),
        db.execute(select(func.count()).select_from(UserModel).where(UserModel.is_admin == True)),
    )

    return {
        "total_users": total_r.scalar_one(),
        "active_users": active_r.scalar_one(),
        "verified_users": verified_r.scalar_one(),
        "admin_users": admins_r.scalar_one(),
    }


@router.get("/users")
async def list_users(
    db: AsyncSession = Depends(get_db),
    admin: UserModel = Depends(require_admin),
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
) -> Dict[str, Any]:
    """List all users with pagination."""
    result = await db.execute(
        select(UserModel)
        .order_by(UserModel.created_at.desc())
        .offset(offset)
        .limit(limit),
    )
    users = result.scalars().all()

    return {
        "users": [
            {
                "id": u.id,
                "username": u.username,
                "email": u.email,
                "is_active": u.is_active,
                "is_verified": u.is_verified,
                "is_admin": u.is_admin,
                "created_at": u.created_at.isoformat(),
            }
            for u in users
        ],
        "offset": offset,
        "limit": limit,
    }


# ----------------------------------------------------------
# Analytics
# ----------------------------------------------------------


@router.get("/analytics")
async def platform_analytics(
    db: AsyncSession = Depends(get_db),
    admin: UserModel = Depends(require_admin),
) -> Dict[str, Any]:
    """Platform-wide analytics summary."""
    total_events = await db.execute(
        select(func.count()).select_from(AnalyticsEventModel),
    )
    event_types = await db.execute(
        select(
            AnalyticsEventModel.event_type,
            func.count(),
        ).group_by(AnalyticsEventModel.event_type),
    )

    return {
        "total_events": total_events.scalar_one(),
        "event_breakdown": {
            row[0]: row[1] for row in event_types.all()
        },
    }


# ----------------------------------------------------------
# Audit Logs
# ----------------------------------------------------------


@router.get("/audit")
async def get_audit_logs(
    db: AsyncSession = Depends(get_db),
    admin: UserModel = Depends(require_admin),
    user_id: Optional[str] = None,
    action: Optional[str] = None,
    resource_type: Optional[str] = None,
    offset: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
) -> Dict[str, Any]:
    """Query audit logs with filters."""
    stmt = select(AuditLogModel)
    if user_id:
        stmt = stmt.where(AuditLogModel.user_id == user_id)
    if action:
        stmt = stmt.where(AuditLogModel.action == action)
    if resource_type:
        stmt = stmt.where(AuditLogModel.resource_type == resource_type)
    stmt = stmt.order_by(
        AuditLogModel.created_at.desc(),
    ).offset(offset).limit(limit)

    result = await db.execute(stmt)
    logs = result.scalars().all()

    return {
        "logs": [
            {
                "id": log.id,
                "user_id": log.user_id,
                "action": log.action,
                "resource_type": log.resource_type,
                "resource_id": log.resource_id,
                "ip_address": log.ip_address,
                "created_at": log.created_at.isoformat(),
            }
            for log in logs
        ],
        "offset": offset,
        "limit": limit,
    }


# ----------------------------------------------------------
# Feature Flags
# ----------------------------------------------------------


@router.get("/feature-flags")
async def list_feature_flags(
    db: AsyncSession = Depends(get_db),
    admin: UserModel = Depends(require_admin),
) -> Dict[str, Any]:
    """List all feature flags."""
    result = await db.execute(select(FeatureFlagModel))
    flags = result.scalars().all()

    return {
        "flags": [
            {
                "key": f.key,
                "name": f.name,
                "description": f.description,
                "is_enabled": f.is_enabled,
                "rollout_percentage": f.rollout_percentage,
                "environment": f.environment,
            }
            for f in flags
        ],
    }


@router.post("/feature-flags")
async def create_feature_flag(
    key: str,
    name: str,
    db: AsyncSession = Depends(get_db),
    admin: UserModel = Depends(require_admin),
    description: Optional[str] = None,
    is_enabled: bool = False,
    rollout_percentage: int = 100,
) -> Dict[str, Any]:
    """Create a new feature flag."""
    flag = FeatureFlagModel(
        key=key,
        name=name,
        description=description,
        is_enabled=is_enabled,
        rollout_percentage=rollout_percentage,
    )
    db.add(flag)
    await db.flush()

    return {"flag": flag.key, "created": True}


@router.put("/feature-flags/{flag_key}")
async def update_feature_flag(
    flag_key: str,
    db: AsyncSession = Depends(get_db),
    admin: UserModel = Depends(require_admin),
    is_enabled: Optional[bool] = None,
    rollout_percentage: Optional[int] = None,
) -> Dict[str, Any]:
    """Update a feature flag."""
    result = await db.execute(
        select(FeatureFlagModel).where(FeatureFlagModel.key == flag_key),
    )
    flag = result.scalar_one_or_none()
    if flag is None:
        raise HTTPException(status_code=404, detail="Flag not found")

    if is_enabled is not None:
        flag.is_enabled = is_enabled
    if rollout_percentage is not None:
        flag.rollout_percentage = rollout_percentage
    flag.updated_at = datetime.now(timezone.utc)
    await db.flush()

    return {"flag": flag.key, "updated": True}


# ----------------------------------------------------------
# Background Jobs
# ----------------------------------------------------------


# ----------------------------------------------------------
# Diagnostics
# ----------------------------------------------------------


@router.get("/diagnostics")
async def system_diagnostics(
    request: Request,
    admin: UserModel = Depends(require_admin),
) -> Dict[str, Any]:
    """Full system diagnostics — memory, threads, cache, sessions, websockets, modules."""
    from observability.diagnostics import DiagnosticsCollector

    collector = getattr(request.app.state, "diagnostics_collector", None)
    if not collector:
        collector = DiagnosticsCollector()

    # Audit log
    al = get_audit_logger()
    ip = _get_client_ip(request)
    await al.log(
        AuditAction.ADMIN_ACTION,
        user_id=admin.id,
        resource_type="system",
        ip_address=ip,
        details={"action": "diagnostics"},
    )

    diagnostics = await collector.collect()
    return diagnostics


# ----------------------------------------------------------
# Performance Dashboard
# ----------------------------------------------------------


@router.get("/performance")
async def performance_dashboard(
    request: Request,
    admin: UserModel = Depends(require_admin),
) -> Dict[str, Any]:
    """Performance dashboard data — metrics, latency, throughput, errors."""
    metrics_collector = getattr(request.app.state, "metrics_collector", None)
    health_registry = getattr(request.app.state, "health_registry", None)

    # Audit log
    al = get_audit_logger()
    ip = _get_client_ip(request)
    await al.log(
        AuditAction.ADMIN_ACTION,
        user_id=admin.id,
        resource_type="system",
        ip_address=ip,
        details={"action": "performance_dashboard"},
    )

    dashboard_data: Dict[str, Any] = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

    if metrics_collector:
        dashboard_data["metrics"] = metrics_collector.get_dashboard_data()

    if health_registry:
        results = health_registry.get_last_results()
        dashboard_data["health"] = {
            "status": health_registry.get_aggregate_status().value,
            "uptime_seconds": round(health_registry.get_uptime(), 2),
            "components": {
                name: {
                    "status": r.status.value,
                    "message": r.message,
                    "duration_ms": round(r.duration_ms, 2),
                }
                for name, r in results.items()
            },
        }

    return dashboard_data


@router.get("/jobs")
async def list_background_jobs(
    db: AsyncSession = Depends(get_db),
    admin: UserModel = Depends(require_admin),
    status: Optional[str] = None,
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
) -> Dict[str, Any]:
    """List background jobs."""
    stmt = select(BackgroundJobModel)
    if status:
        stmt = stmt.where(BackgroundJobModel.status == status)
    stmt = stmt.order_by(
        BackgroundJobModel.created_at.desc(),
    ).offset(offset).limit(limit)

    result = await db.execute(stmt)
    jobs = result.scalars().all()

    return {
        "jobs": [
            {
                "id": j.id,
                "type": j.job_type,
                "status": j.status,
                "priority": j.priority,
                "attempts": j.attempts,
                "created_at": j.created_at.isoformat(),
                "started_at": j.started_at.isoformat() if j.started_at else None,
                "completed_at": j.completed_at.isoformat() if j.completed_at else None,
            }
            for j in jobs
        ],
        "offset": offset,
        "limit": limit,
    }
