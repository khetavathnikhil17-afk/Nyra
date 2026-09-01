"""
Agent Framework — Scheduler.

Manages task timing, delays, recurring executions, and
workflow scheduling.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

from .interfaces import ScheduledEntry

logger = logging.getLogger("nyra.agent_framework.scheduler")


class Scheduler:
    """Manages scheduled task execution."""

    def __init__(self) -> None:
        self._entries: Dict[str, ScheduledEntry] = {}
        self._active_timers: Dict[str, asyncio.TimerHandle] = {}
        self._callbacks: Dict[str, Callable[..., Any]] = {}
        self._running = False

    def register_callback(
        self, action: str, callback: Callable[..., Any]
    ) -> None:
        self._callbacks[action] = callback

    async def schedule(
        self,
        workflow_id: str,
        action: str,
        delay_seconds: float,
        task_id: Optional[str] = None,
        recurring: bool = False,
        interval_seconds: float = 0.0,
        max_occurrences: int = 1,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> ScheduledEntry:
        execute_at = datetime.now(timezone.utc)
        from datetime import timedelta
        execute_at = execute_at + timedelta(seconds=delay_seconds)
        entry = ScheduledEntry(
            workflow_id=workflow_id,
            task_id=task_id,
            action=action,
            delay_seconds=delay_seconds,
            recurring=recurring,
            interval_seconds=interval_seconds,
            max_occurrences=max_occurrences,
            execute_at=execute_at,
            metadata=metadata or {},
        )
        self._entries[entry.id] = entry
        logger.info(
            "Scheduled entry %s: action=%s, delay=%.1fs, recurring=%s",
            entry.id, action, delay_seconds, recurring,
        )
        return entry

    async def cancel(self, entry_id: str) -> bool:
        entry = self._entries.get(entry_id)
        if not entry:
            return False
        entry.cancelled = True
        timer = self._active_timers.pop(entry_id, None)
        if timer:
            timer.cancel()
        logger.info("Cancelled scheduled entry %s", entry_id)
        return True

    async def cancel_workflow(self, workflow_id: str) -> int:
        cancelled = 0
        for entry in self._entries.values():
            if entry.workflow_id == workflow_id and not entry.cancelled:
                entry.cancelled = True
                timer = self._active_timers.pop(entry.id, None)
                if timer:
                    timer.cancel()
                cancelled += 1
        return cancelled

    async def get_entries(
        self,
        workflow_id: Optional[str] = None,
        include_cancelled: bool = False,
    ) -> List[ScheduledEntry]:
        entries = list(self._entries.values())
        if workflow_id:
            entries = [e for e in entries if e.workflow_id == workflow_id]
        if not include_cancelled:
            entries = [e for e in entries if not e.cancelled]
        return entries

    async def get_entry(self, entry_id: str) -> Optional[ScheduledEntry]:
        return self._entries.get(entry_id)

    async def check_and_execute(self) -> List[ScheduledEntry]:
        executed: List[ScheduledEntry] = []
        for entry in list(self._entries.values()):
            if entry.should_execute:
                callback = self._callbacks.get(entry.action)
                if callback:
                    try:
                        import asyncio
                        if asyncio.iscoroutinefunction(callback):
                            await callback(entry)
                        else:
                            callback(entry)
                        entry.occurrence_count += 1
                        if entry.recurring and entry.occurrence_count < entry.max_occurrences:
                            from datetime import timedelta
                            entry.execute_at = datetime.now(timezone.utc) + timedelta(
                                seconds=entry.interval_seconds
                            )
                        executed.append(entry)
                        logger.info(
                            "Executed scheduled entry %s (action=%s, occurrence=%d/%d)",
                            entry.id, entry.action, entry.occurrence_count, entry.max_occurrences,
                        )
                    except Exception as exc:
                        logger.error(
                            "Failed to execute scheduled entry %s: %s", entry.id, exc
                        )
        return executed

    async def start_periodic_check(
        self,
        interval_seconds: float = 1.0,
    ) -> None:
        self._running = True
        while self._running:
            await self.check_and_execute()
            await asyncio.sleep(interval_seconds)

    def stop(self) -> None:
        self._running = False
        for timer in self._active_timers.values():
            timer.cancel()
        self._active_timers.clear()

    def get_stats(self) -> Dict[str, Any]:
        total = len(self._entries)
        active = sum(1 for e in self._entries.values() if not e.cancelled)
        recurring = sum(1 for e in self._entries.values() if e.recurring and not e.cancelled)
        return {
            "total_entries": total,
            "active_entries": active,
            "recurring_entries": recurring,
            "callbacks_registered": list(self._callbacks.keys()),
        }
