"""
Database Optimizer — Query analysis, indexing, slow query detection.

Provides query plan analysis, index suggestions, and slow query logging.
"""

from __future__ import annotations

import logging
import time
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from performance.interfaces import QueryPlan

logger = logging.getLogger("nyra.performance.db_optimizer")


@dataclass
class SlowQuery:
    query: str
    duration_ms: float
    timestamp: float
    params: dict[str, Any] = field(default_factory=dict)


class DatabaseOptimizer:
    """Query optimization, slow query detection, and indexing."""

    def __init__(
        self,
        *,
        slow_query_threshold_ms: float = 200.0,
        max_slow_queries: int = 1000,
        enable_query_logging: bool = False,
    ) -> None:
        self._slow_query_threshold = slow_query_threshold_ms
        self._max_slow_queries = max_slow_queries
        self._enable_query_logging = enable_query_logging
        self._slow_queries: list[SlowQuery] = []
        self._query_stats: dict[str, dict[str, Any]] = defaultdict(
            lambda: {"count": 0, "total_ms": 0.0, "max_ms": 0.0}
        )
        self._index_usage: dict[str, int] = defaultdict(int)

    async def analyze_query(
        self,
        session: AsyncSession,
        query: str,
    ) -> QueryPlan:
        plan = QueryPlan(query_text=query)
        try:
            result = await session.execute(text(f"EXPLAIN QUERY PLAN {query}"))
            rows = result.fetchall()
            for row in rows:
                detail = str(row) if row else ""
                if "USING INDEX" in detail.upper():
                    plan.uses_index = True
                if "SCAN" in detail.upper() and not plan.uses_index:
                    plan.suggested_indexes.append(detail)
        except Exception as exc:
            logger.debug("Query analysis failed: %s", exc)
        return plan

    async def get_missing_indexes(
        self,
        session: AsyncSession,
    ) -> list[dict[str, Any]]:
        missing = []
        try:
            result = await session.execute(
                text(
                    "SELECT name, sql FROM sqlite_master "
                    "WHERE type='table' AND name NOT LIKE 'sqlite_%'"
                )
            )
            tables = result.fetchall()
            for table in tables:
                table_name = table[0]
                create_sql = table[1] or ""
                if "FOREIGN KEY" in create_sql.upper():
                    fk_match = create_sql.upper().find("FOREIGN KEY")
                    if fk_match >= 0:
                        missing.append({
                            "table": table_name,
                            "type": "foreign_key_suggestion",
                            "detail": "Consider adding index on FK columns",
                        })
        except Exception as exc:
            logger.debug("Missing index analysis failed: %s", exc)
        return missing

    async def create_indexes(
        self,
        session: AsyncSession,
        indexes: list[dict[str, str]],
    ) -> list[str]:
        created = []
        for idx in indexes:
            name = idx.get("name", "")
            table = idx.get("table", "")
            columns = idx.get("columns", "")
            if not all([name, table, columns]):
                continue
            try:
                unique = "UNIQUE " if idx.get("unique", False) else ""
                sql = f"CREATE {unique}INDEX IF NOT EXISTS {name} ON {table} ({columns})"
                await session.execute(text(sql))
                created.append(name)
                logger.info("Created index: %s", name)
            except Exception as exc:
                logger.warning("Failed to create index %s: %s", name, exc)
        return created

    async def analyze_tables(
        self,
        session: AsyncSession,
    ) -> dict[str, Any]:
        analysis = {}
        try:
            result = await session.execute(
                text(
                    "SELECT name FROM sqlite_master "
                    "WHERE type='table' AND name NOT LIKE 'sqlite_%'"
                )
            )
            tables = result.fetchall()
            for (table_name,) in tables:
                count_result = await session.execute(
                    text(f"SELECT COUNT(*) FROM {table_name}")
                )
                row_count = count_result.scalar() or 0
                analysis[table_name] = {
                    "row_count": row_count,
                    "has_indexes": True,
                }
        except Exception as exc:
            logger.debug("Table analysis failed: %s", exc)
        return analysis

    def record_query(self, query: str, duration_ms: float, params: dict[str, Any] | None = None) -> None:
        normalized = _normalize_query(query)
        stats = self._query_stats[normalized]
        stats["count"] += 1
        stats["total_ms"] += duration_ms
        stats["max_ms"] = max(stats["max_ms"], duration_ms)

        if duration_ms > self._slow_query_threshold:
            sq = SlowQuery(
                query=query,
                duration_ms=duration_ms,
                timestamp=time.time(),
                params=params or {},
            )
            self._slow_queries.append(sq)
            if len(self._slow_queries) > self._max_slow_queries:
                self._slow_queries = self._slow_queries[-self._max_slow_queries:]
            logger.warning(
                "Slow query detected (%.1fms): %s",
                duration_ms,
                query[:200],
            )

    def get_slow_queries(self, limit: int = 50) -> list[SlowQuery]:
        return sorted(self._slow_queries, key=lambda q: q.duration_ms, reverse=True)[:limit]

    def get_query_stats(self) -> dict[str, Any]:
        top_by_count = sorted(
            self._query_stats.items(),
            key=lambda x: x[1]["count"],
            reverse=True,
        )[:20]
        top_by_time = sorted(
            self._query_stats.items(),
            key=lambda x: x[1]["total_ms"],
            reverse=True,
        )[:20]
        return {
            "total_unique_queries": len(self._query_stats),
            "slow_query_count": len(self._slow_queries),
            "top_by_count": [
                {"query": q, **s} for q, s in top_by_count
            ],
            "top_by_time": [
                {"query": q, **s} for q, s in top_by_time
            ],
        }

    def reset_stats(self) -> None:
        self._slow_queries.clear()
        self._query_stats.clear()
        self._index_usage.clear()


def _normalize_query(query: str) -> str:
    import re
    normalized = re.sub(r"'[^']*'", "?", query)
    normalized = re.sub(r"\b\d+\b", "?", normalized)
    normalized = re.sub(r"\s+", " ", normalized).strip()
    return normalized[:500]
