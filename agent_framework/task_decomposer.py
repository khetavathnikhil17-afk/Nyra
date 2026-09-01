"""
Agent Framework — Task Decomposer.

Breaks goals into executable tasks with recursive decomposition,
dependency graphs, and support for parallel/sequential execution.
"""

from __future__ import annotations

import logging
import uuid
from typing import Any, Dict, List, Optional

from .interfaces import (
    Goal,
    GoalPriority,
    Task,
    TaskState,
    TaskType,
)

logger = logging.getLogger("nyra.agent_framework.task_decomposer")


class TaskDecomposer:
    """Decomposes goals into executable task graphs."""

    def __init__(self) -> None:
        self._tasks: Dict[str, Task] = {}
        self._goal_tasks: Dict[str, List[str]] = {}

    async def decompose(
        self,
        goal: Goal,
        decomposition_rules: Optional[Dict[str, Any]] = None,
    ) -> List[Task]:
        rules = decomposition_rules or {}
        tasks: List[Task] = []
        if goal.task_ids:
            for tid in goal.task_ids:
                task = self._tasks.get(tid)
                if task:
                    tasks.append(task)
            if tasks:
                return tasks
        plan_type = rules.get("plan_type", "sequential")
        subtasks = rules.get("tasks", [])
        if subtasks:
            tasks = await self._decompose_from_spec(goal, subtasks)
        else:
            tasks = await self._decompose_generic(goal)
        self._goal_tasks[goal.id] = [t.id for t in tasks]
        goal.task_ids = [t.id for t in tasks]
        logger.info(
            "Decomposed goal %s into %d tasks (type=%s)",
            goal.id, len(tasks), plan_type,
        )
        return tasks

    async def _decompose_from_spec(
        self, goal: Goal, specs: List[Dict[str, Any]]
    ) -> List[Task]:
        tasks: List[Task] = []
        prev_id: Optional[str] = None
        parallel_groups: List[List[str]] = []
        current_parallel: List[str] = []
        for i, spec in enumerate(specs):
            task_type_str = spec.get("type", "skill_call")
            try:
                task_type = TaskType(task_type_str)
            except ValueError:
                task_type = TaskType.SKILL_CALL
            is_parallel = spec.get("parallel", False)
            task = Task(
                goal_id=goal.id,
                title=spec.get("title", f"Task {i + 1}"),
                description=spec.get("description", ""),
                task_type=task_type,
                priority=goal.priority,
                parameters=spec.get("parameters", {}),
                skill_name=spec.get("skill_name"),
                timeout_ms=spec.get("timeout_ms", 30000.0),
                approval_required=spec.get("approval_required", False),
                max_retries=spec.get("max_retries", 3),
            )
            self._tasks[task.id] = task
            tasks.append(task)
            if is_parallel:
                current_parallel.append(task.id)
            else:
                if current_parallel:
                    parallel_groups.append(current_parallel)
                    current_parallel = []
                if prev_id and not is_parallel:
                    task.dependencies.append(prev_id)
                prev_id = task.id
        if current_parallel:
            parallel_groups.append(current_parallel)
        for group in parallel_groups:
            for tid in group:
                task = self._tasks[tid]
                for other_id in group:
                    if other_id != tid:
                        if other_id not in task.dependencies:
                            task.dependencies.append(other_id)
        return tasks

    async def _decompose_generic(self, goal: Goal) -> List[Task]:
        tasks: List[Task] = []
        if goal.description:
            task = Task(
                goal_id=goal.id,
                title=goal.title,
                description=goal.description,
                task_type=TaskType.BRAIN_PROCESS,
                priority=goal.priority,
                parameters={"goal_id": goal.id, "user_id": goal.user_id},
            )
            self._tasks[task.id] = task
            tasks.append(task)
        return tasks

    async def decompose_recursive(
        self,
        goal: Goal,
        max_depth: int = 5,
        current_depth: int = 0,
    ) -> List[Task]:
        if current_depth >= max_depth:
            logger.warning("Max decomposition depth reached for goal %s", goal.id)
            return await self._decompose_generic(goal)
        tasks = await self.decompose(goal)
        expanded: List[Task] = []
        for task in tasks:
            if task.task_type == TaskType.CONDITIONAL and task.parameters.get("subgoal"):
                subgoal_spec = task.parameters["subgoal"]
                from .interfaces import Goal as GoalData
                subgoal = Goal(
                    user_id=goal.user_id,
                    title=subgoal_spec.get("title", "Subgoal"),
                    description=subgoal_spec.get("description", ""),
                    priority=goal.priority,
                    parent_goal_id=goal.id,
                )
                subtasks = await self.decompose_recursive(
                    subgoal, max_depth, current_depth + 1
                )
                expanded.extend(subtasks)
            else:
                expanded.append(task)
        return expanded

    async def create_parallel_group(
        self,
        goal_id: str,
        task_specs: List[Dict[str, Any]],
    ) -> List[Task]:
        tasks: List[Task] = []
        group_ids: List[str] = []
        for spec in task_specs:
            task = Task(
                goal_id=goal_id,
                title=spec.get("title", "Parallel task"),
                description=spec.get("description", ""),
                task_type=TaskType.SKILL_CALL,
                parameters=spec.get("parameters", {}),
                skill_name=spec.get("skill_name"),
            )
            self._tasks[task.id] = task
            tasks.append(task)
            group_ids.append(task.id)
        for tid in group_ids:
            task = self._tasks[tid]
            task.dependencies = [oid for oid in group_ids if oid != tid]
        return tasks

    async def get_task(self, task_id: str) -> Optional[Task]:
        return self._tasks.get(task_id)

    async def update_task(self, task: Task) -> bool:
        if task.id not in self._tasks:
            return False
        task.updated_at = task.updated_at
        self._tasks[task.id] = task
        return True

    async def get_tasks_for_goal(self, goal_id: str) -> List[Task]:
        task_ids = self._goal_tasks.get(goal_id, [])
        return [self._tasks[tid] for tid in task_ids if tid in self._tasks]

    async def get_ready_tasks(self, goal_id: str) -> List[Task]:
        tasks = await self.get_tasks_for_goal(goal_id)
        ready: List[Task] = []
        for task in tasks:
            if task.state != TaskState.PENDING:
                continue
            deps_met = all(
                self._tasks.get(dep, Task(state=TaskState.PENDING)).state == TaskState.COMPLETED
                for dep in task.dependencies
            )
            if deps_met:
                ready.append(task)
        return ready

    async def get_dependency_graph(self, goal_id: str) -> Dict[str, List[str]]:
        tasks = await self.get_tasks_for_goal(goal_id)
        graph: Dict[str, List[str]] = {}
        for task in tasks:
            graph[task.id] = task.dependencies[:]
        return graph

    async def get_stats(self, goal_id: str) -> Dict[str, Any]:
        tasks = await self.get_tasks_for_goal(goal_id)
        state_counts: Dict[str, int] = {}
        for t in tasks:
            state_counts[t.state.value] = state_counts.get(t.state.value, 0) + 1
        return {
            "goal_id": goal_id,
            "total_tasks": len(tasks),
            "by_state": state_counts,
        }
