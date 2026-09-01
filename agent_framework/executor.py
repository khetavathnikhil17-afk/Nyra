"""
Agent Framework — Task Executor.

Executes tasks using the Skills Framework, Brain Orchestrator,
and Memory Intelligence layers. Routes tasks to the appropriate
backend based on task type.
"""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Any, Callable, Dict, List, Optional

from datetime import datetime, timezone

from .interfaces import (
    Task,
    TaskState,
    TaskType,
    WorkflowContext,
)

logger = logging.getLogger("nyra.agent_framework.executor")


class TaskExecutionError(Exception):
    """Raised when task execution fails."""
    pass


class TaskExecutor:
    """Executes tasks by routing to Skills, Brain, or Memory backends."""

    def __init__(
        self,
        *,
        brain_orchestrator: Optional[Any] = None,
        skill_registry: Optional[Any] = None,
        skill_executor: Optional[Any] = None,
        memory_store: Optional[Any] = None,
        custom_handlers: Optional[Dict[str, Callable[..., Any]]] = None,
    ) -> None:
        self._brain = brain_orchestrator
        self._skill_registry = skill_registry
        self._skill_executor = skill_executor
        self._memory_store = memory_store
        self._custom_handlers = custom_handlers or {}
        self._execution_log: List[Dict[str, Any]] = []

    async def execute_task(
        self,
        task: Task,
        context: WorkflowContext,
    ) -> Any:
        task.state = TaskState.EXECUTING
        task.started_at = datetime.now(timezone.utc)
        start = time.perf_counter()
        try:
            if task.task_type in (TaskType.WAIT, TaskType.CONDITIONAL):
                result = await self._execute_special(task, context)
            elif task.task_type == TaskType.BRAIN_PROCESS:
                result = await self._execute_brain(task, context)
            elif task.task_type == TaskType.SKILL_CALL:
                result = await self._execute_skill(task, context)
            elif task.task_type == TaskType.APPROVAL:
                result = await self._execute_approval(task, context)
            else:
                result = await self._execute_custom(task, context)
            elapsed = (time.perf_counter() - start) * 1000
            task.execution_time_ms = elapsed
            task.state = TaskState.COMPLETED
            task.result = result
            task.completed_at = datetime.now(timezone.utc)
            context.set_output(task.id, result)
            self._log_execution(task, context, True, elapsed)
            logger.info(
                "Task %s completed in %.1fms", task.id, elapsed,
            )
            return result
        except Exception as exc:
            elapsed = (time.perf_counter() - start) * 1000
            task.execution_time_ms = elapsed
            task.state = TaskState.FAILED
            task.error = str(exc)
            task.completed_at = datetime.now(timezone.utc)
            self._log_execution(task, context, False, elapsed, str(exc))
            logger.error("Task %s failed: %s", task.id, exc)
            raise TaskExecutionError(f"Task {task.id} failed: {exc}") from exc

    async def _execute_skill(
        self, task: Task, context: WorkflowContext
    ) -> Any:
        if not self._skill_registry or not self._skill_executor:
            raise TaskExecutionError("Skills framework not configured")
        skill_name = task.skill_name
        if not skill_name:
            skill_name = task.parameters.get("tool_name", task.title)
        skill = None
        if hasattr(self._skill_registry, "get_skill"):
            skill = self._skill_registry.get_skill(skill_name)
        if skill is None:
            raise TaskExecutionError(f"Skill '{skill_name}' not found in registry")
        from skills.context import SkillContext
        ctx = SkillContext(
            user_id=context.user_id,
            user_message=task.description,
            metadata={"workflow_id": context.workflow_id, "goal_id": context.goal_id},
        )
        params = {k: v for k, v in task.parameters.items() if k != "tool_name"}
        result = await self._skill_executor.execute(
            skill, params, ctx,
            timeout_ms=task.timeout_ms,
        )
        if not result.success:
            raise TaskExecutionError(
                f"Skill '{skill_name}' execution failed: {result.error}"
            )
        return result.data

    async def _execute_brain(
        self, task: Task, context: WorkflowContext
    ) -> Any:
        if not self._brain:
            raise TaskExecutionError("Brain orchestrator not configured")
        user_message = task.parameters.get("user_message", task.description)
        result = await self._brain.process(
            user_message=user_message,
            user_id=context.user_id,
            context_overrides={
                "workflow_id": context.workflow_id,
                "goal_id": context.goal_id,
                "task_id": task.id,
                **context.variables,
            },
        )
        if hasattr(result, "response"):
            return result.response.primary_text if hasattr(result.response, "primary_text") else str(result.response)
        return str(result)

    async def _execute_approval(
        self, task: Task, context: WorkflowContext
    ) -> Any:
        from .approval_manager import ApprovalManager
        approval_mgr = ApprovalManager()
        request = await approval_mgr.request_approval(
            user_id=context.user_id,
            action=task.parameters.get("action", task.title),
            description=task.description,
            task_id=task.id,
            workflow_id=context.workflow_id,
        )
        task.approval_id = request.id
        context.approvals_pending.append(request.id)
        task.state = TaskState.WAITING_APPROVAL
        return {"approval_id": request.id, "status": "pending"}

    async def _execute_special(
        self, task: Task, context: WorkflowContext
    ) -> Any:
        if task.task_type == TaskType.WAIT:
            delay = task.parameters.get("delay_ms", 1000)
            await asyncio.sleep(delay / 1000.0)
            return {"waited_ms": delay}
        if task.task_type == TaskType.CONDITIONAL:
            from .interfaces import Condition
            condition_data = task.parameters.get("condition")
            if condition_data and isinstance(condition_data, dict):
                cond = Condition(
                    field_name=condition_data.get("field", ""),
                    operator=condition_data.get("operator", "equals"),
                    value=condition_data.get("value"),
                )
                result = cond.evaluate(context.variables)
                return {"condition_met": result}
            return {"condition_met": True}
        return None

    async def _execute_custom(
        self, task: Task, context: WorkflowContext
    ) -> Any:
        handler = self._custom_handlers.get(task.task_type.value)
        if handler:
            import asyncio
            if asyncio.iscoroutinefunction(handler):
                return await handler(task, context)
            return handler(task, context)
        raise TaskExecutionError(
            f"No handler for task type: {task.task_type.value}"
        )

    def _log_execution(
        self,
        task: Task,
        context: WorkflowContext,
        success: bool,
        duration_ms: float,
        error: Optional[str] = None,
    ) -> None:
        self._execution_log.append({
            "task_id": task.id,
            "task_type": task.task_type.value,
            "workflow_id": context.workflow_id,
            "success": success,
            "duration_ms": duration_ms,
            "error": error,
            "timestamp": time.time(),
        })

    def get_execution_log(
        self,
        workflow_id: Optional[str] = None,
        limit: int = 100,
    ) -> List[Dict[str, Any]]:
        log = self._execution_log
        if workflow_id:
            log = [e for e in log if e["workflow_id"] == workflow_id]
        return log[-limit:]

    def get_stats(self) -> Dict[str, Any]:
        total = len(self._execution_log)
        success = sum(1 for e in self._execution_log if e["success"])
        return {
            "total_executions": total,
            "successful": success,
            "failed": total - success,
            "success_rate": success / max(1, total),
        }
