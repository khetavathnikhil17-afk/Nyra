"""
Streaming Responses — SSE and HTTP streaming.

Provides Server-Sent Events producer, streaming response builder,
and chunked transfer support.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
import uuid
from typing import Any, AsyncIterator, Callable, Optional

from performance.interfaces import SSEEvent, StreamingProtocol

logger = logging.getLogger("nyra.performance.streaming")


class SSEProducer:
    """Server-Sent Events producer with client management."""

    def __init__(self) -> None:
        self._clients: dict[str, asyncio.Queue[SSEEvent | None]] = {}
        self._client_metadata: dict[str, dict[str, Any]] = {}

    async def publish(self, event: SSEEvent) -> None:
        dead_clients = []
        for client_id, queue in self._clients.items():
            try:
                queue.put_nowait(event)
            except asyncio.QueueFull:
                dead_clients.append(client_id)
        for cid in dead_clients:
            await self.unsubscribe(cid)

    async def subscribe(self, client_id: str | None = None) -> tuple[str, asyncio.Queue[SSEEvent | None]]:
        cid = client_id or str(uuid.uuid4())
        queue: asyncio.Queue[SSEEvent | None] = asyncio.Queue(maxsize=100)
        self._clients[cid] = queue
        self._client_metadata[cid] = {
            "connected_at": time.time(),
            "events_sent": 0,
        }
        logger.debug("SSE client subscribed: %s", cid)
        return cid, queue

    async def unsubscribe(self, client_id: str) -> None:
        queue = self._clients.pop(client_id, None)
        self._client_metadata.pop(client_id, None)
        if queue:
            try:
                queue.put_nowait(None)
            except asyncio.QueueFull:
                pass
        logger.debug("SSE client unsubscribed: %s", client_id)

    async def get_active_clients(self) -> int:
        return len(self._clients)

    def get_client_count(self) -> int:
        return len(self._clients)

    def get_metadata(self, client_id: str) -> dict[str, Any] | None:
        return self._client_metadata.get(client_id)


class StreamingResponseBuilder:
    """Build streaming HTTP responses."""

    @staticmethod
    async def sse_stream(
        queue: asyncio.Queue[SSEEvent | None],
    ) -> AsyncIterator[str]:
        while True:
            event = await queue.get()
            if event is None:
                break
            yield _format_sse(event)

    @staticmethod
    async def chunked_stream(
        data_iterator: AsyncIterator[bytes],
        chunk_size: int = 8192,
    ) -> AsyncIterator[bytes]:
        buffer = b""
        async for chunk in data_iterator:
            buffer += chunk
            while len(buffer) >= chunk_size:
                yield buffer[:chunk_size]
                buffer = buffer[chunk_size:]
        if buffer:
            yield buffer

    @staticmethod
    async def json_stream(
        items: AsyncIterator[Any],
    ) -> AsyncIterator[str]:
        async for item in items:
            data = json.dumps(item, default=str)
            yield f"data: {data}\n\n"

    @staticmethod
    async def line_stream(
        lines: AsyncIterator[str],
        delimiter: str = "\n",
    ) -> AsyncIterator[str]:
        async for line in lines:
            yield f"{line}{delimiter}"


class StreamingManager:
    """Orchestrates streaming across protocols."""

    def __init__(self) -> None:
        self._sse = SSEProducer()
        self._builder = StreamingResponseBuilder()

    @property
    def sse(self) -> SSEProducer:
        return self._sse

    @property
    def builder(self) -> StreamingResponseBuilder:
        return self._builder

    async def broadcast(self, event: SSEEvent) -> None:
        await self._sse.publish(event)

    async def broadcast_json(self, data: dict[str, Any], event: str = "message") -> None:
        await self._sse.publish(SSEEvent(event=event, data=json.dumps(data, default=str)))

    async def get_stats(self) -> dict[str, Any]:
        return {
            "active_sse_clients": await self._sse.get_active_clients(),
        }

    async def shutdown(self) -> None:
        for client_id in list(self._sse._clients.keys()):
            await self._sse.unsubscribe(client_id)


def _format_sse(event: SSEEvent) -> str:
    parts = []
    if event.event:
        parts.append(f"event: {event.event}")
    if event.id:
        parts.append(f"id: {event.id}")
    if event.retry is not None:
        parts.append(f"retry: {event.retry}")
    for line in event.data.split("\n"):
        parts.append(f"data: {line}")
    parts.append("")
    parts.append("")
    return "\n".join(parts)
