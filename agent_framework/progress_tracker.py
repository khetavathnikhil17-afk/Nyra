"""
Agent Framework — Progress Tracker.

Tracks workflow execution progress: current step, completed steps,
remaining tasks, execution time, and success rate.
"""

from __future__ import annotations

import logging
import time
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

from .interfaces import ProgressUpdate, TaskState, WorkflowState

logger = logging.getLogger("nyra.agent_framework.progress_tracker")


class ProgressTracker:
    """Tracks and reports workflow execution progress."""

    def __init__(self) -> None:
        self._updates: Dict[str, List[ProgressUpdate]] = {}
        self._start_times: Dict[str, float] = {}
        self._step_times: Dict[str, Dict[str, float]] = {}
        self._listeners: List[Callable[..., Any]] = []

    def add_listener(self, listener: Callable[..., Any]) -> None:
        self._listeners.append(listener)

    async def _notify(self, update: ProgressUpdate) -> None:
        for listener in self._listeners:
            try:
                import asyncio
                if asyncio.iscoroutinefunction(listener):
                    await listener(update)
                else:
                    listener(update)
            except Exception:
                pass

    def start_tracking(self, workflow_id: str) -> None:
        self._start_times[workflow_id] = time.perf_counter()
        self._step_times[workflow_id] = {}
        self._updates[workflow_id] = []
        logger.debug("Started tracking workflow %s", workflow_id)

    def record_step_start(self, workflow_id: str, step_id: str) -> None:
        step_times = self._step_times.setdefault(workflow_id, {})
        step_times[step_id] = time.perf_counter()

    def record_step_complete(self, workflow_id: str, step_id: str) -> float:
        step_times = self._step_times.setdefault(workflow_id, {})
        start = step_times.get(step_id)
        if start:
            elapsed = (time.perf_counter() - start) * 1000
            step_times[f"{step_id}_done"] = time.perf_counter()
            return elapsed
        return 0.0

    async def update_progress(
        self,
        workflow_id: str,
        current_step: int,
        total_steps: int,
        completed_steps: int,
        failed_steps: int = 0,
        skipped_steps: int = 0,
        state: WorkflowState = WorkflowState.EXECUTING,
        current_task_title: str = "",
    ) -> ProgressUpdate:
        start = self._start_times.get(workflow_id, time.perf_counter())
        execution_ms = (time.perf_counter() - start) * 1000
        success_rate = (
            completed_steps / max(1, completed_steps + failed_steps)
        )
        remaining = total_steps - completed_steps - failed_steps - skipped_steps
        avg_step_time = execution_ms / max(1, completed_steps)
        estimated_remaining = avg_step_time * remaining
        update = ProgressUpdate(
            workflow_id=workflow_id,
            current_step=current_step,
            total_steps=total_steps,
            completed_steps=completed_steps,
            failed_steps=failed_steps,
            skipped_steps=skipped_steps,
            execution_time_ms=execution_ms,
            estimated_remaining_ms=estimated_remaining,
            success_rate=success_rate,
            current_task_title=current_task_title,
            state=state,
        )
        updates = self._updates.setdefault(workflow_id, [])
        updates.append(update)
        await self._notify(update)
        return update

    def get_latest_update(self, workflow_id: str) -> Optional[ProgressUpdate]:
        updates = self._updates.get(workflow_id, [])
        return updates[-1] if updates else None

    def get_all_updates(self, workflow_id: str) -> List[ProgressUpdate]:
        return self._updates.get(workflow_id, [])[:]

    def get_elapsed_ms(self, workflow_id: str) -> float:
        start = self._start_times.get(workflow_id)
        if start:
            return (time.perf_counter() - start) * 1000
        return 0.0

    def get_step_elapsed_ms(self, workflow_id: str, step_id: str) -> float:
        step_times = self._step_times.get(workflow_id, {})
        start = step_times.get(step_id)
        done = step_times.get(f"{step_id}_done")
        if start:
            end = done or time.perf_counter()
            return (end - start) * 1000
        return 0.0

    def stop_tracking(self, workflow_id: str) -> Optional[ProgressUpdate]:
        return self.get_latest_update(workflow_id)

    def get_summary(self, workflow_id: str) -> Dict[str, Any]:
        updates = self._updates.get(workflow_id, [])
        if not updates:
            return {"workflow_id": workflow_id, "has_data": False}
        latest = updates[-1]
        return {
            "workflow_id": workflow_id,
            "has_data": True,
            "current_step": latest.current_step,
            "total_steps": latest.total_steps,
            "completed_steps": latest.completed_steps,
            "failed_steps": latest.failed_steps,
            "skipped_steps": latest.skipped_steps,
            "execution_time_ms": latest.execution_time_ms,
            "estimated_remaining_ms": latest.estimated_remaining_ms,
            "success_rate": latest.success_rate,
            "state": latest.state.value,
            "update_count": len(updates),
        }
