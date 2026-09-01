"""
Security Framework — Threat Detection.

Real-time threat detection for SQL injection, XSS, CSRF,
brute force, and suspicious activity.
"""

from __future__ import annotations

import logging
import time
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

from .interfaces import ThreatEvent, ThreatType

logger = logging.getLogger("nyra.security.threat_detection")


class ThreatDetector:
    """Real-time threat detection and monitoring."""

    def __init__(self) -> None:
        self._events: List[ThreatEvent] = []
        self._ip_threats: Dict[str, List[ThreatEvent]] = defaultdict(list)
        self._user_threats: Dict[str, List[ThreatEvent]] = defaultdict(list)
        self._blocked_ips: Dict[str, float] = {}
        self._listeners: List[Callable[..., Any]] = []
        self._thresholds: Dict[str, int] = {
            "ip_threats_per_minute": 10,
            "user_threats_per_hour": 20,
            "global_threats_per_minute": 50,
        }

    def add_listener(self, listener: Callable[..., Any]) -> None:
        self._listeners.append(listener)

    async def report_threat(
        self,
        threat_type: ThreatType,
        source_ip: str = "",
        user_id: Optional[str] = None,
        path: str = "",
        payload: str = "",
        severity: str = "medium",
        details: Optional[Dict[str, Any]] = None,
    ) -> ThreatEvent:
        event = ThreatEvent(
            threat_type=threat_type,
            severity=severity,
            source_ip=source_ip,
            user_id=user_id,
            path=path,
            payload=payload[:500],
            details=details or {},
        )
        self._events.append(event)
        if source_ip:
            self._ip_threats[source_ip].append(event)
        if user_id:
            self._user_threats[user_id].append(event)
        logger.warning(
            "THREAT: %s from %s (severity=%s, path=%s)",
            threat_type.value, source_ip, severity, path,
        )
        await self._notify_listeners(event)
        await self._check_auto_block(source_ip)
        return event

    async def _notify_listeners(self, event: ThreatEvent) -> None:
        for listener in self._listeners:
            try:
                import asyncio
                if asyncio.iscoroutinefunction(listener):
                    await listener(event)
                else:
                    listener(event)
            except Exception:
                pass

    async def _check_auto_block(self, ip_address: str) -> None:
        if not ip_address:
            return
        now = time.time()
        recent = [
            e for e in self._ip_threats.get(ip_address, [])
            if (now - e.created_at.timestamp()) < 60
        ]
        if len(recent) >= self._thresholds["ip_threats_per_minute"]:
            self._blocked_ips[ip_address] = now + 3600
            logger.warning(
                "Auto-blocked IP %s due to %d threats in 1 minute",
                ip_address, len(recent),
            )

    async def is_ip_blocked(self, ip_address: str) -> bool:
        block_until = self._blocked_ips.get(ip_address, 0)
        if time.time() < block_until:
            return True
        if block_until:
            del self._blocked_ips[ip_address]
        return False

    async def block_ip(self, ip_address: str, duration_seconds: int = 3600) -> None:
        self._blocked_ips[ip_address] = time.time() + duration_seconds
        logger.info("Blocked IP %s for %ds", ip_address, duration_seconds)

    async def unblock_ip(self, ip_address: str) -> bool:
        if ip_address in self._blocked_ips:
            del self._blocked_ips[ip_address]
            return True
        return False

    async def scan_request(
        self,
        path: str,
        query: str = "",
        body: str = "",
        ip_address: str = "",
        user_agent: str = "",
        user_id: Optional[str] = None,
    ) -> List[ThreatEvent]:
        from .security_headers import InputValidator
        validator = InputValidator()
        threats: List[ThreatEvent] = []
        for field_name, field_value in [
            ("path", path), ("query", query), ("body", body),
        ]:
            if not field_value:
                continue
            if validator.detect_sql_injection(field_value):
                threats.append(await self.report_threat(
                    ThreatType.SQL_INJECTION, ip_address, user_id,
                    path, field_value, "high",
                    {"field": field_name},
                ))
            if validator.detect_xss(field_value):
                threats.append(await self.report_threat(
                    ThreatType.XSS_ATTACK, ip_address, user_id,
                    path, field_value, "high",
                    {"field": field_name},
                ))
            if validator.detect_path_traversal(field_value):
                threats.append(await self.report_threat(
                    ThreatType.PATH_TRAVERSAL, ip_address, user_id,
                    path, field_value, "high",
                    {"field": field_name},
                ))
            if validator.detect_command_injection(field_value):
                threats.append(await self.report_threat(
                    ThreatType.COMMAND_INJECTION, ip_address, user_id,
                    path, field_value, "critical",
                    {"field": field_name},
                ))
        if user_agent and self._is_suspicious_ua(user_agent):
            threats.append(await self.report_threat(
                ThreatType.SUSPICIOUS_UA, ip_address, user_id,
                path, user_agent, "low",
                {"user_agent": user_agent},
            ))
        if len(body) > 10_000_000:
            threats.append(await self.report_threat(
                ThreatType.LARGE_PAYLOAD, ip_address, user_id,
                path, "", "medium",
                {"payload_size": len(body)},
            ))
        return threats

    def _is_suspicious_ua(self, user_agent: str) -> bool:
        suspicious = ["sqlmap", "nikto", "nessus", "openvas", "nmap", "masscan"]
        ua_lower = user_agent.lower()
        return any(s in ua_lower for s in suspicious)

    async def get_threats(
        self,
        source_ip: Optional[str] = None,
        user_id: Optional[str] = None,
        threat_type: Optional[ThreatType] = None,
        since: Optional[datetime] = None,
        limit: int = 100,
    ) -> List[ThreatEvent]:
        events = self._events
        if source_ip:
            events = [e for e in events if e.source_ip == source_ip]
        if user_id:
            events = [e for e in events if e.user_id == user_id]
        if threat_type:
            events = [e for e in events if e.threat_type == threat_type]
        if since:
            events = [e for e in events if e.created_at >= since]
        return events[-limit:]

    async def get_threat_summary(self, minutes: int = 60) -> Dict[str, Any]:
        now = datetime.now(timezone.utc)
        from datetime import timedelta
        since = now - timedelta(minutes=minutes)
        recent = [e for e in self._events if e.created_at >= since]
        type_counts: Dict[str, int] = {}
        ip_counts: Dict[str, int] = {}
        for e in recent:
            type_counts[e.threat_type.value] = type_counts.get(e.threat_type.value, 0) + 1
            if e.source_ip:
                ip_counts[e.source_ip] = ip_counts.get(e.source_ip, 0) + 1
        top_ips = sorted(ip_counts.items(), key=lambda x: x[1], reverse=True)[:10]
        return {
            "period_minutes": minutes,
            "total_threats": len(recent),
            "by_type": type_counts,
            "top_offending_ips": [{"ip": ip, "count": cnt} for ip, cnt in top_ips],
            "blocked_ips": len(self._blocked_ips),
        }

    def get_stats(self) -> Dict[str, Any]:
        type_counts: Dict[str, int] = {}
        for e in self._events:
            type_counts[e.threat_type.value] = type_counts.get(e.threat_type.value, 0) + 1
        return {
            "total_threats": len(self._events),
            "blocked_ips": len(self._blocked_ips),
            "by_type": type_counts,
        }
