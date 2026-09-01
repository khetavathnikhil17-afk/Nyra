"""
Database Connection Pool — Async pooling with health checks.

Wraps SQLAlchemy's pool with monitoring, warmup, and stats.
"""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from performance.interfaces import ConnectionPoolStats, DatabasePoolStrategy

logger = logging.getLogger("nyra.performance.connection_pool")


class DatabaseConnectionPool:
    """Production-grade async database connection pool."""

    def __init__(
        self,
        database_url: str,
        *,
        pool_size: int = 20,
        max_overflow: int = 10,
        pool_timeout: int = 30,
        pool_recycle: int = 1800,
        pool_pre_ping: bool = True,
        strategy: DatabasePoolStrategy = DatabasePoolStrategy.QUEUE,
    ) -> None:
        self._database_url = database_url
        self._pool_size = pool_size
        self._max_overflow = max_overflow
        self._pool_timeout = pool_timeout
        self._pool_recycle = pool_recycle
        self._pool_pre_ping = pool_pre_ping
        self._strategy = strategy
        self._engine: AsyncEngine | None = None
        self._session_factory: async_sessionmaker[AsyncSession] | None = None
        self._stats = ConnectionPoolStats()
        self._acquire_times: list[float] = []
        self._created_at = time.time()

    async def initialize(self) -> None:
        connect_args = {}
        if "sqlite" in self._database_url:
            connect_args["timeout"] = 30

        self._engine = create_async_engine(
            self._database_url,
            pool_size=self._pool_size,
            max_overflow=self._max_overflow,
            pool_timeout=self._pool_timeout,
            pool_recycle=self._pool_recycle,
            pool_pre_ping=self._pool_pre_ping,
            echo=False,
            future=True,
            connect_args=connect_args,
        )
        self._session_factory = async_sessionmaker(
            self._engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )
        logger.info(
            "DB pool initialized: pool_size=%d, max_overflow=%d, strategy=%s",
            self._pool_size,
            self._max_overflow,
            self._strategy.name,
        )

    async def shutdown(self) -> None:
        if self._engine:
            await self._engine.dispose()
            self._engine = None
        logger.info("DB pool shut down")

    async def acquire_session(self) -> AsyncSession:
        if not self._session_factory:
            raise RuntimeError("Pool not initialized")
        start = time.monotonic()
        session = self._session_factory()
        elapsed = (time.monotonic() - start) * 1000
        self._acquire_times.append(elapsed)
        if len(self._acquire_times) > 1000:
            self._acquire_times = self._acquire_times[-500:]
        self._stats.active_connections += 1
        self._stats.total_connections_created += 1
        return session

    async def release_session(self, session: AsyncSession) -> None:
        try:
            await session.close()
        except Exception:
            pass
        self._stats.active_connections = max(0, self._stats.active_connections - 1)
        self._stats.idle_connections = max(
            0, self._pool_size - self._stats.active_connections
        )

    async def execute_with_session(self, func, *args, **kwargs) -> Any:
        session = await self.acquire_session()
        try:
            result = await func(session, *args, **kwargs)
            return result
        finally:
            await self.release_session(session)

    async def health_check(self) -> bool:
        if not self._engine:
            return False
        try:
            async with self._engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
            return True
        except Exception as exc:
            logger.warning("DB health check failed: %s", exc)
            return False

    async def warmup(self, connections: int | None = None) -> int:
        target = connections or self._pool_size
        created = 0
        for _ in range(target):
            try:
                session = await self.acquire_session()
                await session.execute(text("SELECT 1"))
                await self.release_session(session)
                created += 1
            except Exception:
                break
        logger.info("Pool warmed up: %d/%d connections", created, target)
        return created

    def get_stats(self) -> ConnectionPoolStats:
        if self._acquire_times:
            avg_wait = sum(self._acquire_times) / len(self._acquire_times)
            self._stats.total_wait_time_ms = avg_wait
        self._stats.pool_utilization = (
            self._stats.active_connections / self._pool_size
            if self._pool_size > 0
            else 0.0
        )
        return self._stats

    def get_acquire_latency_percentiles(self) -> dict[str, float]:
        if not self._acquire_times:
            return {}
        sorted_times = sorted(self._acquire_times)
        n = len(sorted_times)
        return {
            "p50": sorted_times[int(n * 0.5)],
            "p90": sorted_times[int(n * 0.9)],
            "p95": sorted_times[int(n * 0.95)],
            "p99": sorted_times[min(int(n * 0.99), n - 1)],
        }

    @property
    def engine(self) -> AsyncEngine | None:
        return self._engine

    @property
    def is_initialized(self) -> bool:
        return self._engine is not None
