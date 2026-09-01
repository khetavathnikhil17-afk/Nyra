"""
Agent Framework — State Machine.

Manages workflow state transitions with validation,
history tracking, and listener notifications.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple

from .interfaces import WorkflowState

logger = logging.getLogger("nyra.agent_framework.state_machine")


class InvalidTransition(Exception):
    """Raised when an invalid state transition is attempted."""
    pass


class WorkflowStateMachine:
    """Manages workflow state transitions with validation."""

    VALID_TRANSITIONS: Dict[WorkflowState, List[WorkflowState]] = {
        WorkflowState.IDLE: [
            WorkflowState.PLANNING,
            WorkflowState.CANCELLED,
        ],
        WorkflowState.PLANNING: [
            WorkflowState.WAITING_APPROVAL,
            WorkflowState.EXECUTING,
            WorkflowState.FAILED,
            WorkflowState.CANCELLED,
        ],
        WorkflowState.WAITING_APPROVAL: [
            WorkflowState.EXECUTING,
            WorkflowState.FAILED,
            WorkflowState.CANCELLED,
        ],
        WorkflowState.EXECUTING: [
            WorkflowState.WAITING_APPROVAL,
            WorkflowState.PAUSED,
            WorkflowState.COMPLETED,
            WorkflowState.FAILED,
            WorkflowState.CANCELLED,
        ],
        WorkflowState.PAUSED: [
            WorkflowState.EXECUTING,
            WorkflowState.CANCELLED,
        ],
        WorkflowState.COMPLETED: [],
        WorkflowState.FAILED: [
            WorkflowState.EXECUTING,
            WorkflowState.CANCELLED,
        ],
        WorkflowState.CANCELLED: [],
    }

    def __init__(self, workflow_id: str) -> None:
        self._workflow_id = workflow_id
        self._state = WorkflowState.IDLE
        self._history: List[Dict[str, Any]] = []
        self._listeners: List[Callable[..., Any]] = []

    @property
    def state(self) -> WorkflowState:
        return self._state

    @property
    def history(self) -> List[Dict[str, Any]]:
        return self._history[:]

    def add_listener(self, listener: Callable[..., Any]) -> None:
        self._listeners.append(listener)

    def can_transition(self, new_state: WorkflowState) -> bool:
        valid = self.VALID_TRANSITIONS.get(self._state, [])
        return new_state in valid

    async def transition(
        self,
        new_state: WorkflowState,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> bool:
        if not self.can_transition(new_state):
            logger.warning(
                "Invalid transition: %s -> %s for workflow %s",
                self._state.value, new_state.value, self._workflow_id,
            )
            raise InvalidTransition(
                f"Cannot transition from {self._state.value} to {new_state.value}"
            )
        old_state = self._state
        self._state = new_state
        entry = {
            "from": old_state.value,
            "to": new_state.value,
            "workflow_id": self._workflow_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "metadata": metadata or {},
        }
        self._history.append(entry)
        logger.info(
            "Workflow %s: %s -> %s",
            self._workflow_id, old_state.value, new_state.value,
        )
        await self._notify(old_state, new_state, metadata)
        return True

    async def _notify(
        self,
        old_state: WorkflowState,
        new_state: WorkflowState,
        metadata: Optional[Dict[str, Any]],
    ) -> None:
        for listener in self._listeners:
            try:
                import asyncio
                if asyncio.iscoroutinefunction(listener):
                    await listener(self._workflow_id, old_state, new_state, metadata)
                else:
                    listener(self._workflow_id, old_state, new_state, metadata)
            except Exception:
                pass

    def get_transition_history(
        self,
        from_state: Optional[WorkflowState] = None,
        to_state: Optional[WorkflowState] = None,
    ) -> List[Dict[str, Any]]:
        result = self._history
        if from_state:
            result = [h for h in result if h["from"] == from_state.value]
        if to_state:
            result = [h for h in result if h["to"] == to_state.value]
        return result

    def reset(self) -> None:
        self._state = WorkflowState.IDLE
        self._history.clear()

    def get_stats(self) -> Dict[str, Any]:
        transition_counts: Dict[str, int] = {}
        for h in self._history:
            key = f"{h['from']}->{h['to']}"
            transition_counts[key] = transition_counts.get(key, 0) + 1
        return {
            "workflow_id": self._workflow_id,
            "current_state": self._state.value,
            "total_transitions": len(self._history),
            "transition_counts": transition_counts,
        }
