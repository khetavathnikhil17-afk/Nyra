"""
Optimized Database Engine — Configurable pooling with production defaults.

Wraps SQLAlchemy with configurable pool settings, warmup, and stats.
"""

from __future__ import annotations

import logging
import time
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from config.settings import get_settings

logger = logging.getLogger("nyra.database.optimized_engine")


class Base(DeclarativeBase):
    pass


_settings = get_settings()
_is_sqlite = _settings.DATABASE_URL.startswith("sqlite")


def create_optimized_engine(
    database_url: str | None = None,
    *,
    pool_size: int | None = None,
    max_overflow: int | None = None,
    pool_timeout: int | None = None,
    pool_recycle: int | None = None,
    pool_pre_ping: bool = True,
) -> AsyncEngine:
    """Create an optimized async engine with configurable pool settings."""
    url = database_url or _settings.DATABASE_URL
    is_sqlite = url.startswith("sqlite")

    # Pool settings from env or defaults
    _pool_size = pool_size or (10 if is_sqlite else 20)
    _max_overflow = max_overflow or (5 if is_sqlite else 10)
    _pool_timeout = pool_timeout or 30
    _pool_recycle = pool_recycle or 1800

    connect_args: dict[str, Any] = {}
    if is_sqlite:
        connect_args["timeout"] = 30
        pool_kwargs = {}
    else:
        pool_kwargs = {
            "pool_size": _pool_size,
            "max_overflow": _max_overflow,
            "pool_timeout": _pool_timeout,
            "pool_recycle": _pool_recycle,
            "pool_pre_ping": pool_pre_ping,
        }

    engine = create_async_engine(
        url,
        echo=_settings.DEBUG,
        future=True,
        connect_args=connect_args,
        **pool_kwargs,
    )

    logger.info(
        "Engine created: sqlite=%s, pool_size=%s, max_overflow=%s",
        is_sqlite,
        _pool_size,
        _max_overflow,
    )
    return engine


# Create engine instances
engine = create_optimized_engine()

async_session_factory = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def get_db() -> AsyncSession:  # type: ignore[misc]
    async with async_session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def init_db() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def close_db() -> None:
    await engine.dispose()


async def warmup_pool(connections: int | None = None) -> int:
    """Warm up the connection pool."""
    if _is_sqlite:
        return 0

    target = connections or 20
    created = 0
    for _ in range(target):
        try:
            async with async_session_factory() as session:
                await session.execute(text("SELECT 1"))
                created += 1
        except Exception:
            break

    logger.info("Pool warmed up: %d/%d connections", created, target)
    return created


def get_pool_stats() -> dict[str, Any]:
    """Get connection pool statistics."""
    pool = engine.pool
    return {
        "pool_size": getattr(pool, "size", lambda: 0)(),
        "checked_in": getattr(pool, "checkedin", lambda: 0)(),
        "checked_out": getattr(pool, "checkedout", lambda: 0)(),
        "overflow": getattr(pool, "overflow", lambda: 0)(),
    }
