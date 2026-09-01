"""
Security Framework — Rate Limiter.

IP-based and API-based rate limiting with brute force protection.
Supports Redis-backed counters for persistence across restarts.
"""

from __future__ import annotations

import logging
import time
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from .interfaces import BruteForceConfig, RateLimitResult, RateLimitRule

logger = logging.getLogger("nyra.security.rate_limiter")


class RateLimiter:
    """IP and API rate limiting with brute force protection and optional Redis persistence."""

    def __init__(
        self,
        *,
        default_rate_limit: int = 100,
        default_window_seconds: int = 60,
        brute_force_config: Optional[BruteForceConfig] = None,
        redis_store=None,
    ) -> None:
        self._default_limit = default_rate_limit
        self._default_window = default_window_seconds
        self._brute_force = brute_force_config or BruteForceConfig()
        self._redis_store = redis_store

        # In-memory fallback
        self._request_counts: Dict[str, List[float]] = defaultdict(list)
        self._block_until: Dict[str, float] = {}
        self._rules: Dict[str, RateLimitRule] = {}
        self._login_attempts: Dict[str, List[float]] = defaultdict(list)

    def add_rule(self, rule: RateLimitRule) -> None:
        self._rules[rule.name] = rule

    def _get_key(self, identifier: str, scope: str = "ip") -> str:
        return f"{scope}:{identifier}"

    async def check_rate_limit(
        self,
        identifier: str,
        scope: str = "ip",
        rule_name: Optional[str] = None,
    ) -> RateLimitResult:
        now = time.time()
        if rule_name and rule_name in self._rules:
            rule = self._rules[rule_name]
            max_requests = rule.max_requests
            window = rule.window_seconds
        else:
            max_requests = self._default_limit
            window = self._default_window

        key = self._get_key(identifier, scope)

        # Check brute force block (Redis first)
        if self._redis_store and self._redis_store.is_available:
            blocked = await self._redis_store.is_brute_force_blocked(f"brute:{key}")
            if blocked:
                return RateLimitResult(
                    allowed=False,
                    limit=max_requests,
                    remaining=0,
                    retry_after_ms=60000,
                    reason="Temporarily blocked",
                )

        block_until = self._block_until.get(key, 0)
        if now < block_until:
            retry_ms = int((block_until - now) * 1000)
            return RateLimitResult(
                allowed=False,
                limit=max_requests,
                remaining=0,
                reset_at=datetime.fromtimestamp(block_until, tz=timezone.utc),
                retry_after_ms=retry_ms,
                reason="Temporarily blocked",
            )

        # Try Redis counter first
        if self._redis_store and self._redis_store.is_available:
            count = await self._redis_store.increment_rate_limit(key, window)
            if count > 0:
                if count >= max_requests:
                    return RateLimitResult(
                        allowed=False,
                        limit=max_requests,
                        remaining=0,
                        reset_at=datetime.fromtimestamp(now + window, tz=timezone.utc),
                        retry_after_ms=int(window * 1000),
                        reason="Rate limit exceeded",
                    )
                return RateLimitResult(
                    allowed=True,
                    limit=max_requests,
                    remaining=max_requests - count,
                    reset_at=datetime.fromtimestamp(now + window, tz=timezone.utc),
                )

        # Fallback to in-memory
        timestamps = self._request_counts[key]
        cutoff = now - window
        self._request_counts[key] = [t for t in timestamps if t > cutoff]
        count = len(self._request_counts[key])
        if count >= max_requests:
            reset_at = datetime.fromtimestamp(now + window, tz=timezone.utc)
            return RateLimitResult(
                allowed=False,
                limit=max_requests,
                remaining=0,
                reset_at=reset_at,
                retry_after_ms=int(window * 1000),
                reason="Rate limit exceeded",
            )
        self._request_counts[key].append(now)
        return RateLimitResult(
            allowed=True,
            limit=max_requests,
            remaining=max_requests - count - 1,
            reset_at=datetime.fromtimestamp(now + window, tz=timezone.utc),
        )

    async def record_failed_login(
        self, identifier: str, ip_address: str = ""
    ) -> RateLimitResult:
        now = time.time()
        window = self._brute_force.window_seconds

        # Try Redis first
        if self._redis_store and self._redis_store.is_available:
            count = await self._redis_store.record_login_attempt(identifier, window)
            if count >= self._brute_force.max_attempts:
                lockout_seconds = self._brute_force.lockout_seconds
                await self._redis_store.set_brute_force_block(
                    f"brute:{identifier}", lockout_seconds
                )
                if ip_address:
                    await self._redis_store.set_brute_force_block(
                        f"brute:{ip_address}", lockout_seconds
                    )
                logger.warning(
                    "Brute force detected (Redis): %s (%d attempts), locked out for %ds",
                    identifier, count, lockout_seconds,
                )
                return RateLimitResult(
                    allowed=False,
                    limit=self._brute_force.max_attempts,
                    remaining=0,
                    reset_at=datetime.fromtimestamp(now + lockout_seconds, tz=timezone.utc),
                    retry_after_ms=lockout_seconds * 1000,
                    reason="Account locked due to too many failed attempts",
                )
            return RateLimitResult(
                allowed=True,
                limit=self._brute_force.max_attempts,
                remaining=max(0, self._brute_force.max_attempts - count),
            )

        # Fallback to in-memory
        self._login_attempts[identifier].append(now)
        cutoff = now - window
        self._login_attempts[identifier] = [
            t for t in self._login_attempts[identifier] if t > cutoff
        ]
        attempts = len(self._login_attempts[identifier])
        if attempts >= self._brute_force.max_attempts:
            lockout_until = now + self._brute_force.lockout_seconds
            self._block_until[f"brute:{identifier}"] = lockout_until
            if ip_address:
                self._block_until[f"brute:{ip_address}"] = lockout_until
            logger.warning(
                "Brute force detected: %s (%d attempts), locked out for %ds",
                identifier, attempts, self._brute_force.lockout_seconds,
            )
            return RateLimitResult(
                allowed=False,
                limit=self._brute_force.max_attempts,
                remaining=0,
                reset_at=datetime.fromtimestamp(lockout_until, tz=timezone.utc),
                retry_after_ms=self._brute_force.lockout_seconds * 1000,
                reason="Account locked due to too many failed attempts",
            )
        return RateLimitResult(
            allowed=True,
            limit=self._brute_force.max_attempts,
            remaining=self._brute_force.max_attempts - attempts,
        )

    async def record_successful_login(self, identifier: str) -> None:
        self._login_attempts.pop(identifier, None)
        if self._redis_store and self._redis_store.is_available:
            await self._redis_store.clear_login_attempts(identifier)

    async def check_brute_force(self, identifier: str) -> RateLimitResult:
        now = time.time()

        if self._redis_store and self._redis_store.is_available:
            blocked = await self._redis_store.is_brute_force_blocked(f"brute:{identifier}")
            if blocked:
                return RateLimitResult(
                    allowed=False,
                    limit=self._brute_force.max_attempts,
                    remaining=0,
                    retry_after_ms=self._brute_force.lockout_seconds * 1000,
                    reason="Account temporarily locked",
                )
            return RateLimitResult(
                allowed=True,
                limit=self._brute_force.max_attempts,
                remaining=self._brute_force.max_attempts,
            )

        block_until = self._block_until.get(f"brute:{identifier}", 0)
        if now < block_until:
            retry_ms = int((block_until - now) * 1000)
            return RateLimitResult(
                allowed=False,
                limit=self._brute_force.max_attempts,
                remaining=0,
                reset_at=datetime.fromtimestamp(block_until, tz=timezone.utc),
                retry_after_ms=retry_ms,
                reason="Account temporarily locked",
            )
        return RateLimitResult(
            allowed=True,
            limit=self._brute_force.max_attempts,
            remaining=self._brute_force.max_attempts,
        )

    async def check_api_limit(
        self,
        api_key: str,
        limit: int = 1000,
        window_seconds: int = 3600,
    ) -> RateLimitResult:
        return await self.check_rate_limit(
            api_key, scope="api", rule_name=None,
        )

    async def cleanup(self) -> int:
        now = time.time()
        cleaned = 0
        expired_blocks = [k for k, v in self._block_until.items() if v < now]
        for k in expired_blocks:
            del self._block_until[k]
            cleaned += 1
        for key in list(self._request_counts.keys()):
            self._request_counts[key] = [
                t for t in self._request_counts[key] if t > now - self._default_window
            ]
            if not self._request_counts[key]:
                del self._request_counts[key]
                cleaned += 1
        return cleaned

    def get_stats(self) -> Dict[str, Any]:
        return {
            "active_blocks": len(self._block_until),
            "tracked_identifiers": len(self._request_counts),
            "rules": list(self._rules.keys()),
            "brute_force_config": {
                "max_attempts": self._brute_force.max_attempts,
                "window_seconds": self._brute_force.window_seconds,
                "lockout_seconds": self._brute_force.lockout_seconds,
            },
            "redis_backed": self._redis_store is not None and self._redis_store.is_available,
        }
