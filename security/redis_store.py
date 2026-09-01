"""
Security Framework — Redis-Backed State Store.

Provides persistent storage for token revocation, sessions,
rate limits, and audit logs. Falls back to in-memory when Redis
is unavailable.
"""

from __future__ import annotations

import json
import logging
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

logger = logging.getLogger("nyra.security.redis_store")


class RedisSecurityStore:
    """
    Redis-backed store for security state with graceful fallback.

    All keys are prefixed with 'nyra:sec:' to avoid collisions
    with the cache service namespace.
    """

    PREFIX = "nyra:sec:"
    REVOKED_JTIS_KEY = "revoked_jtis"
    REFRESH_RECORDS_PREFIX = "refresh:"
    SESSIONS_PREFIX = "session:"
    RATE_LIMIT_PREFIX = "ratelimit:"
    BRUTE_FORCE_PREFIX = "brute:"
    AUDIT_LOG_KEY = "audit:entries"
    BLOCKED_IPS_KEY = "blocked_ips"

    def __init__(self, redis_client=None, default_ttl: int = 604800) -> None:
        """
        Args:
            redis_client: An async Redis client (redis.asyncio).
            default_ttl: Default TTL in seconds (7 days).
        """
        self._redis = redis_client
        self._default_ttl = default_ttl
        self._ready = redis_client is not None

    @property
    def is_available(self) -> bool:
        return self._ready and self._redis is not None

    def _key(self, *parts: str) -> str:
        return self.PREFIX + ":".join(parts)

    # ─── Revoked JTIs ────────────────────────────────────────────────────────

    async def add_revoked_jti(self, jti: str, ttl: Optional[int] = None) -> bool:
        if not self.is_available:
            return False
        try:
            await self._redis.sadd(self._key(self.REVOKED_JTIS_KEY), jti)
            if ttl:
                await self._redis.expire(self._key(self.REVOKED_JTIS_KEY), ttl)
            return True
        except Exception as exc:
            logger.debug("Redis add_revoked_jti failed: %s", exc)
            return False

    async def is_jti_revoked(self, jti: str) -> Optional[bool]:
        """Returns True/False if Redis available, None if not (caller uses fallback)."""
        if not self.is_available:
            return None
        try:
            return bool(await self._redis.sismember(self._key(self.REVOKED_JTIS_KEY), jti))
        except Exception as exc:
            logger.debug("Redis is_jti_revoked failed: %s", exc)
            return None

    async def add_bulk_revoked_jtis(self, jtis: List[str], ttl: Optional[int] = None) -> bool:
        if not self.is_available or not jtis:
            return False
        try:
            pipe = self._redis.pipeline()
            key = self._key(self.REVOKED_JTIS_KEY)
            for jti in jtis:
                pipe.sadd(key, jti)
            if ttl:
                pipe.expire(key, ttl)
            await pipe.execute()
            return True
        except Exception as exc:
            logger.debug("Redis add_bulk_revoked_jtis failed: %s", exc)
            return False

    # ─── Refresh Token Records ───────────────────────────────────────────────

    async def store_refresh_record(self, jti: str, record: Dict[str, Any], ttl: Optional[int] = None) -> bool:
        if not self.is_available:
            return False
        try:
            key = self._key(self.REFRESH_RECORDS_PREFIX, jti)
            await self._redis.setex(key, ttl or self._default_ttl, json.dumps(record, default=str))
            return True
        except Exception as exc:
            logger.debug("Redis store_refresh_record failed: %s", exc)
            return False

    async def get_refresh_record(self, jti: str) -> Optional[Dict[str, Any]]:
        if not self.is_available:
            return None
        try:
            raw = await self._redis.get(self._key(self.REFRESH_RECORDS_PREFIX, jti))
            if raw:
                return json.loads(raw)
            return None
        except Exception as exc:
            logger.debug("Redis get_refresh_record failed: %s", exc)
            return None

    async def delete_refresh_record(self, jti: str) -> bool:
        if not self.is_available:
            return False
        try:
            await self._redis.delete(self._key(self.REFRESH_RECORDS_PREFIX, jti))
            return True
        except Exception as exc:
            logger.debug("Redis delete_refresh_record failed: %s", exc)
            return False

    # ─── Sessions ────────────────────────────────────────────────────────────

    async def store_session(self, session_id: str, data: Dict[str, Any], ttl: Optional[int] = None) -> bool:
        if not self.is_available:
            return False
        try:
            key = self._key(self.SESSIONS_PREFIX, session_id)
            await self._redis.setex(key, ttl or self._default_ttl, json.dumps(data, default=str))
            return True
        except Exception as exc:
            logger.debug("Redis store_session failed: %s", exc)
            return False

    async def get_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        if not self.is_available:
            return None
        try:
            raw = await self._redis.get(self._key(self.SESSIONS_PREFIX, session_id))
            if raw:
                return json.loads(raw)
            return None
        except Exception as exc:
            logger.debug("Redis get_session failed: %s", exc)
            return None

    async def delete_session(self, session_id: str) -> bool:
        if not self.is_available:
            return False
        try:
            await self._redis.delete(self._key(self.SESSIONS_PREFIX, session_id))
            return True
        except Exception as exc:
            logger.debug("Redis delete_session failed: %s", exc)
            return False

    async def get_user_sessions(self, user_id: str) -> List[str]:
        if not self.is_available:
            return []
        try:
            pattern = self._key(self.SESSIONS_PREFIX, "*")
            cursor = 0
            session_ids = []
            while True:
                cursor, keys = await self._redis.scan(cursor, match=pattern, count=100)
                for key in keys:
                    raw = await self._redis.get(key)
                    if raw:
                        data = json.loads(raw)
                        if data.get("user_id") == user_id and data.get("is_active", False):
                            sid = key.decode().split(":")[-1]
                            session_ids.append(sid)
                if cursor == 0:
                    break
            return session_ids
        except Exception as exc:
            logger.debug("Redis get_user_sessions failed: %s", exc)
            return []

    # ─── Rate Limiting ───────────────────────────────────────────────────────

    async def increment_rate_limit(self, key: str, window_seconds: int) -> int:
        """Increment and return count. Returns -1 on failure."""
        if not self.is_available:
            return -1
        try:
            redis_key = self._key(self.RATE_LIMIT_PREFIX, key)
            pipe = self._redis.pipeline()
            pipe.incr(redis_key)
            pipe.expire(redis_key, window_seconds)
            results = await pipe.execute()
            return results[0]
        except Exception as exc:
            logger.debug("Redis increment_rate_limit failed: %s", exc)
            return -1

    async def get_rate_limit_count(self, key: str) -> int:
        if not self.is_available:
            return 0
        try:
            raw = await self._redis.get(self._key(self.RATE_LIMIT_PREFIX, key))
            return int(raw) if raw else 0
        except Exception as exc:
            logger.debug("Redis get_rate_limit_count failed: %s", exc)
            return 0

    # ─── Brute Force / IP Blocking ───────────────────────────────────────────

    async def set_brute_force_block(self, identifier: str, block_seconds: int) -> bool:
        if not self.is_available:
            return False
        try:
            key = self._key(self.BRUTE_FORCE_PREFIX, identifier)
            await self._redis.setex(key, block_seconds, "1")
            return True
        except Exception as exc:
            logger.debug("Redis set_brute_force_block failed: %s", exc)
            return False

    async def is_brute_force_blocked(self, identifier: str) -> Optional[bool]:
        if not self.is_available:
            return None
        try:
            return await self._redis.exists(self._key(self.BRUTE_FORCE_PREFIX, identifier)) > 0
        except Exception as exc:
            logger.debug("Redis is_brute_force_blocked failed: %s", exc)
            return None

    async def record_login_attempt(self, identifier: str, window_seconds: int) -> int:
        """Record a login attempt and return count in window."""
        if not self.is_available:
            return -1
        try:
            key = self._key(self.BRUTE_FORCE_PREFIX, "attempts", identifier)
            now = time.time()
            pipe = self._redis.pipeline()
            pipe.zadd(key, {str(now): now})
            pipe.zremrangebyscore(key, 0, now - window_seconds)
            pipe.zcard(key)
            pipe.expire(key, window_seconds)
            results = await pipe.execute()
            return results[2]
        except Exception as exc:
            logger.debug("Redis record_login_attempt failed: %s", exc)
            return -1

    async def clear_login_attempts(self, identifier: str) -> bool:
        if not self.is_available:
            return False
        try:
            await self._redis.delete(self._key(self.BRUTE_FORCE_PREFIX, "attempts", identifier))
            return True
        except Exception as exc:
            logger.debug("Redis clear_login_attempts failed: %s", exc)
            return False

    # ─── Audit Log ───────────────────────────────────────────────────────────

    async def append_audit_entry(self, entry: Dict[str, Any], max_entries: int = 50000) -> bool:
        if not self.is_available:
            return False
        try:
            key = self._key(self.AUDIT_LOG_KEY)
            pipe = self._redis.pipeline()
            pipe.rpush(key, json.dumps(entry, default=str))
            pipe.ltrim(key, -max_entries, -1)
            pipe.expire(key, self._default_ttl)
            await pipe.execute()
            return True
        except Exception as exc:
            logger.debug("Redis append_audit_entry failed: %s", exc)
            return False

    async def get_audit_entries(self, limit: int = 100) -> List[Dict[str, Any]]:
        if not self.is_available:
            return []
        try:
            key = self._key(self.AUDIT_LOG_KEY)
            raw_list = await self._redis.lrange(key, -limit, -1)
            return [json.loads(raw) for raw in raw_list]
        except Exception as exc:
            logger.debug("Redis get_audit_entries failed: %s", exc)
            return []

    async def shutdown(self) -> None:
        """Close Redis connection."""
        if self._redis:
            try:
                await self._redis.close()
            except Exception:
                pass
        self._ready = False
