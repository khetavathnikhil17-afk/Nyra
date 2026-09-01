"""
Audit Service — Security and compliance audit logging.

Tracks user actions, system changes, and security events.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import AuditLogModel

logger = logging.getLogger("nyra.services.audit")


class AuditService:
    """Manages audit logging for compliance and security."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def log(
        self,
        *,
        user_id: Optional[str] = None,
        action: str,
        resource_type: str,
        resource_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> AuditLogModel:
        """Create an audit log entry."""
        entry = AuditLogModel(
            user_id=user_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            details_json=details,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        self._db.add(entry)
        await self._db.flush()
        return entry

    async def get_logs(
        self,
        *,
        user_id: Optional[str] = None,
        action: Optional[str] = None,
        resource_type: Optional[str] = None,
        since: Optional[datetime] = None,
        offset: int = 0,
        limit: int = 100,
    ) -> List[AuditLogModel]:
        """Query audit logs with filters."""
        stmt = select(AuditLogModel)
        if user_id:
            stmt = stmt.where(AuditLogModel.user_id == user_id)
        if action:
            stmt = stmt.where(AuditLogModel.action == action)
        if resource_type:
            stmt = stmt.where(AuditLogModel.resource_type == resource_type)
        if since:
            stmt = stmt.where(AuditLogModel.created_at >= since)
        stmt = stmt.order_by(
            AuditLogModel.created_at.desc(),
        ).offset(offset).limit(limit)
        result = await self._db.execute(stmt)
        return list(result.scalars().all())

    async def get_user_activity(
        self,
        user_id: str,
        *,
        days: int = 30,
    ) -> List[Dict[str, Any]]:
        """Get recent activity for a user."""
        since = datetime.now(timezone.utc) - timedelta(days=days)
        logs = await self.get_logs(user_id=user_id, since=since, limit=500)
        return [
            {
                "id": log.id,
                "action": log.action,
                "resource_type": log.resource_type,
                "resource_id": log.resource_id,
                "ip_address": log.ip_address,
                "created_at": log.created_at.isoformat(),
            }
            for log in logs
        ]

    async def get_action_summary(
        self,
        *,
        since: Optional[datetime] = None,
    ) -> List[Dict[str, Any]]:
        """Get counts by action type."""
        stmt = select(
            AuditLogModel.action,
            func.count(),
        )
        if since:
            stmt = stmt.where(AuditLogModel.created_at >= since)
        stmt = stmt.group_by(AuditLogModel.action)
        result = await self._db.execute(stmt)
        return [
            {"action": row[0], "count": row[1]}
            for row in result.all()
        ]

    async def get_resource_summary(
        self,
        *,
        since: Optional[datetime] = None,
    ) -> List[Dict[str, Any]]:
        """Get counts by resource type."""
        stmt = select(
            AuditLogModel.resource_type,
            func.count(),
        )
        if since:
            stmt = stmt.where(AuditLogModel.created_at >= since)
        stmt = stmt.group_by(AuditLogModel.resource_type)
        result = await self._db.execute(stmt)
        return [
            {"resource_type": row[0], "count": row[1]}
            for row in result.all()
        ]

    async def get_security_events(
        self,
        *,
        days: int = 7,
    ) -> List[AuditLogModel]:
        """Get security-relevant events (login, password change, etc.)."""
        security_actions = {
            "user.login",
            "user.login_failed",
            "user.register",
            "user.password_change",
            "user.delete",
            "user.admin_grant",
            "session.create",
            "session.revoke",
        }
        since = datetime.now(timezone.utc) - timedelta(days=days)
        logs = await self.get_logs(since=since, limit=1000)
        return [
            log for log in logs
            if log.action in security_actions
        ]

    async def cleanup_old_logs(
        self,
        *,
        days: int = 90,
    ) -> int:
        """Delete audit logs older than N days."""
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        result = await self._db.execute(
            select(AuditLogModel).where(
                AuditLogModel.created_at < cutoff,
            ),
        )
        old = list(result.scalars().all())
        for log in old:
            await self._db.delete(log)
        if old:
            await self._db.flush()
        return len(old)
