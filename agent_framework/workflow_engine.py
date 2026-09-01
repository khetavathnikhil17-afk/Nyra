"""
Agent Framework — Workflow Engine.

Central coordinator for workflow execution. Manages the full lifecycle:
planning, execution, approval gating, progress tracking, and recovery.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

from .approval_manager import ApprovalManager
from .interfaces import (
    ApprovalRequest,
    ApprovalStatus,
    Goal,
    GoalPriority,
    GoalState,
    ProgressUpdate,
    RecoveryAction,
    RecoveryStrategy,
    Task,
    TaskState,
    TaskType,
    Workflow,
    WorkflowContext,
    WorkflowState,
    WorkflowStep,
)
from .planner import Planner
from .progress_tracker import ProgressTracker
from .recovery import RecoveryManager
from .state_machine import InvalidTransition, WorkflowStateMachine

logger = logging.getLogger("nyra.agent_framework.workflow_engine")


class WorkflowEngine:
    """Central coordinator for autonomous workflow execution.

    Integrates: goal management, task decomposition, planning,
    execution, approval gating, progress tracking, recovery,
    and state management.
    """

    def __init__(
        self,
        *,
        task_executor: Optional[Any] = None,
        brain_orchestrator: Optional[Any] = None,
        skill_registry: Optional[Any] = None,
        skill_executor: Optional[Any] = None,
        memory_store: Optional[Any] = None,
        approval_manager: Optional[ApprovalManager] = None,
        recovery_manager: Optional[RecoveryManager] = None,
        progress_tracker: Optional[ProgressTracker] = None,
        planner: Optional[Planner] = None,
    ) -> None:
        from .executor import TaskExecutor as TaskExecutorClass
        self._task_executor = task_executor or TaskExecutorClass(
            brain_orchestrator=brain_orchestrator,
            skill_registry=skill_registry,
            skill_executor=skill_executor,
            memory_store=memory_store,
        )
        self._approval_manager = approval_manager or ApprovalManager()
        self._recovery_manager = recovery_manager or RecoveryManager()
        self._progress_tracker = progress_tracker or ProgressTracker()
        self._planner = planner or Planner()
        self._workflows: Dict[str, Workflow] = {}
        self._state_machines: Dict[str, WorkflowStateMachine] = {}
        self._contexts: Dict[str, WorkflowContext] = {}
        self._goals: Dict[str, Goal] = {}
        self._tasks: Dict[str, Task] = {}
        self._listeners: List[Callable[..., Any]] = []

    @property
    def approval_manager(self) -> ApprovalManager:
        return self._approval_manager

    @property
    def recovery_manager(self) -> RecoveryManager:
        return self._recovery_manager

    @property
    def progress_tracker(self) -> ProgressTracker:
        return self._progress_tracker

    def add_listener(self, listener: Callable[..., Any]) -> None:
        self._listeners.append(listener)

    async def _notify(self, event: str, data: Any) -> None:
        for listener in self._listeners:
            try:
                if asyncio.iscoroutinefunction(listener):
                    await listener(event, data)
                else:
                    listener(event, data)
            except Exception:
                pass

    async def create_workflow(
        self,
        user_id: str,
        title: str,
        tasks: List[Task],
        description: str = "",
        goal_id: str = "",
        strategy: str = "sequential",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Workflow:
        goal = Goal(
            id=goal_id or f"goal_{title}",
            user_id=user_id,
            title=title,
            description=description,
        )
        self._goals[goal.id] = goal
        workflow = await self._planner.create_plan(
            goal, tasks, strategy, metadata,
        )
        workflow.user_id = user_id
        self._workflows[workflow.id] = workflow
        sm = WorkflowStateMachine(workflow.id)
        self._state_machines[workflow.id] = sm
        context = WorkflowContext(
            user_id=user_id,
            workflow_id=workflow.id,
            goal_id=goal.id,
            metadata=metadata or {},
        )
        self._contexts[workflow.id] = context
        for task in tasks:
            self._tasks[task.id] = task
        await self._notify("workflow_created", workflow)
        logger.info(
            "Created workflow %s: %d tasks (user=%s)",
            workflow.id, len(tasks), user_id,
        )
        return workflow

    async def execute_workflow(self, workflow_id: str) -> Workflow:
        workflow = self._workflows.get(workflow_id)
        if not workflow:
            raise ValueError(f"Workflow {workflow_id} not found")
        sm = self._state_machines.get(workflow_id)
        if not sm:
            raise ValueError(f"State machine for workflow {workflow_id} not found")
        context = self._contexts.get(workflow_id)
        if not context:
            raise ValueError(f"Context for workflow {workflow_id} not found")
        try:
            if sm.state == WorkflowState.IDLE:
                if sm.can_transition(WorkflowState.PLANNING):
                    await sm.transition(WorkflowState.PLANNING)
                if sm.can_transition(WorkflowState.EXECUTING):
                    await sm.transition(WorkflowState.EXECUTING)
            elif sm.can_transition(WorkflowState.EXECUTING):
                await sm.transition(WorkflowState.EXECUTING)
            workflow.state = WorkflowState.EXECUTING
            workflow.started_at = datetime.now(timezone.utc)
        except InvalidTransition:
            if workflow.state != WorkflowState.EXECUTING:
                raise
        self._progress_tracker.start_tracking(workflow_id)
        try:
            await self._execute_steps(workflow, sm, context)
            if sm.can_transition(WorkflowState.COMPLETED):
                await sm.transition(WorkflowState.COMPLETED)
                workflow.state = WorkflowState.COMPLETED
                workflow.completed_at = datetime.now(timezone.utc)
                workflow.error = None
        except Exception as exc:
            logger.error("Workflow %s failed: %s", workflow_id, exc)
            if sm.can_transition(WorkflowState.FAILED):
                await sm.transition(WorkflowState.FAILED, {"error": str(exc)})
                workflow.state = WorkflowState.FAILED
                workflow.error = str(exc)
                workflow.completed_at = datetime.now(timezone.utc)
        await self._notify("workflow_completed", workflow)
        return workflow

    async def _execute_steps(
        self,
        workflow: Workflow,
        sm: WorkflowStateMachine,
        context: WorkflowContext,
    ) -> None:
        steps = sorted(workflow.steps, key=lambda s: s.order)
        for i, step in enumerate(steps):
            if workflow.state == WorkflowState.CANCELLED:
                logger.info("Workflow %s cancelled, stopping execution", workflow.id)
                break
            if workflow.state == WorkflowState.PAUSED:
                logger.info("Workflow %s paused, waiting for resume", workflow.id)
                while workflow.state == WorkflowState.PAUSED:
                    await asyncio.sleep(0.1)
            workflow.current_step_index = i
            task = self._tasks.get(step.task_id)
            if not task:
                logger.warning("Task %s not found, skipping step", step.task_id)
                continue
            if step.condition and not step.condition.evaluate(context.variables):
                logger.debug("Step %s condition not met, skipping", step.id)
                task.state = TaskState.SKIPPED
                continue
            if task.approval_required:
                approved = await self._request_task_approval(task, workflow, context)
                if not approved:
                    task.state = TaskState.CANCELLED
                    task.error = "Approval denied"
                    continue
            self._progress_tracker.record_step_start(workflow.id, step.id)
            try:
                result = await self._task_executor.execute_task(task, context)
                elapsed = self._progress_tracker.record_step_complete(
                    workflow.id, step.id,
                )
                await self._progress_tracker.update_progress(
                    workflow_id=workflow.id,
                    current_step=i + 1,
                    total_steps=len(steps),
                    completed_steps=i + 1,
                    state=WorkflowState.EXECUTING,
                    current_task_title=task.title,
                )
            except Exception as exc:
                logger.warning("Task %s failed: %s", task.id, exc)
                recovery = await self._recovery_manager.handle_failure(
                    task, exc, context,
                )
                if recovery.strategy == RecoveryStrategy.RETRY and recovery.executed:
                    try:
                        result = await self._task_executor.execute_task(task, context)
                    except Exception as retry_exc:
                        task.state = TaskState.FAILED
                        task.error = str(retry_exc)
                elif recovery.strategy == RecoveryStrategy.PAUSE_AND_NOTIFY:
                    if sm.can_transition(WorkflowState.PAUSED):
                        await sm.transition(WorkflowState.PAUSED)
                        workflow.state = WorkflowState.PAUSED
                elif recovery.strategy in (RecoveryStrategy.ABORT, RecoveryStrategy.SKIP):
                    pass
            context.set_output(f"step_{step.id}", task.result)
        await self._progress_tracker.update_progress(
            workflow_id=workflow.id,
            current_step=len(steps),
            total_steps=len(steps),
            completed_steps=sum(
                1 for s in steps
                if self._tasks.get(s.task_id, Task()).state == TaskState.COMPLETED
            ),
            state=workflow.state,
        )

    async def _request_task_approval(
        self,
        task: Task,
        workflow: Workflow,
        context: WorkflowContext,
    ) -> bool:
        if sm := self._state_machines.get(workflow.id):
            if sm.can_transition(WorkflowState.WAITING_APPROVAL):
                await sm.transition(WorkflowState.WAITING_APPROVAL)
                workflow.state = WorkflowState.WAITING_APPROVAL
        request = await self._approval_manager.request_approval(
            user_id=context.user_id,
            action=task.parameters.get("action", task.title),
            description=task.description,
            task_id=task.id,
            workflow_id=workflow.id,
        )
        task.approval_id = request.id
        context.approvals_pending.append(request.id)
        if sm := self._state_machines.get(workflow.id):
            if sm.can_transition(WorkflowState.EXECUTING):
                await sm.transition(WorkflowState.EXECUTING)
                workflow.state = WorkflowState.EXECUTING
        return request.status == ApprovalStatus.APPROVED

    async def pause_workflow(self, workflow_id: str) -> bool:
        workflow = self._workflows.get(workflow_id)
        sm = self._state_machines.get(workflow_id)
        if not workflow or not sm:
            return False
        try:
            if sm.can_transition(WorkflowState.PAUSED):
                await sm.transition(WorkflowState.PAUSED)
                workflow.state = WorkflowState.PAUSED
                await self._notify("workflow_paused", workflow)
                return True
        except InvalidTransition:
            pass
        return False

    async def resume_workflow(self, workflow_id: str) -> bool:
        workflow = self._workflows.get(workflow_id)
        sm = self._state_machines.get(workflow_id)
        if not workflow or not sm:
            return False
        try:
            if sm.can_transition(WorkflowState.EXECUTING):
                await sm.transition(WorkflowState.EXECUTING)
                workflow.state = WorkflowState.EXECUTING
                await self._notify("workflow_resumed", workflow)
                return True
        except InvalidTransition:
            pass
        return False

    async def cancel_workflow(self, workflow_id: str) -> bool:
        workflow = self._workflows.get(workflow_id)
        sm = self._state_machines.get(workflow_id)
        if not workflow or not sm:
            return False
        try:
            if sm.can_transition(WorkflowState.CANCELLED):
                await sm.transition(WorkflowState.CANCELLED)
                workflow.state = WorkflowState.CANCELLED
                workflow.completed_at = datetime.now(timezone.utc)
                for step in workflow.steps:
                    task = self._tasks.get(step.task_id)
                    if task and not task.is_terminal:
                        task.state = TaskState.CANCELLED
                await self._notify("workflow_cancelled", workflow)
                return True
        except InvalidTransition:
            pass
        return False

    async def approve_task(self, request_id: str, message: Optional[str] = None) -> bool:
        request = await self._approval_manager.approve(request_id, message)
        return request.status == ApprovalStatus.APPROVED

    async def deny_task(self, request_id: str, message: Optional[str] = None) -> bool:
        request = await self._approval_manager.deny(request_id, message)
        return request.status == ApprovalStatus.DENIED

    async def get_workflow(self, workflow_id: str) -> Optional[Workflow]:
        return self._workflows.get(workflow_id)

    async def get_context(self, workflow_id: str) -> Optional[WorkflowContext]:
        return self._contexts.get(workflow_id)

    async def get_task(self, task_id: str) -> Optional[Task]:
        return self._tasks.get(task_id)

    async def get_user_workflows(
        self, user_id: str, state: Optional[WorkflowState] = None
    ) -> List[Workflow]:
        workflows = [w for w in self._workflows.values() if w.user_id == user_id]
        if state:
            workflows = [w for w in workflows if w.state == state]
        return workflows

    async def get_progress(self, workflow_id: str) -> Optional[ProgressUpdate]:
        return self._progress_tracker.get_latest_update(workflow_id)

    async def get_workflow_stats(self, workflow_id: str) -> Dict[str, Any]:
        workflow = self._workflows.get(workflow_id)
        if not workflow:
            return {}
        tasks = [self._tasks[tid] for tid in workflow.task_ids if tid in self._tasks]
        completed = sum(1 for t in tasks if t.state == TaskState.COMPLETED)
        failed = sum(1 for t in tasks if t.state == TaskState.FAILED)
        total_time = sum(t.execution_time_ms for t in tasks)
        return {
            "workflow_id": workflow_id,
            "state": workflow.state.value,
            "total_tasks": len(tasks),
            "completed": completed,
            "failed": failed,
            "success_rate": completed / max(1, completed + failed),
            "total_execution_ms": total_time,
        }

    async def initialize(self) -> None:
        logger.info("WorkflowEngine initialized")

    async def shutdown(self) -> None:
        for wf_id in list(self._workflows.keys()):
            wf = self._workflows[wf_id]
            if not wf.is_terminal:
                await self.cancel_workflow(wf_id)
        logger.info("WorkflowEngine shutdown")
