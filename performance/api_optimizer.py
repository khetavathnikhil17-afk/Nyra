"""
API Optimizer — Request/response optimization.

Provides ETag generation, conditional requests, request deduplication,
response batching, and rate limiting helpers.
"""

from __future__ import annotations

import hashlib
import json
import logging
import time
from collections import defaultdict
from typing import Any, Optional

logger = logging.getLogger("nyra.performance.api_optimizer")


class ETagManager:
    """ETag generation and conditional request handling."""

    def __init__(self) -> None:
        self._etag_cache: dict[str, tuple[str, float]] = {}

    def generate_etag(self, data: Any, key: str | None = None) -> str:
        try:
            raw = json.dumps(data, sort_keys=True, default=str).encode()
        except Exception:
            raw = str(data).encode()
        etag = f'"{hashlib.sha256(raw).hexdigest()[:32]}"'
        if key:
            self._etag_cache[key] = (etag, time.time())
        return etag

    def check_conditional(
        self,
        etag: str | None,
        if_none_match: str | None,
    ) -> bool:
        """Returns True if resource has NOT changed (304 response)."""
        if etag and if_none_match:
            return etag == if_none_match
        return False

    def get_cached_etag(self, key: str) -> str | None:
        entry = self._etag_cache.get(key)
        if entry:
            return entry[0]
        return None

    def invalidate(self, key: str) -> None:
        self._etag_cache.pop(key, None)

    def clear(self) -> None:
        self._etag_cache.clear()


class RequestDeduplicator:
    """Detect and deduplicate identical in-flight requests."""

    def __init__(self, window_seconds: float = 5.0) -> None:
        self._window = window_seconds
        self._in_flight: dict[str, tuple[float, asyncio.Task[Any]]] = {}
        self._dedup_count = 0

    def _make_key(self, method: str, path: str, body: Any = None) -> str:
        parts = [method.upper(), path]
        if body:
            try:
                parts.append(json.dumps(body, sort_keys=True, default=str))
            except Exception:
                parts.append(str(body))
        return hashlib.sha256("|".join(parts).encode()).hexdigest()

    async def get_or_create(
        self,
        method: str,
        path: str,
        factory,
        body: Any = None,
    ) -> Any:
        key = self._make_key(method, path, body)
        now = time.time()

        if key in self._in_flight:
            created, task = self._in_flight[key]
            if now - created < self._window and not task.done():
                self._dedup_count += 1
                return await task

        task = asyncio.ensure_future(factory())
        self._in_flight[key] = (now, task)
        try:
            result = await task
            return result
        finally:
            self._in_flight.pop(key, None)

    @property
    def dedup_count(self) -> int:
        return self._dedup_count


class ResponseBatcher:
    """Batch multiple small responses into a single response."""

    def __init__(self, max_batch_size: int = 10, flush_interval_ms: float = 50.0) -> None:
        self._max_batch_size = max_batch_size
        self._flush_interval = flush_interval_ms / 1000.0
        self._batches: dict[str, list[Any]] = defaultdict(list)
        self._batch_stats = {"total_batched": 0, "total_batches": 0}

    def add_to_batch(self, batch_key: str, item: Any) -> list[Any] | None:
        self._batches[batch_key].append(item)
        self._batch_stats["total_batched"] += 1
        if len(self._batches[batch_key]) >= self._max_batch_size:
            batch = self._batches.pop(batch_key)
            self._batch_stats["total_batches"] += 1
            return batch
        return None

    def flush_batch(self, batch_key: str) -> list[Any] | None:
        batch = self._batches.pop(batch_key, None)
        if batch:
            self._batch_stats["total_batches"] += 1
            return batch
        return None

    def get_stats(self) -> dict[str, Any]:
        return {
            **self._batch_stats,
            "pending_batches": len(self._batches),
            "pending_items": sum(len(b) for b in self._batches.values()),
        }


class APIOptimizer:
    """Central API optimization coordinator."""

    def __init__(self) -> None:
        self.etag = ETagManager()
        self.deduplicator = RequestDeduplicator()
        self.batcher = ResponseBatcher()

    def get_stats(self) -> dict[str, Any]:
        return {
            "etag_cache_size": len(self.etag._etag_cache),
            "dedup_count": self.deduplicator.dedup_count,
            "batcher": self.batcher.get_stats(),
        }


import asyncio
