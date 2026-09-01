"""
Agent Framework — Planner.

Creates execution plans from goals and tasks, determining the
optimal execution strategy (sequential, parallel, conditional).
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from .interfaces import (
    Condition,
    ConditionOperator,
    Goal,
    GoalPriority,
    Task,
    TaskType,
    Workflow,
    WorkflowStep,
)

logger = logging.getLogger("nyra.agent_framework.planner")


class Planner:
    """Creates execution plans from goals and decomposed tasks."""

    def __init__(self) -> None:
        self._plans: Dict[str, Workflow] = {}

    async def create_plan(
        self,
        goal: Goal,
        tasks: List[Task],
        strategy: str = "sequential",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Workflow:
        workflow = Workflow(
            goal_id=goal.id,
            user_id=goal.user_id,
            title=f"Plan for: {goal.title}",
            description=f"Execution plan for goal: {goal.description}",
            task_ids=[t.id for t in tasks],
            metadata=metadata or {},
        )
        steps: List[WorkflowStep] = []
        if strategy == "sequential":
            steps = await self._plan_sequential(tasks)
        elif strategy == "parallel":
            steps = await self._plan_parallel(tasks)
        elif strategy == "dependency":
            steps = await self._plan_by_dependencies(tasks)
        elif strategy == "conditional":
            steps = await self._plan_conditional(tasks, metadata or {})
        else:
            steps = await self._plan_sequential(tasks)
        workflow.steps = steps
        self._plans[workflow.id] = workflow
        logger.info(
            "Created plan %s for goal %s: %d steps (strategy=%s)",
            workflow.id, goal.id, len(steps), strategy,
        )
        return workflow

    async def _plan_sequential(self, tasks: List[Task]) -> List[WorkflowStep]:
        steps: List[WorkflowStep] = []
        for i, task in enumerate(sorted(tasks, key=lambda t: t.priority.value, reverse=True)):
            step = WorkflowStep(
                task_id=task.id,
                order=i,
                on_success=tasks[i + 1].id if i + 1 < len(tasks) else None,
                on_failure=None,
            )
            steps.append(step)
        return steps

    async def _plan_parallel(self, tasks: List[Task]) -> List[WorkflowStep]:
        steps: List[WorkflowStep] = []
        for i, task in enumerate(tasks):
            step = WorkflowStep(
                task_id=task.id,
                order=0,
            )
            steps.append(step)
        return steps

    async def _plan_by_dependencies(self, tasks: List[Task]) -> List[WorkflowStep]:
        task_map = {t.id: t for t in tasks}
        in_degree: Dict[str, int] = {t.id: 0 for t in tasks}
        for task in tasks:
            for dep in task.dependencies:
                if dep in in_degree:
                    in_degree[task.id] += 1
        steps: List[WorkflowStep] = []
        order = 0
        placed: set = set()
        while len(placed) < len(tasks):
            ready = [
                tid for tid, deg in in_degree.items()
                if tid not in placed and deg == 0
            ]
            if not ready:
                remaining = [t for t in tasks if t.id not in placed]
                for task in remaining:
                    step = WorkflowStep(
                        task_id=task.id,
                        order=order,
                    )
                    steps.append(step)
                    placed.add(task.id)
                    order += 1
                break
            for tid in ready:
                step = WorkflowStep(
                    task_id=tid,
                    order=order,
                )
                steps.append(step)
                placed.add(tid)
                for other in tasks:
                    if tid in other.dependencies:
                        in_degree[other.id] -= 1
            order += 1
        return steps

    async def _plan_conditional(
        self, tasks: List[Task], metadata: Dict[str, Any]
    ) -> List[WorkflowStep]:
        steps: List[WorkflowStep] = []
        branches = metadata.get("branches", [])
        for i, branch in enumerate(branches):
            condition = branch.get("condition")
            task_ids = branch.get("task_ids", [])
            cond = None
            if condition:
                cond = Condition(
                    field_name=condition.get("field", ""),
                    operator=ConditionOperator(condition.get("operator", "equals")),
                    value=condition.get("value"),
                )
            for j, tid in enumerate(task_ids):
                step = WorkflowStep(
                    task_id=tid,
                    order=i * 100 + j,
                    condition=cond if j == 0 else None,
                )
                steps.append(step)
        if not steps:
            steps = await self._plan_sequential(tasks)
        return steps

    async def replan(
        self,
        workflow: Workflow,
        completed_tasks: List[str],
        failed_tasks: List[str],
        remaining_tasks: List[Task],
    ) -> Workflow:
        new_steps: List[WorkflowStep] = []
        order = 0
        for step in workflow.steps:
            if step.task_id in completed_tasks:
                continue
            if step.task_id in failed_tasks:
                if step.on_failure:
                    pass
                continue
            step.order = order
            new_steps.append(step)
            order += 1
        for task in remaining_tasks:
            if task.id not in [s.task_id for s in new_steps]:
                step = WorkflowStep(
                    task_id=task.id,
                    order=order,
                )
                new_steps.append(step)
                order += 1
        workflow.steps = new_steps
        workflow.updated_at = workflow.updated_at
        logger.info("Replanned workflow %s: %d steps remaining", workflow.id, len(new_steps))
        return workflow

    async def get_plan(self, workflow_id: str) -> Optional[Workflow]:
        return self._plans.get(workflow_id)

    async def get_execution_order(self, workflow: Workflow) -> List[str]:
        sorted_steps = sorted(workflow.steps, key=lambda s: s.order)
        return [s.task_id for s in sorted_steps]

    async def estimate_duration(
        self, tasks: List[Task], avg_task_ms: float = 5000.0
    ) -> float:
        parallel_groups = self._find_parallel_groups(tasks)
        if parallel_groups:
            total = 0.0
            for group in parallel_groups:
                group_tasks = [t for t in tasks if t.id in group]
                total += max((t.timeout_ms for t in group_tasks), default=avg_task_ms)
            return total
        return sum(t.timeout_ms for t in tasks)

    def _find_parallel_groups(self, tasks: List[Task]) -> List[List[str]]:
        groups: List[List[str]] = []
        no_deps = [t.id for t in tasks if not t.dependencies]
        if no_deps:
            groups.append(no_deps)
        return groups

    def get_stats(self) -> Dict[str, Any]:
        return {
            "total_plans": len(self._plans),
            "plan_ids": list(self._plans.keys()),
        }
