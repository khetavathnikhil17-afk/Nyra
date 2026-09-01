"""
Security Framework — Session Manager.

Manages device-bound sessions with expiration, revocation,
and concurrent session limits. Supports Redis-backed state.
"""

from __future__ import annotations

import hashlib
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from .interfaces import DeviceSession

logger = logging.getLogger("nyra.security.session_manager")


class SessionManager:
    """Manages device-bound user sessions with optional Redis persistence."""

    def __init__(
        self,
        *,
        max_sessions_per_user: int = 10,
        session_timeout_minutes: int = 60,
        absolute_timeout_hours: int = 24,
        redis_store=None,
    ) -> None:
        self._sessions: Dict[str, DeviceSession] = {}
        self._user_sessions: Dict[str, List[str]] = {}
        self._max_sessions = max_sessions_per_user
        self._timeout_minutes = session_timeout_minutes
        self._absolute_timeout_hours = absolute_timeout_hours
        self._redis_store = redis_store

    def _generate_device_id(self, ip_address: str, user_agent: str) -> str:
        raw = f"{ip_address}:{user_agent}"
        return hashlib.sha256(raw.encode()).hexdigest()[:16]

    def _session_to_dict(self, session: DeviceSession) -> Dict[str, Any]:
        return {
            "id": session.id,
            "user_id": session.user_id,
            "device_id": session.device_id,
            "device_fingerprint": session.device_fingerprint,
            "device_name": session.device_name,
            "ip_address": session.ip_address,
            "user_agent": session.user_agent,
            "is_active": session.is_active,
            "last_activity_at": session.last_activity_at.isoformat(),
            "expires_at": session.expires_at.isoformat(),
            "created_at": session.created_at.isoformat(),
        }

    def _dict_to_session(self, data: Dict[str, Any]) -> DeviceSession:
        return DeviceSession(
            id=data["id"],
            user_id=data["user_id"],
            device_id=data.get("device_id", ""),
            device_fingerprint=data.get("device_fingerprint", ""),
            device_name=data.get("device_name", ""),
            ip_address=data.get("ip_address", ""),
            user_agent=data.get("user_agent", ""),
            is_active=data.get("is_active", True),
            last_activity_at=datetime.fromisoformat(data["last_activity_at"]),
            expires_at=datetime.fromisoformat(data["expires_at"]),
            created_at=datetime.fromisoformat(data["created_at"]),
        )

    async def create_session(
        self,
        user_id: str,
        ip_address: str = "",
        user_agent: str = "",
        device_id: str = "",
        device_name: str = "",
    ) -> DeviceSession:
        if not device_id:
            device_id = self._generate_device_id(ip_address, user_agent)
        now = datetime.now(timezone.utc)
        session = DeviceSession(
            user_id=user_id,
            device_id=device_id,
            device_fingerprint=hashlib.sha256(f"{device_id}:{user_agent}".encode()).hexdigest()[:32],
            device_name=device_name,
            ip_address=ip_address,
            user_agent=user_agent,
            last_activity_at=now,
            expires_at=now + timedelta(minutes=self._timeout_minutes),
        )
        self._sessions[session.id] = session
        user_list = self._user_sessions.setdefault(user_id, [])
        user_list.append(session.id)

        # Persist to Redis
        if self._redis_store and self._redis_store.is_available:
            ttl = self._absolute_timeout_hours * 3600
            await self._redis_store.store_session(
                session.id, self._session_to_dict(session), ttl
            )

        active = await self.get_active_sessions(user_id)
        if len(active) > self._max_sessions:
            oldest = sorted(active, key=lambda s: s.last_activity_at)
            for s in oldest[: len(active) - self._max_sessions]:
                await self.revoke_session(s.id)

        logger.info(
            "Created session %s for user %s (device=%s)",
            session.id, user_id, device_id,
        )
        return session

    async def get_session(self, session_id: str) -> Optional[DeviceSession]:
        # Check Redis first
        if self._redis_store and self._redis_store.is_available:
            data = await self._redis_store.get_session(session_id)
            if data:
                session = self._dict_to_session(data)
                if session.is_active and datetime.now(timezone.utc) < session.expires_at:
                    self._sessions[session_id] = session  # cache locally
                    return session
                return None

        session = self._sessions.get(session_id)
        if session and session.is_active and datetime.now(timezone.utc) < session.expires_at:
            return session
        return None

    async def get_session_by_refresh_jti(self, refresh_jti: str) -> Optional[DeviceSession]:
        for session in self._sessions.values():
            if session.device_id and session.is_active:
                return session
        return None

    async def touch_session(self, session_id: str) -> bool:
        session = self._sessions.get(session_id)
        if not session or not session.is_active:
            return False
        now = datetime.now(timezone.utc)
        if now > session.expires_at:
            session.is_active = False
            return False
        session.last_activity_at = now
        session.expires_at = now + timedelta(minutes=self._timeout_minutes)

        if self._redis_store and self._redis_store.is_available:
            ttl = self._absolute_timeout_hours * 3600
            await self._redis_store.store_session(
                session_id, self._session_to_dict(session), ttl
            )

        return True

    async def revoke_session(self, session_id: str) -> bool:
        session = self._sessions.get(session_id)
        if not session:
            return False
        session.is_active = False
        user_list = self._user_sessions.get(session.user_id, [])
        if session_id in user_list:
            user_list.remove(session_id)

        if self._redis_store and self._redis_store.is_available:
            await self._redis_store.delete_session(session_id)

        logger.info("Revoked session %s for user %s", session_id, session.user_id)
        return True

    async def revoke_all_user_sessions(self, user_id: str) -> int:
        session_ids = self._user_sessions.get(user_id, [])
        count = 0
        for sid in session_ids:
            session = self._sessions.get(sid)
            if session and session.is_active:
                session.is_active = False
                count += 1
                if self._redis_store and self._redis_store.is_available:
                    await self._redis_store.delete_session(sid)
        self._user_sessions[user_id] = []
        logger.info("Revoked %d sessions for user %s", count, user_id)
        return count

    async def revoke_other_sessions(
        self, user_id: str, keep_session_id: str
    ) -> int:
        session_ids = self._user_sessions.get(user_id, [])
        count = 0
        for sid in session_ids:
            if sid == keep_session_id:
                continue
            session = self._sessions.get(sid)
            if session and session.is_active:
                session.is_active = False
                count += 1
                if self._redis_store and self._redis_store.is_available:
                    await self._redis_store.delete_session(sid)
        self._user_sessions[user_id] = [keep_session_id]
        return count

    async def get_active_sessions(self, user_id: str) -> List[DeviceSession]:
        session_ids = self._user_sessions.get(user_id, [])
        now = datetime.now(timezone.utc)
        active: List[DeviceSession] = []
        for sid in session_ids:
            session = self._sessions.get(sid)
            if session and session.is_active and now < session.expires_at:
                active.append(session)
            elif session and not session.is_active:
                self._user_sessions[user_id].remove(sid)
        return active

    async def is_session_valid(self, session_id: str) -> bool:
        session = await self.get_session(session_id)
        return session is not None

    async def get_session_count(self, user_id: str) -> int:
        active = await self.get_active_sessions(user_id)
        return len(active)

    async def cleanup_expired(self) -> int:
        now = datetime.now(timezone.utc)
        expired = [
            sid for sid, session in self._sessions.items()
            if session.expires_at < now or not session.is_active
        ]
        for sid in expired:
            session = self._sessions.pop(sid)
            user_list = self._user_sessions.get(session.user_id, [])
            if sid in user_list:
                user_list.remove(sid)
            if self._redis_store and self._redis_store.is_available:
                await self._redis_store.delete_session(sid)
        return len(expired)

    def update_config(
        self,
        *,
        max_sessions: Optional[int] = None,
        timeout_minutes: Optional[int] = None,
    ) -> None:
        if max_sessions is not None:
            self._max_sessions = max_sessions
        if timeout_minutes is not None:
            self._timeout_minutes = timeout_minutes
