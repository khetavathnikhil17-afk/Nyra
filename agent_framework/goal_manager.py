"""
Agent Framework — Goal Manager.

Manages goal lifecycle: creation, prioritization, dependencies,
cancellation, completion, and history tracking.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

from .interfaces import Goal, GoalPriority, GoalState

logger = logging.getLogger("nyra.agent_framework.goal_manager")


class GoalManager:
    """Manages the full lifecycle of goals."""

    def __init__(self) -> None:
        self._goals: Dict[str, Goal] = {}
        self._user_goals: Dict[str, List[str]] = {}
        self._history: List[Dict[str, Any]] = []
        self._listeners: List[Callable[..., Any]] = []

    def add_listener(self, listener: Callable[..., Any]) -> None:
        self._listeners.append(listener)

    async def _notify(self, event: str, goal: Goal) -> None:
        for listener in self._listeners:
            try:
                if callable(listener):
                    import asyncio
                    if asyncio.iscoroutinefunction(listener):
                        await listener(event, goal)
                    else:
                        listener(event, goal)
            except Exception:
                pass

    async def create_goal(
        self,
        user_id: str,
        title: str,
        description: str = "",
        priority: GoalPriority = GoalPriority.MEDIUM,
        parent_goal_id: Optional[str] = None,
        dependencies: Optional[List[str]] = None,
        tags: Optional[List[str]] = None,
        deadline: Optional[datetime] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Goal:
        goal = Goal(
            user_id=user_id,
            title=title,
            description=description,
            priority=priority,
            parent_goal_id=parent_goal_id,
            dependencies=dependencies or [],
            tags=tags or [],
            deadline=deadline,
            metadata=metadata or {},
        )
        self._goals[goal.id] = goal
        user_list = self._user_goals.setdefault(user_id, [])
        user_list.append(goal.id)
        if parent_goal_id and parent_goal_id in self._goals:
            parent = self._goals[parent_goal_id]
            parent.child_goal_ids.append(goal.id)
        self._history.append({
            "event": "created",
            "goal_id": goal.id,
            "user_id": user_id,
            "title": title,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
        await self._notify("created", goal)
        logger.info("Created goal %s: %s (user=%s)", goal.id, title, user_id)
        return goal

    async def get_goal(self, goal_id: str) -> Optional[Goal]:
        return self._goals.get(goal_id)

    async def update_goal(self, goal: Goal) -> bool:
        if goal.id not in self._goals:
            return False
        goal.updated_at = datetime.now(timezone.utc)
        self._goals[goal.id] = goal
        return True

    async def activate_goal(self, goal_id: str) -> bool:
        goal = self._goals.get(goal_id)
        if not goal or goal.state != GoalState.DRAFT:
            return False
        if goal.dependencies:
            for dep_id in goal.dependencies:
                dep = self._goals.get(dep_id)
                if dep and not dep.is_terminal:
                    logger.warning(
                        "Cannot activate goal %s: dependency %s not met",
                        goal_id, dep_id,
                    )
                    return False
        goal.state = GoalState.ACTIVE
        goal.started_at = datetime.now(timezone.utc)
        goal.updated_at = datetime.now(timezone.utc)
        self._history.append({
            "event": "activated",
            "goal_id": goal_id,
            "user_id": goal.user_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
        await self._notify("activated", goal)
        logger.info("Activated goal %s", goal_id)
        return True

    async def complete_goal(self, goal_id: str, result: Optional[str] = None) -> bool:
        goal = self._goals.get(goal_id)
        if not goal or goal.is_terminal:
            return False
        goal.state = GoalState.COMPLETED
        goal.result = result
        goal.completed_at = datetime.now(timezone.utc)
        goal.updated_at = datetime.now(timezone.utc)
        self._history.append({
            "event": "completed",
            "goal_id": goal_id,
            "user_id": goal.user_id,
            "result": result,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
        await self._notify("completed", goal)
        logger.info("Completed goal %s: %s", goal_id, result or "success")
        return True

    async def fail_goal(self, goal_id: str, error: Optional[str] = None) -> bool:
        goal = self._goals.get(goal_id)
        if not goal or goal.is_terminal:
            return False
        goal.state = GoalState.FAILED
        goal.error = error
        goal.completed_at = datetime.now(timezone.utc)
        goal.updated_at = datetime.now(timezone.utc)
        self._history.append({
            "event": "failed",
            "goal_id": goal_id,
            "user_id": goal.user_id,
            "error": error,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
        await self._notify("failed", goal)
        logger.info("Failed goal %s: %s", goal_id, error or "unknown")
        return True

    async def cancel_goal(self, goal_id: str) -> bool:
        goal = self._goals.get(goal_id)
        if not goal or goal.is_terminal:
            return False
        goal.state = GoalState.CANCELLED
        goal.completed_at = datetime.now(timezone.utc)
        goal.updated_at = datetime.now(timezone.utc)
        for child_id in goal.child_goal_ids:
            child = self._goals.get(child_id)
            if child and not child.is_terminal:
                await self.cancel_goal(child_id)
        self._history.append({
            "event": "cancelled",
            "goal_id": goal_id,
            "user_id": goal.user_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
        await self._notify("cancelled", goal)
        logger.info("Cancelled goal %s", goal_id)
        return True

    async def pause_goal(self, goal_id: str) -> bool:
        goal = self._goals.get(goal_id)
        if not goal or goal.state != GoalState.ACTIVE:
            return False
        goal.state = GoalState.PAUSED
        goal.updated_at = datetime.now(timezone.utc)
        await self._notify("paused", goal)
        return True

    async def resume_goal(self, goal_id: str) -> bool:
        goal = self._goals.get(goal_id)
        if not goal or goal.state != GoalState.PAUSED:
            return False
        goal.state = GoalState.ACTIVE
        goal.updated_at = datetime.now(timezone.utc)
        await self._notify("resumed", goal)
        return True

    async def prioritize(self, goal_id: str, priority: GoalPriority) -> bool:
        goal = self._goals.get(goal_id)
        if not goal:
            return False
        goal.priority = priority
        goal.updated_at = datetime.now(timezone.utc)
        return True

    async def get_user_goals(
        self,
        user_id: str,
        state: Optional[GoalState] = None,
    ) -> List[Goal]:
        goal_ids = self._user_goals.get(user_id, [])
        goals = [self._goals[gid] for gid in goal_ids if gid in self._goals]
        if state:
            goals = [g for g in goals if g.state == state]
        goals.sort(key=lambda g: (g.priority.value, g.created_at), reverse=True)
        return goals

    async def get_active_goals(self, user_id: str) -> List[Goal]:
        return await self.get_user_goals(user_id, state=GoalState.ACTIVE)

    async def get_children(self, goal_id: str) -> List[Goal]:
        goal = self._goals.get(goal_id)
        if not goal:
            return []
        return [self._goals[cid] for cid in goal.child_goal_ids if cid in self._goals]

    async def add_task_to_goal(self, goal_id: str, task_id: str) -> bool:
        goal = self._goals.get(goal_id)
        if not goal:
            return False
        if task_id not in goal.task_ids:
            goal.task_ids.append(task_id)
            goal.updated_at = datetime.now(timezone.utc)
        return True

    async def remove_task_from_goal(self, goal_id: str, task_id: str) -> bool:
        goal = self._goals.get(goal_id)
        if not goal:
            return False
        if task_id in goal.task_ids:
            goal.task_ids.remove(task_id)
            goal.updated_at = datetime.now(timezone.utc)
        return True

    async def check_dependencies(self, goal_id: str) -> bool:
        goal = self._goals.get(goal_id)
        if not goal:
            return False
        for dep_id in goal.dependencies:
            dep = self._goals.get(dep_id)
            if not dep or dep.state != GoalState.COMPLETED:
                return False
        return True

    async def get_history(
        self,
        user_id: Optional[str] = None,
        limit: int = 100,
    ) -> List[Dict[str, Any]]:
        history = self._history
        if user_id:
            history = [h for h in history if h.get("user_id") == user_id]
        return history[-limit:]

    async def get_stats(self, user_id: str) -> Dict[str, Any]:
        goal_ids = self._user_goals.get(user_id, [])
        goals = [self._goals[gid] for gid in goal_ids if gid in self._goals]
        state_counts: Dict[str, int] = {}
        for g in goals:
            state_counts[g.state.value] = state_counts.get(g.state.value, 0) + 1
        return {
            "user_id": user_id,
            "total_goals": len(goals),
            "by_state": state_counts,
            "active": state_counts.get("active", 0),
            "completed": state_counts.get("completed", 0),
        }
