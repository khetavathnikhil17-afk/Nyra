"""
Security Framework — Token Manager.

JWT Access + Refresh token lifecycle with rotation, revocation,
and device-bound sessions. Supports Redis-backed state for
persistence across restarts.
"""

from __future__ import annotations

import hashlib
import logging
import secrets
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from jose import JWTError, jwt

from .interfaces import (
    RefreshTokenRecord,
    Role,
    TokenClaims,
    TokenPair,
    TokenType,
)

logger = logging.getLogger("nyra.security.token_manager")


class TokenManager:
    """Manages JWT access and refresh tokens with rotation and Redis-backed state."""

    def __init__(
        self,
        secret_key: str,
        algorithm: str = "HS256",
        access_expire_minutes: int = 15,
        refresh_expire_days: int = 3,
        redis_store=None,
    ) -> None:
        self._secret_key = secret_key
        self._algorithm = algorithm
        self._access_expire_minutes = access_expire_minutes
        self._refresh_expire_days = refresh_expire_days
        self._redis_store = redis_store

        # In-memory fallback (always kept as secondary cache)
        self._refresh_records: Dict[str, RefreshTokenRecord] = {}
        self._revoked_jtis: set[str] = set()
        self._active_access_jtis: Dict[str, str] = {}  # jti -> user_id

    def _hash_token(self, token: str) -> str:
        return hashlib.sha256(token.encode()).hexdigest()

    def _record_to_dict(self, record: RefreshTokenRecord) -> Dict[str, Any]:
        return {
            "id": record.id,
            "user_id": record.user_id,
            "token_hash": record.token_hash,
            "device_id": record.device_id,
            "session_id": record.session_id,
            "is_revoked": record.is_revoked,
            "expires_at": record.expires_at.isoformat(),
            "created_at": record.created_at.isoformat(),
            "replaced_by": record.replaced_by,
        }

    def _dict_to_record(self, data: Dict[str, Any]) -> RefreshTokenRecord:
        return RefreshTokenRecord(
            id=data["id"],
            user_id=data["user_id"],
            token_hash=data["token_hash"],
            device_id=data.get("device_id", ""),
            session_id=data.get("session_id", ""),
            is_revoked=data.get("is_revoked", False),
            expires_at=datetime.fromisoformat(data["expires_at"]),
            created_at=datetime.fromisoformat(data["created_at"]),
            replaced_by=data.get("replaced_by"),
        )

    async def create_token_pair(
        self,
        user_id: str,
        role: Role = Role.USER,
        device_id: str = "",
        session_id: str = "",
    ) -> TokenPair:
        now = datetime.now(timezone.utc)
        access_jti = str(__import__("uuid").uuid4())
        refresh_jti = str(__import__("uuid").uuid4())
        access_claims = {
            "sub": user_id,
            "jti": access_jti,
            "token_type": TokenType.ACCESS.value,
            "role": role.value,
            "device_id": device_id,
            "session_id": session_id,
            "iat": now,
            "exp": now + timedelta(minutes=self._access_expire_minutes),
        }
        refresh_claims = {
            "sub": user_id,
            "jti": refresh_jti,
            "token_type": TokenType.REFRESH.value,
            "role": role.value,
            "device_id": device_id,
            "session_id": session_id,
            "iat": now,
            "exp": now + timedelta(days=self._refresh_expire_days),
        }
        access_token = jwt.encode(access_claims, self._secret_key, algorithm=self._algorithm)
        refresh_token = jwt.encode(refresh_claims, self._secret_key, algorithm=self._algorithm)
        record = RefreshTokenRecord(
            user_id=user_id,
            token_hash=self._hash_token(refresh_token),
            device_id=device_id,
            session_id=session_id,
            expires_at=now + timedelta(days=self._refresh_expire_days),
        )
        # Store in memory (fast lookup)
        self._refresh_records[refresh_jti] = record
        self._active_access_jtis[access_jti] = user_id

        # Persist to Redis if available
        if self._redis_store and self._redis_store.is_available:
            ttl = self._refresh_expire_days * 86400
            await self._redis_store.store_refresh_record(
                refresh_jti, self._record_to_dict(record), ttl
            )
            # Store active access JTIs in Redis too
            access_key = f"access_jti:{access_jti}"
            await self._redis_store.store_refresh_record(
                access_key, {"user_id": user_id}, ttl
            )

        logger.info("Created token pair for user %s (device=%s)", user_id, device_id)
        return TokenPair(
            access_token=access_token,
            refresh_token=refresh_token,
            access_expires_at=now + timedelta(minutes=self._access_expire_minutes),
            refresh_expires_at=now + timedelta(days=self._refresh_expire_days),
            user_id=user_id,
            device_id=device_id,
        )

    async def verify_access_token(self, token: str) -> TokenClaims:
        try:
            payload = jwt.decode(
                token, self._secret_key, algorithms=[self._algorithm],
            )
        except JWTError as exc:
            raise ValueError(f"Invalid token: {exc}") from exc

        jti = payload.get("jti", "")

        # Check revocation (Redis first, then memory fallback)
        revoked = await self._is_jti_revoked(jti)
        if revoked:
            raise ValueError("Token has been revoked")

        token_type = payload.get("token_type", "")
        if token_type != TokenType.ACCESS.value:
            raise ValueError(f"Expected access token, got {token_type}")

        return TokenClaims(
            sub=payload.get("sub", ""),
            exp=datetime.fromtimestamp(payload["exp"], tz=timezone.utc),
            iat=datetime.fromtimestamp(payload["iat"], tz=timezone.utc),
            jti=jti,
            token_type=TokenType.ACCESS,
            role=Role(payload.get("role", Role.USER.value)),
            device_id=payload.get("device_id", ""),
            session_id=payload.get("session_id", ""),
        )

    async def _is_jti_revoked(self, jti: str) -> bool:
        """Check Redis first, fall back to memory."""
        if self._redis_store and self._redis_store.is_available:
            redis_result = await self._redis_store.is_jti_revoked(jti)
            if redis_result is not None:
                return redis_result
        return jti in self._revoked_jtis

    async def refresh_tokens(self, refresh_token: str) -> TokenPair:
        try:
            payload = jwt.decode(
                refresh_token, self._secret_key, algorithms=[self._algorithm],
            )
        except JWTError as exc:
            raise ValueError(f"Invalid refresh token: {exc}") from exc

        jti = payload.get("jti", "")

        # Check revocation
        revoked = await self._is_jti_revoked(jti)
        if revoked:
            raise ValueError("Refresh token has been revoked")

        token_type = payload.get("token_type", "")
        if token_type != TokenType.REFRESH.value:
            raise ValueError(f"Expected refresh token, got {token_type}")

        # Verify the token hash matches (prevents token reuse if leaked)
        record = await self._get_refresh_record(jti)
        if not record or record.is_revoked:
            raise ValueError("Refresh token not found or revoked")

        token_hash = self._hash_token(refresh_token)
        if record.token_hash != token_hash:
            raise ValueError("Refresh token hash mismatch — possible token reuse")

        if datetime.now(timezone.utc) > record.expires_at:
            raise ValueError("Refresh token expired")

        user_id = payload.get("sub", "")
        role = Role(payload.get("role", Role.USER.value))
        device_id = payload.get("device_id", "")
        session_id = payload.get("session_id", "")

        # Revoke the old refresh token
        record.is_revoked = True
        record.replaced_by = jti

        # Persist revocation
        if self._redis_store and self._redis_store.is_available:
            await self._redis_store.store_refresh_record(
                jti, self._record_to_dict(record),
                int((record.expires_at - datetime.now(timezone.utc)).total_seconds()) or 3600
            )
            await self._redis_store.add_revoked_jti(jti)

        new_pair = await self.create_token_pair(user_id, role, device_id, session_id)
        logger.info("Refreshed tokens for user %s (jti=%s)", user_id, jti)
        return new_pair

    async def _get_refresh_record(self, jti: str) -> Optional[RefreshTokenRecord]:
        """Get refresh record from Redis or memory."""
        if self._redis_store and self._redis_store.is_available:
            data = await self._redis_store.get_refresh_record(jti)
            if data:
                return self._dict_to_record(data)
        return self._refresh_records.get(jti)

    async def revoke_token(self, token_jti: str) -> bool:
        self._revoked_jtis.add(token_jti)
        record = self._refresh_records.get(token_jti)
        if record:
            record.is_revoked = True

        if self._redis_store and self._redis_store.is_available:
            await self._redis_store.add_revoked_jti(token_jti)
            if record:
                await self._redis_store.store_refresh_record(
                    token_jti, self._record_to_dict(record)
                )

        logger.info("Revoked token %s", token_jti)
        return True

    async def revoke_all_user_tokens(self, user_id: str) -> int:
        count = 0
        for jti, record in self._refresh_records.items():
            if record.user_id == user_id and not record.is_revoked:
                record.is_revoked = True
                self._revoked_jtis.add(jti)
                count += 1
        for jti, uid in list(self._active_access_jtis.items()):
            if uid == user_id:
                self._revoked_jtis.add(jti)
                del self._active_access_jtis[jti]
                count += 1

        if self._redis_store and self._redis_store.is_available and count > 0:
            ttl = self._refresh_expire_days * 86400
            await self._redis_store.add_bulk_revoked_jtis(
                list(self._revoked_jtis), ttl
            )

        logger.info("Revoked %d tokens for user %s", count, user_id)
        return count

    async def get_active_refresh_tokens(self, user_id: str) -> List[RefreshTokenRecord]:
        results: List[RefreshTokenRecord] = []
        for record in self._refresh_records.values():
            if (
                record.user_id == user_id
                and not record.is_revoked
                and datetime.now(timezone.utc) < record.expires_at
            ):
                results.append(record)
        return results

    async def is_token_revoked(self, token_jti: str) -> bool:
        return await self._is_jti_revoked(token_jti)

    async def cleanup_expired(self) -> int:
        now = datetime.now(timezone.utc)
        expired = [
            jti for jti, record in self._refresh_records.items()
            if record.expires_at < now
        ]
        for jti in expired:
            del self._refresh_records[jti]
            self._revoked_jtis.discard(jti)
        return len(expired)

    def create_password_reset_token(self, user_id: str) -> str:
        now = datetime.now(timezone.utc)
        claims = {
            "sub": user_id,
            "token_type": TokenType.RESET_PASSWORD.value,
            "iat": now,
            "exp": now + timedelta(hours=1),
            "jti": str(__import__("uuid").uuid4()),
        }
        return jwt.encode(claims, self._secret_key, algorithm=self._algorithm)

    def verify_password_reset_token(self, token: str) -> Optional[str]:
        try:
            payload = jwt.decode(
                token, self._secret_key, algorithms=[self._algorithm],
            )
            if payload.get("token_type") != TokenType.RESET_PASSWORD.value:
                return None
            return payload.get("sub")
        except JWTError:
            return None
