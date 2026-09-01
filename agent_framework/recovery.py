"""
Agent Framework — Recovery Manager.

Handles graceful recovery from tool failures, timeouts,
network failures, and partial completions.
"""

from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

from .interfaces import (
    RecoveryAction,
    RecoveryStrategy,
    Task,
    TaskState,
    WorkflowContext,
)

logger = logging.getLogger("nyra.agent_framework.recovery")


class RecoveryManager:
    """Manages failure recovery for tasks and workflows."""

    def __init__(
        self,
        *,
        default_max_retries: int = 3,
        default_base_delay_ms: float = 1000.0,
        default_backoff: float = 2.0,
    ) -> None:
        self._default_max_retries = default_max_retries
        self._default_base_delay_ms = default_base_delay_ms
        self._default_backoff = default_backoff
        self._recovery_history: List[RecoveryAction] = []
        self._fallback_handlers: Dict[str, Callable[..., Any]] = {}
        self._rollback_handlers: Dict[str, Callable[..., Any]] = {}

    def register_fallback(
        self, task_type: str, handler: Callable[..., Any]
    ) -> None:
        self._fallback_handlers[task_type] = handler

    def register_rollback(
        self, task_type: str, handler: Callable[..., Any]
    ) -> None:
        self._rollback_handlers[task_type] = handler

    async def handle_failure(
        self,
        task: Task,
        error: Exception,
        context: WorkflowContext,
        strategy: Optional[RecoveryStrategy] = None,
    ) -> RecoveryAction:
        if strategy is None:
            strategy = self._determine_strategy(task, error)
        action = RecoveryAction(
            task_id=task.id,
            strategy=strategy,
            description=f"Recovering from {type(error).__name__}: {error}",
            max_attempts=task.max_retries,
        )
        logger.info(
            "Recovery for task %s: strategy=%s (attempt %d/%d)",
            task.id, strategy.value, task.retry_count + 1, task.max_retries,
        )
        if strategy == RecoveryStrategy.RETRY:
            action = await self._handle_retry(task, action, error)
        elif strategy == RecoveryStrategy.SKIP:
            action = await self._handle_skip(task, action)
        elif strategy == RecoveryStrategy.FALLBACK:
            action = await self._handle_fallback(task, action, context)
        elif strategy == RecoveryStrategy.ROLLBACK:
            action = await self._handle_rollback(task, action, context)
        elif strategy == RecoveryStrategy.PAUSE_AND_NOTIFY:
            action = await self._handle_pause_notify(task, action, context)
        elif strategy == RecoveryStrategy.ABORT:
            action = await self._handle_abort(task, action)
        self._recovery_history.append(action)
        return action

    def _determine_strategy(self, task: Task, error: Exception) -> RecoveryStrategy:
        error_type = type(error).__name__
        if task.retry_count < task.max_retries:
            if "timeout" in error_type.lower() or "Timeout" in error_type:
                return RecoveryStrategy.RETRY
            if "connection" in error_type.lower() or "network" in error_type.lower():
                return RecoveryStrategy.RETRY
            return RecoveryStrategy.RETRY
        task_type_str = task.task_type.value if hasattr(task.task_type, "value") else str(task.task_type)
        if task_type_str in self._fallback_handlers:
            return RecoveryStrategy.FALLBACK
        if task_type_str in self._rollback_handlers:
            return RecoveryStrategy.ROLLBACK
        return RecoveryStrategy.PAUSE_AND_NOTIFY

    async def _handle_retry(
        self, task: Task, action: RecoveryAction, error: Exception
    ) -> RecoveryAction:
        action.attempt = task.retry_count + 1
        delay = self._compute_delay(action)
        action.delay_ms = delay
        action.executed = True
        logger.info(
            "Retrying task %s in %.0fms (attempt %d/%d)",
            task.id, delay, action.attempt, action.max_attempts,
        )
        await asyncio.sleep(delay / 1000.0)
        task.retry_count += 1
        task.state = TaskState.PENDING
        action.result = {"retried": True, "delay_ms": delay}
        return action

    async def _handle_skip(
        self, task: Task, action: RecoveryAction
    ) -> RecoveryAction:
        task.state = TaskState.SKIPPED
        task.error = f"Skipped due to: {action.description}"
        action.executed = True
        action.result = {"skipped": True}
        logger.info("Skipped task %s", task.id)
        return action

    async def _handle_fallback(
        self, task: Task, action: RecoveryAction, context: WorkflowContext
    ) -> RecoveryAction:
        task_type_str = task.task_type.value if hasattr(task.task_type, "value") else str(task.task_type)
        handler = self._fallback_handlers.get(task_type_str)
        if handler:
            try:
                import asyncio
                if asyncio.iscoroutinefunction(handler):
                    result = await handler(task, context)
                else:
                    result = handler(task, context)
                action.executed = True
                action.result = result
                task.state = TaskState.COMPLETED
                task.result = result
                logger.info("Fallback succeeded for task %s", task.id)
            except Exception as fallback_error:
                action.executed = False
                action.error = str(fallback_error)
                task.state = TaskState.FAILED
                logger.error("Fallback failed for task %s: %s", task.id, fallback_error)
        else:
            action.executed = False
            action.error = "No fallback handler registered"
            task.state = TaskState.FAILED
        return action

    async def _handle_rollback(
        self, task: Task, action: RecoveryAction, context: WorkflowContext
    ) -> RecoveryAction:
        task_type_str = task.task_type.value if hasattr(task.task_type, "value") else str(task.task_type)
        handler = self._rollback_handlers.get(task_type_str)
        if handler:
            try:
                import asyncio
                if asyncio.iscoroutinefunction(handler):
                    result = await handler(task, context)
                else:
                    result = handler(task, context)
                action.executed = True
                action.result = result
                logger.info("Rollback succeeded for task %s", task.id)
            except Exception as rb_error:
                action.executed = False
                action.error = str(rb_error)
                logger.error("Rollback failed for task %s: %s", task.id, rb_error)
        else:
            action.executed = False
            action.error = "No rollback handler registered"
        task.state = TaskState.FAILED
        return action

    async def _handle_pause_notify(
        self, task: Task, action: RecoveryAction, context: WorkflowContext
    ) -> RecoveryAction:
        task.state = TaskState.PAUSED
        action.executed = True
        action.result = {"paused": True, "reason": action.description}
        context.set_variable("pause_reason", action.description)
        context.set_variable("pause_task_id", task.id)
        logger.warning(
            "Paused workflow %s due to task %s failure: %s",
            context.workflow_id, task.id, action.description,
        )
        return action

    async def _handle_abort(
        self, task: Task, action: RecoveryAction
    ) -> RecoveryAction:
        task.state = TaskState.FAILED
        task.error = f"Aborted: {action.description}"
        action.executed = True
        action.result = {"aborted": True}
        logger.error("Aborted task %s: %s", task.id, action.description)
        return action

    def _compute_delay(self, action: RecoveryAction) -> float:
        delay = self._default_base_delay_ms * (
            self._default_backoff ** (action.attempt - 1)
        )
        return min(delay, 30000.0)

    def get_history(
        self, task_id: Optional[str] = None
    ) -> List[RecoveryAction]:
        if task_id:
            return [r for r in self._recovery_history if r.task_id == task_id]
        return self._recovery_history[:]

    async def attempt_recovery(
        self,
        task: Task,
        context: WorkflowContext,
    ) -> RecoveryAction:
        error_msg = task.error or "Unknown error"
        error = RuntimeError(error_msg)
        return await self.handle_failure(task, error, context)

    def get_stats(self) -> Dict[str, Any]:
        strategy_counts: Dict[str, int] = {}
        for r in self._recovery_history:
            strategy_counts[r.strategy.value] = strategy_counts.get(r.strategy.value, 0) + 1
        return {
            "total_recoveries": len(self._recovery_history),
            "by_strategy": strategy_counts,
            "fallback_handlers": list(self._fallback_handlers.keys()),
            "rollback_handlers": list(self._rollback_handlers.keys()),
        }
