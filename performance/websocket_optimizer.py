"""
WebSocket Optimization — Connection management and message buffering.

Room-based routing, heartbeat, message coalescing,
and connection lifecycle management.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from collections import defaultdict
from typing import Any, Callable, Coroutine, Optional

logger = logging.getLogger("nyra.performance.websocket")


class WebSocketConnection:
    """Managed WebSocket connection with metadata."""

    def __init__(
        self,
        conn_id: str,
        websocket: Any,
        *,
        user_id: str | None = None,
        rooms: list[str] | None = None,
    ) -> None:
        self.conn_id = conn_id
        self.websocket = websocket
        self.user_id = user_id
        self.rooms = set(rooms or [])
        self.connected_at = time.time()
        self.last_activity = time.time()
        self.messages_sent = 0
        self.messages_received = 0
        self.bytes_sent = 0
        self.bytes_received = 0
        self._message_buffer: list[dict[str, Any]] = []
        self._buffer_max = 50

    async def send(self, message: dict[str, Any]) -> bool:
        try:
            data = json.dumps(message, default=str)
            await self.websocket.send_text(data)
            self.messages_sent += 1
            self.bytes_sent += len(data)
            self.last_activity = time.time()
            return True
        except Exception:
            return False

    async def send_raw(self, text: str) -> bool:
        try:
            await self.websocket.send_text(text)
            self.messages_sent += 1
            self.bytes_sent += len(text)
            self.last_activity = time.time()
            return True
        except Exception:
            return False

    def buffer_message(self, message: dict[str, Any]) -> None:
        self._message_buffer.append(message)
        if len(self._message_buffer) > self._buffer_max:
            self._message_buffer = self._message_buffer[-self._buffer_max:]

    def get_buffered_messages(self) -> list[dict[str, Any]]:
        messages = self._message_buffer.copy()
        self._message_buffer.clear()
        return messages

    def is_stale(self, timeout: float = 300.0) -> bool:
        return (time.time() - self.last_activity) > timeout

    def to_dict(self) -> dict[str, Any]:
        return {
            "conn_id": self.conn_id,
            "user_id": self.user_id,
            "rooms": list(self.rooms),
            "connected_at": self.connected_at,
            "messages_sent": self.messages_sent,
            "messages_received": self.messages_received,
            "bytes_sent": self.bytes_sent,
        }


class WebSocketRoom:
    """Room for grouping connections."""

    def __init__(self, room_id: str) -> None:
        self.room_id = room_id
        self.connections: dict[str, WebSocketConnection] = {}
        self.created_at = time.time()
        self.messages_broadcast = 0

    async def broadcast(self, message: dict[str, Any], exclude: str | None = None) -> int:
        sent = 0
        dead = []
        for conn_id, conn in self.connections.items():
            if conn_id == exclude:
                continue
            if await conn.send(message):
                sent += 1
            else:
                dead.append(conn_id)
        for cid in dead:
            self.connections.pop(cid, None)
        self.messages_broadcast += 1
        return sent

    def add_connection(self, conn: WebSocketConnection) -> None:
        self.connections[conn.conn_id] = conn
        conn.rooms.add(self.room_id)

    def remove_connection(self, conn_id: str) -> None:
        conn = self.connections.pop(conn_id, None)
        if conn:
            conn.rooms.discard(self.room_id)

    @property
    def member_count(self) -> int:
        return len(self.connections)


class WebSocketManager:
    """Central WebSocket connection and room manager."""

    def __init__(
        self,
        *,
        heartbeat_interval: float = 30.0,
        stale_timeout: float = 300.0,
    ) -> None:
        self._connections: dict[str, WebSocketConnection] = {}
        self._rooms: dict[str, WebSocketRoom] = {}
        self._heartbeat_interval = heartbeat_interval
        self._stale_timeout = stale_timeout
        self._heartbeat_task: asyncio.Task[None] | None = None
        self._running = False
        self._message_handlers: dict[str, Callable[..., Coroutine[Any, Any, Any]]] = {}
        self._total_messages = 0
        self._total_connections = 0

    def register_handler(self, message_type: str, handler: Callable[..., Coroutine[Any, Any, Any]]) -> None:
        self._message_handlers[message_type] = handler

    async def connect(
        self,
        websocket: Any,
        *,
        user_id: str | None = None,
        rooms: list[str] | None = None,
    ) -> WebSocketConnection:
        import uuid
        conn_id = str(uuid.uuid4())
        conn = WebSocketConnection(
            conn_id=conn_id,
            websocket=websocket,
            user_id=user_id,
            rooms=rooms,
        )
        self._connections[conn_id] = conn
        self._total_connections += 1

        for room_id in (rooms or []):
            await self.join_room(conn_id, room_id)

        await websocket.accept()
        logger.debug("WebSocket connected: %s (user=%s)", conn_id, user_id)
        return conn

    async def disconnect(self, conn_id: str) -> None:
        conn = self._connections.pop(conn_id, None)
        if conn:
            for room_id in list(conn.rooms):
                self.leave_room(conn_id, room_id)
            try:
                await conn.websocket.close()
            except Exception:
                pass
            logger.debug("WebSocket disconnected: %s", conn_id)

    async def join_room(self, conn_id: str, room_id: str) -> None:
        conn = self._connections.get(conn_id)
        if not conn:
            return
        if room_id not in self._rooms:
            self._rooms[room_id] = WebSocketRoom(room_id)
        self._rooms[room_id].add_connection(conn)

    def leave_room(self, conn_id: str, room_id: str) -> None:
        room = self._rooms.get(room_id)
        if room:
            room.remove_connection(conn_id)
            if room.member_count == 0:
                del self._rooms[room_id]

    async def send_to(self, conn_id: str, message: dict[str, Any]) -> bool:
        conn = self._connections.get(conn_id)
        if conn:
            return await conn.send(message)
        return False

    async def send_to_user(self, user_id: str, message: dict[str, Any]) -> int:
        sent = 0
        for conn in self._connections.values():
            if conn.user_id == user_id:
                if await conn.send(message):
                    sent += 1
        return sent

    async def broadcast_room(self, room_id: str, message: dict[str, Any], exclude: str | None = None) -> int:
        room = self._rooms.get(room_id)
        if room:
            return await room.broadcast(message, exclude=exclude)
        return 0

    async def broadcast_all(self, message: dict[str, Any]) -> int:
        sent = 0
        for conn in list(self._connections.values()):
            if await conn.send(message):
                sent += 1
        return sent

    async def handle_message(self, conn_id: str, raw_data: str) -> dict[str, Any] | None:
        conn = self._connections.get(conn_id)
        if not conn:
            return None
        conn.messages_received += 1
        conn.bytes_received += len(raw_data)
        conn.last_activity = time.time()
        self._total_messages += 1

        try:
            data = json.loads(raw_data)
        except json.JSONDecodeError:
            return {"error": "Invalid JSON"}

        msg_type = data.get("type", "")
        handler = self._message_handlers.get(msg_type)
        if handler:
            try:
                return await handler(conn, data)
            except Exception as exc:
                logger.error("Handler error for %s: %s", msg_type, exc)
                return {"error": str(exc)}
        return {"error": f"Unknown message type: {msg_type}"}

    async def start_heartbeat(self) -> None:
        self._running = True
        self._heartbeat_task = asyncio.create_task(self._heartbeat_loop())

    async def stop_heartbeat(self) -> None:
        self._running = False
        if self._heartbeat_task:
            self._heartbeat_task.cancel()

    async def _heartbeat_loop(self) -> None:
        while self._running:
            try:
                await asyncio.sleep(self._heartbeat_interval)
                stale = [
                    cid for cid, c in self._connections.items()
                    if c.is_stale(self._stale_timeout)
                ]
                for cid in stale:
                    await self.disconnect(cid)
                if stale:
                    logger.info("Cleaned %d stale connections", len(stale))
            except asyncio.CancelledError:
                break
            except Exception as exc:
                logger.error("Heartbeat error: %s", exc)

    async def flush_buffers(self) -> int:
        flushed = 0
        for conn in self._connections.values():
            messages = conn.get_buffered_messages()
            for msg in messages:
                if await conn.send(msg):
                    flushed += 1
        return flushed

    def get_stats(self) -> dict[str, Any]:
        return {
            "total_connections": len(self._connections),
            "total_rooms": len(self._rooms),
            "total_messages": self._total_messages,
            "total_connections_served": self._total_connections,
            "rooms": {
                rid: room.member_count
                for rid, room in self._rooms.items()
            },
        }

    async def shutdown(self) -> None:
        await self.stop_heartbeat()
        for conn_id in list(self._connections.keys()):
            await self.disconnect(conn_id)
