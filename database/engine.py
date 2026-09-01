"""
Database Engine — Thin wrapper around OptimizedEngine.

Re-exports Base, engine, session factory, and helpers so existing imports
(e.g. ``from database.engine import Base``) continue to work.
"""

from database.optimized_engine import (
    Base,
    engine,
    async_session_factory,
    get_db,
    init_db,
    close_db,
)

__all__ = [
    "Base",
    "engine",
    "async_session_factory",
    "get_db",
    "init_db",
    "close_db",
]
