"""
Security Framework — Audit Logger.

Immutable audit trail for security events, compliance,
and forensic analysis. Supports Redis-backed persistence.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

from .interfaces import AuditAction, AuditEntry

logger = logging.getLogger("nyra.security.audit_logger")


class AuditLogger:
    """Immutable audit trail for security-relevant events with optional Redis persistence."""

    def __init__(self, redis_store=None) -> None:
        self._entries: List[AuditEntry] = []
        self._listeners: List[Callable[..., Any]] = []
        self._alert_thresholds: Dict[str, int] = {
            "login_failed": 5,
            "rate_limit_hit": 10,
            "threat_detected": 1,
        }
        self._redis_store = redis_store

    def add_listener(self, listener: Callable[..., Any]) -> None:
        self._listeners.append(listener)

    async def log(
        self,
        action: AuditAction,
        *,
        user_id: Optional[str] = None,
        resource_type: str = "",
        resource_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
        ip_address: str = "",
        user_agent: str = "",
        success: bool = True,
        threat_level: str = "none",
    ) -> str:
        entry = AuditEntry(
            user_id=user_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            details=details or {},
            ip_address=ip_address,
            user_agent=user_agent,
            success=success,
            threat_level=threat_level,
        )
        self._entries.append(entry)

        # Persist to Redis
        if self._redis_store and self._redis_store.is_available:
            await self._redis_store.append_audit_entry({
                "id": entry.id,
                "user_id": entry.user_id,
                "action": entry.action.value,
                "resource_type": entry.resource_type,
                "resource_id": entry.resource_id,
                "details": entry.details,
                "ip_address": entry.ip_address,
                "user_agent": entry.user_agent,
                "success": entry.success,
                "threat_level": entry.threat_level,
                "created_at": entry.created_at.isoformat(),
            })

        logger.info(
            "AUDIT: %s user=%s resource=%s/%s success=%s ip=%s",
            action.value, user_id, resource_type, resource_id, success, ip_address,
        )
        await self._notify_listeners(entry)
        await self._check_alerts(entry)
        return entry.id

    async def _notify_listeners(self, entry: AuditEntry) -> None:
        for listener in self._listeners:
            try:
                import asyncio
                if asyncio.iscoroutinefunction(listener):
                    await listener(entry)
                else:
                    listener(entry)
            except Exception:
                pass

    async def _check_alerts(self, entry: AuditEntry) -> None:
        if entry.action == AuditAction.LOGIN_FAILED and entry.user_id:
            recent_fails = [
                e for e in self._entries
                if e.action == AuditAction.LOGIN_FAILED
                and e.user_id == entry.user_id
                and (entry.created_at - e.created_at).total_seconds() < 300
            ]
            if len(recent_fails) >= self._alert_thresholds.get("login_failed", 5):
                logger.warning(
                    "ALERT: %d failed logins for user %s in 5 minutes",
                    len(recent_fails), entry.user_id,
                )
        if entry.threat_level in ("high", "critical"):
            logger.warning(
                "ALERT: Threat detected from %s: %s",
                entry.ip_address, entry.details,
            )

    async def query(
        self,
        user_id: Optional[str] = None,
        action: Optional[AuditAction] = None,
        resource_type: Optional[str] = None,
        ip_address: Optional[str] = None,
        success: Optional[bool] = None,
        since: Optional[datetime] = None,
        limit: int = 100,
    ) -> List[AuditEntry]:
        # If Redis is available, prefer its data for completeness
        if self._redis_store and self._redis_store.is_available:
            redis_entries = await self._redis_store.get_audit_entries(limit=limit * 2)
            # Merge with in-memory entries
            all_entries = list(self._entries)
            seen_ids = {e.id for e in all_entries}
            for raw in redis_entries:
                try:
                    entry = AuditEntry(
                        id=raw["id"],
                        user_id=raw.get("user_id"),
                        action=AuditAction(raw["action"]),
                        resource_type=raw.get("resource_type", ""),
                        resource_id=raw.get("resource_id"),
                        details=raw.get("details", {}),
                        ip_address=raw.get("ip_address", ""),
                        user_agent=raw.get("user_agent", ""),
                        success=raw.get("success", True),
                        threat_level=raw.get("threat_level", "none"),
                        created_at=datetime.fromisoformat(raw["created_at"]),
                    )
                    if entry.id not in seen_ids:
                        all_entries.append(entry)
                        seen_ids.add(entry.id)
                except (KeyError, ValueError):
                    continue
            results = all_entries
        else:
            results = list(self._entries)

        if user_id:
            results = [e for e in results if e.user_id == user_id]
        if action:
            results = [e for e in results if e.action == action]
        if resource_type:
            results = [e for e in results if e.resource_type == resource_type]
        if ip_address:
            results = [e for e in results if e.ip_address == ip_address]
        if success is not None:
            results = [e for e in results if e.success == success]
        if since:
            results = [e for e in results if e.created_at >= since]
        return results[-limit:]

    async def get_failed_logins(
        self,
        user_id: Optional[str] = None,
        ip_address: Optional[str] = None,
        minutes: int = 30,
    ) -> List[AuditEntry]:
        from datetime import timedelta
        since = datetime.now(timezone.utc) - timedelta(minutes=minutes)
        results = [
            e for e in self._entries
            if e.action == AuditAction.LOGIN_FAILED and e.created_at >= since
        ]
        if user_id:
            results = [e for e in results if e.user_id == user_id]
        if ip_address:
            results = [e for e in results if e.ip_address == ip_address]
        return results

    async def get_user_activity(
        self, user_id: str, limit: int = 50
    ) -> List[Dict[str, Any]]:
        entries = [
            e for e in self._entries if e.user_id == user_id
        ][-limit:]
        return [
            {
                "id": e.id,
                "action": e.action.value,
                "resource_type": e.resource_type,
                "resource_id": e.resource_id,
                "success": e.success,
                "ip_address": e.ip_address,
                "created_at": e.created_at.isoformat(),
            }
            for e in entries
        ]

    async def export_entries(
        self,
        since: Optional[datetime] = None,
        format: str = "json",
    ) -> str:
        entries = self._entries
        if since:
            entries = [e for e in entries if e.created_at >= since]
        data = [
            {
                "id": e.id,
                "user_id": e.user_id,
                "action": e.action.value,
                "resource_type": e.resource_type,
                "resource_id": e.resource_id,
                "details": e.details,
                "ip_address": e.ip_address,
                "success": e.success,
                "threat_level": e.threat_level,
                "created_at": e.created_at.isoformat(),
            }
            for e in entries
        ]
        if format == "json":
            return json.dumps(data, indent=2)
        return str(data)

    def get_stats(self, user_id: Optional[str] = None) -> Dict[str, Any]:
        entries = self._entries
        if user_id:
            entries = [e for e in entries if e.user_id == user_id]
        action_counts: Dict[str, int] = {}
        for e in entries:
            action_counts[e.action.value] = action_counts.get(e.action.value, 0) + 1
        failed = sum(1 for e in entries if not e.success)
        threats = sum(1 for e in entries if e.threat_level != "none")
        return {
            "total_entries": len(entries),
            "failed_entries": failed,
            "threat_entries": threats,
            "by_action": action_counts,
            "redis_backed": self._redis_store is not None and self._redis_store.is_available,
        }
