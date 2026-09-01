"""
Session Service — Active session tracking and management.

Tracks user sessions for security, multi-device support,
and session lifecycle management.
"""

from __future__ import annotations

import hashlib
import logging
from datetime import datetime, timedelta, timezone
from typing import List, Optional

from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import UserSessionModel

logger = logging.getLogger("nyra.services.session")


class SessionService:
    """Manages active user sessions."""

    def __init__(
        self,
        db: AsyncSession,
        *,
        session_ttl_hours: int = 24,
        max_sessions_per_user: int = 5,
    ) -> None:
        self._db = db
        self._ttl_hours = session_ttl_hours
        self._max_sessions = max_sessions_per_user

    async def create_session(
        self,
        user_id: str,
        token: str,
        *,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> UserSessionModel:
        """Create a new session for a user."""
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        expires_at = datetime.now(timezone.utc) + timedelta(
            hours=self._ttl_hours,
        )

        session = UserSessionModel(
            user_id=user_id,
            token_hash=token_hash,
            ip_address=ip_address,
            user_agent=user_agent,
            expires_at=expires_at,
        )
        self._db.add(session)

        # Enforce max sessions per user
        await self._enforce_max_sessions(user_id)

        await self._db.flush()
        logger.debug("Session created for user: %s", user_id)
        return session

    async def get_session(self, session_id: str) -> Optional[UserSessionModel]:
        """Get a session by ID."""
        result = await self._db.execute(
            select(UserSessionModel).where(UserSessionModel.id == session_id),
        )
        return result.scalar_one_or_none()

    async def get_session_by_token(
        self,
        token: str,
    ) -> Optional[UserSessionModel]:
        """Get a session by its token hash."""
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        result = await self._db.execute(
            select(UserSessionModel).where(
                UserSessionModel.token_hash == token_hash,
                UserSessionModel.is_active == True,
            ),
        )
        return result.scalar_one_or_none()

    async def get_user_sessions(
        self,
        user_id: str,
        *,
        active_only: bool = True,
    ) -> List[UserSessionModel]:
        """Get all sessions for a user."""
        stmt = select(UserSessionModel).where(
            UserSessionModel.user_id == user_id,
        )
        if active_only:
            stmt = stmt.where(UserSessionModel.is_active == True)
        stmt = stmt.order_by(UserSessionModel.created_at.desc())
        result = await self._db.execute(stmt)
        return list(result.scalars().all())

    async def revoke_session(self, session_id: str) -> bool:
        """Revoke a specific session."""
        session = await self.get_session(session_id)
        if session is None:
            return False
        session.is_active = False
        await self._db.flush()
        return True

    async def revoke_all_user_sessions(
        self,
        user_id: str,
        *,
        except_session_id: Optional[str] = None,
    ) -> int:
        """Revoke all sessions for a user. Returns count revoked."""
        sessions = await self.get_user_sessions(user_id)
        count = 0
        for session in sessions:
            if session.id != except_session_id:
                session.is_active = False
                count += 1
        if count:
            await self._db.flush()
        return count

    async def cleanup_expired(self) -> int:
        """Remove expired sessions. Returns count cleaned."""
        now = datetime.now(timezone.utc)
        result = await self._db.execute(
            select(UserSessionModel).where(
                UserSessionModel.expires_at < now,
                UserSessionModel.is_active == True,
            ),
        )
        sessions = list(result.scalars().all())
        for session in sessions:
            session.is_active = False
        if sessions:
            await self._db.flush()
        return len(sessions)

    async def _enforce_max_sessions(self, user_id: str) -> None:
        """Enforce max sessions per user by reviving oldest."""
        sessions = await self.get_user_sessions(user_id)
        if len(sessions) >= self._max_sessions:
            # Revoke oldest sessions
            to_revoke = sessions[self._max_sessions - 1:]
            for s in to_revoke:
                s.is_active = False

    @property
    def active_session_count(self) -> int:
        """Placeholder — requires a separate query in production."""
        return 0
