"""
Goal Engine — Manages all long-term objectives for every user.

Supports personal, career, health, fitness, financial, learning, habit,
creative, relationship, and project goals. Each goal contains milestones,
dependencies, progress tracking, and emotional/contextual metadata.
"""

from __future__ import annotations

import json
import logging
import time
import uuid
from typing import Any, Dict, List, Optional

from brain.exceptions import GoalError, MilestoneError
from brain.interfaces import (
    Goal,
    GoalCategory,
    GoalDependency,
    GoalMilestone,
    GoalStatus,
    MilestoneStatus,
)

logger = logging.getLogger("nyra.brain.goal_engine")


class GoalEngine:
    """In-memory goal management engine with persistence support."""

    def __init__(self) -> None:
        self._goals: Dict[str, Goal] = {}
        self._user_goals: Dict[str, List[str]] = {}

    async def create_goal(self, goal: Goal) -> Goal:
        """Create a new goal for a user."""
        try:
            if not goal.goal_id:
                goal.goal_id = str(uuid.uuid4())
            if goal.created_at == 0.0:
                goal.created_at = time.time()
            if not goal.user_id:
                raise GoalError("Goal must have a user_id")

            if goal.status == "" or goal.status is None:
                goal.status = GoalStatus.ACTIVE.value

            if not goal.category:
                goal.category = GoalCategory.PERSONAL.value

            self._goals[goal.goal_id] = goal

            if goal.user_id not in self._user_goals:
                self._user_goals[goal.user_id] = []
            if goal.goal_id not in self._user_goals[goal.user_id]:
                self._user_goals[goal.user_id].append(goal.goal_id)

            logger.debug(
                "Goal created: %s (category=%s, priority=%d)",
                goal.title,
                goal.category,
                goal.priority,
            )
            return goal
        except GoalError:
            raise
        except Exception as exc:
            raise GoalError(
                message=f"Goal creation failed: {exc}",
                module="goal_engine",
                cause=exc,
            ) from exc

    async def get_goal(self, goal_id: str) -> Optional[Goal]:
        """Retrieve a goal by ID."""
        return self._goals.get(goal_id)

    async def get_goals(
        self,
        user_id: str,
        status: Optional[str] = None,
    ) -> List[Goal]:
        """Get all goals for a user, optionally filtered by status."""
        goal_ids = self._user_goals.get(user_id, [])
        goals = [self._goals[gid] for gid in goal_ids if gid in self._goals]
        if status:
            goals = [g for g in goals if g.status == status]
        return goals

    async def update_goal(self, goal: Goal) -> Goal:
        """Update an existing goal."""
        try:
            if goal.goal_id not in self._goals:
                raise GoalError(f"Goal not found: {goal.goal_id}")
            self._goals[goal.goal_id] = goal
            return goal
        except GoalError:
            raise
        except Exception as exc:
            raise GoalError(
                message=f"Goal update failed: {exc}",
                module="goal_engine",
                cause=exc,
            ) from exc

    async def delete_goal(self, goal_id: str) -> bool:
        """Delete a goal by ID."""
        if goal_id in self._goals:
            goal = self._goals.pop(goal_id)
            user_id = goal.user_id
            if user_id in self._user_goals:
                self._user_goals[user_id] = [
                    gid for gid in self._user_goals[user_id] if gid != goal_id
                ]
            return True
        return False

    async def update_progress(self, goal_id: str, progress: float) -> Goal:
        """Update a goal's progress percentage."""
        try:
            goal = self._goals.get(goal_id)
            if goal is None:
                raise GoalError(f"Goal not found: {goal_id}")

            goal.progress_percentage = max(0.0, min(1.0, progress))
            goal.last_interaction = time.time()

            if goal.progress_percentage >= 1.0 and goal.status != GoalStatus.COMPLETED.value:
                goal.status = GoalStatus.COMPLETED.value
                goal.completed_at = time.time()

            self._goals[goal_id] = goal
            return goal
        except GoalError:
            raise
        except Exception as exc:
            raise GoalError(
                message=f"Progress update failed: {exc}",
                module="goal_engine",
                cause=exc,
            ) from exc

    async def complete_milestone(self, goal_id: str, milestone_id: str) -> Goal:
        """Mark a milestone as completed within a goal."""
        try:
            goal = self._goals.get(goal_id)
            if goal is None:
                raise MilestoneError(f"Goal not found: {goal_id}")

            for milestone in goal.milestones:
                if milestone.milestone_id == milestone_id:
                    milestone.status = MilestoneStatus.COMPLETED.value
                    milestone.completed_at = str(time.time())
                    break

            goal.progress_percentage = self._recalculate_progress(goal)
            goal.last_interaction = time.time()

            if goal.progress_percentage >= 1.0:
                goal.status = GoalStatus.COMPLETED.value
                goal.completed_at = time.time()

            self._goals[goal_id] = goal
            return goal
        except MilestoneError:
            raise
        except Exception as exc:
            raise MilestoneError(
                message=f"Milestone completion failed: {exc}",
                module="goal_engine",
                cause=exc,
            ) from exc

    def _recalculate_progress(self, goal: Goal) -> float:
        """Recalculate overall goal progress from completed milestones."""
        if not goal.milestones:
            return goal.progress_percentage

        total_weight = 0.0
        completed_weight = 0.0
        for m in goal.milestones:
            weight = m.progress_contribution if m.progress_contribution > 0 else (1.0 / len(goal.milestones))
            total_weight += weight
            if m.status == MilestoneStatus.COMPLETED.value:
                completed_weight += weight

        if total_weight > 0:
            return completed_weight / total_weight
        return 0.0

    async def get_active_goals(self, user_id: str) -> List[Goal]:
        """Get all active/in-progress goals for a user."""
        goals = await self.get_goals(user_id)
        return [
            g for g in goals
            if g.status in (GoalStatus.ACTIVE.value, GoalStatus.IN_PROGRESS.value)
        ]

    async def add_milestone(self, goal_id: str, milestone: GoalMilestone) -> Goal:
        """Add a new milestone to a goal."""
        try:
            goal = self._goals.get(goal_id)
            if goal is None:
                raise MilestoneError(f"Goal not found: {goal_id}")

            if not milestone.milestone_id:
                milestone.milestone_id = str(uuid.uuid4())

            goal.milestones.append(milestone)
            self._goals[goal_id] = goal
            return goal
        except MilestoneError:
            raise
        except Exception as exc:
            raise MilestoneError(
                message=f"Milestone addition failed: {exc}",
                module="goal_engine",
                cause=exc,
            ) from exc

    async def update_milestone_status(
        self, goal_id: str, milestone_id: str, status: str
    ) -> Goal:
        """Update the status of a milestone within a goal."""
        try:
            goal = self._goals.get(goal_id)
            if goal is None:
                raise MilestoneError(f"Goal not found: {goal_id}")

            for milestone in goal.milestones:
                if milestone.milestone_id == milestone_id:
                    milestone.status = status
                    if status == MilestoneStatus.COMPLETED.value:
                        milestone.completed_at = str(time.time())
                    break

            goal.progress_percentage = self._recalculate_progress(goal)
            goal.last_interaction = time.time()
            self._goals[goal_id] = goal
            return goal
        except MilestoneError:
            raise
        except Exception as exc:
            raise MilestoneError(
                message=f"Milestone status update failed: {exc}",
                module="goal_engine",
                cause=exc,
            ) from exc

    async def get_pending_milestones(self, goal_id: str) -> List[GoalMilestone]:
        """Get all pending or in-progress milestones for a goal."""
        goal = self._goals.get(goal_id)
        if goal is None:
            return []
        return [
            m for m in goal.milestones
            if m.status in (MilestoneStatus.PENDING.value, MilestoneStatus.IN_PROGRESS.value)
        ]

    async def get_completed_milestones(self, goal_id: str) -> List[GoalMilestone]:
        """Get all completed milestones for a goal."""
        goal = self._goals.get(goal_id)
        if goal is None:
            return []
        return [m for m in goal.milestones if m.status == MilestoneStatus.COMPLETED.value]

    async def link_memory(self, goal_id: str, memory_id: str) -> Goal:
        """Link a memory to a goal."""
        goal = self._goals.get(goal_id)
        if goal is None:
            raise GoalError(f"Goal not found: {goal_id}")
        if memory_id not in goal.related_memory_ids:
            goal.related_memory_ids.append(memory_id)
        self._goals[goal_id] = goal
        return goal

    async def link_conversation(self, goal_id: str, conversation_id: str) -> Goal:
        """Link a conversation to a goal."""
        goal = self._goals.get(goal_id)
        if goal is None:
            raise GoalError(f"Goal not found: {goal_id}")
        if conversation_id not in goal.related_conversations:
            goal.related_conversations.append(conversation_id)
        self._goals[goal_id] = goal
        return goal

    async def search_goals(self, user_id: str, query: str) -> List[Goal]:
        """Search goals by title or description."""
        goals = await self.get_goals(user_id)
        query_lower = query.lower()
        return [
            g for g in goals
            if query_lower in g.title.lower() or query_lower in g.description.lower()
        ]

    async def get_goals_by_category(self, user_id: str, category: str) -> List[Goal]:
        """Get all goals in a specific category."""
        goals = await self.get_goals(user_id)
        return [g for g in goals if g.category == category]

    async def get_stalled_goals(self, user_id: str, days_threshold: int = 14) -> List[Goal]:
        """Get goals that haven't been interacted with for超过指定天数."""
        import time as _time
        goals = await self.get_active_goals(user_id)
        now = _time.time()
        stalled = []
        for goal in goals:
            if goal.last_interaction == 0:
                days_since_created = (now - goal.created_at) / 86400 if goal.created_at else 0
                if days_since_created > days_threshold:
                    stalled.append(goal)
            else:
                days_since_interaction = (now - goal.last_interaction) / 86400
                if days_since_interaction > days_threshold:
                    stalled.append(goal)
        return stalled

    async def bulk_update_status(self, goal_ids: List[str], status: str) -> int:
        """Update status for multiple goals. Returns count of updated goals."""
        updated = 0
        for goal_id in goal_ids:
            goal = self._goals.get(goal_id)
            if goal:
                goal.status = status
                if status == GoalStatus.COMPLETED.value:
                    goal.completed_at = __import__("time").time()
                    goal.progress_percentage = 1.0
                self._goals[goal_id] = goal
                updated += 1
        return updated

    async def resolve_dependencies(self, goal_id: str) -> List[str]:
        """Resolve which goals must be completed before this one can proceed."""
        goal = self._goals.get(goal_id)
        if not goal:
            return []
        blocked_by = []
        for dep_id in goal.dependencies:
            dep_goal = self._goals.get(dep_id)
            if dep_goal and dep_goal.status != GoalStatus.COMPLETED.value:
                blocked_by.append(dep_id)
        return blocked_by

    async def get_goal_dependencies(self, goal_id: str) -> List[GoalDependency]:
        """Get all dependencies for a goal."""
        goal = self._goals.get(goal_id)
        if not goal:
            return []
        deps = []
        for dep_id in goal.dependencies:
            deps.append(GoalDependency(
                goal_id=goal_id,
                depends_on_goal_id=dep_id,
                dependency_type="blocks",
            ))
        return deps

    async def add_dependency(self, goal_id: str, depends_on_goal_id: str) -> Goal:
        """Add a dependency to a goal."""
        goal = self._goals.get(goal_id)
        if not goal:
            raise GoalError(f"Goal not found: {goal_id}")
        if depends_on_goal_id not in goal.dependencies:
            goal.dependencies.append(depends_on_goal_id)
        self._goals[goal_id] = goal
        return goal

    async def remove_dependency(self, goal_id: str, depends_on_goal_id: str) -> Goal:
        """Remove a dependency from a goal."""
        goal = self._goals.get(goal_id)
        if not goal:
            raise GoalError(f"Goal not found: {goal_id}")
        goal.dependencies = [d for d in goal.dependencies if d != depends_on_goal_id]
        self._goals[goal_id] = goal
        return goal

    async def get_high_priority_goals(self, user_id: str, min_priority: int = 4) -> List[Goal]:
        """Get goals with priority at or above the specified threshold."""
        goals = await self.get_active_goals(user_id)
        return sorted(
            [g for g in goals if g.priority >= min_priority],
            key=lambda g: g.priority,
            reverse=True,
        )

    async def get_overdue_goals(self, user_id: str) -> List[Goal]:
        """Get goals that are past their deadline."""
        import time as _time
        goals = await self.get_active_goals(user_id)
        now = _time.time()
        overdue = []
        for goal in goals:
            if goal.deadline:
                try:
                    deadline = float(goal.deadline)
                    if now > deadline:
                        overdue.append(goal)
                except (ValueError, TypeError):
                    pass
        return overdue

    async def recalculate_all_progress(self, user_id: str) -> int:
        """Recalculate progress for all goals based on milestones. Returns count updated."""
        goals = await self.get_goals(user_id)
        updated = 0
        for goal in goals:
            if goal.milestones:
                old_progress = goal.progress_percentage
                new_progress = self._recalculate_progress(goal)
                if abs(new_progress - old_progress) > 0.001:
                    goal.progress_percentage = new_progress
                    self._goals[goal.goal_id] = goal
                    updated += 1
        return updated

    async def archive_completed_goals(self, user_id: str) -> int:
        """Archive all completed goals for a user."""
        goals = await self.get_goals(user_id)
        archived = 0
        for goal in goals:
            if goal.status == GoalStatus.COMPLETED.value:
                goal.status = GoalStatus.ARCHIVED.value
                self._goals[goal.goal_id] = goal
                archived += 1
        return archived

    def to_dict(self) -> Dict[str, Any]:
        """Serialize all goals for persistence."""
        return {gid: _goal_to_dict(g) for gid, g in self._goals.items()}

    def from_dict(self, data: Dict[str, Any]) -> None:
        """Load goals from serialized data."""
        self._goals = {}
        self._user_goals = {}
        for goal_id, goal_data in data.items():
            goal = _dict_to_goal(goal_data)
            self._goals[goal_id] = goal
            user_id = goal.user_id
            if user_id not in self._user_goals:
                self._user_goals[user_id] = []
            if goal_id not in self._user_goals[user_id]:
                self._user_goals[user_id].append(goal_id)

    async def save_to_file(self, filepath: str) -> None:
        """Save goals to a JSON file."""
        data = self.to_dict()
        with open(filepath, "w") as f:
            json.dump(data, f, indent=2)

    async def load_from_file(self, filepath: str) -> None:
        """Load goals from a JSON file."""
        try:
            with open(filepath, "r") as f:
                data = json.load(f)
            self.from_dict(data)
        except FileNotFoundError:
            pass


def _goal_to_dict(goal: Goal) -> Dict[str, Any]:
    """Convert a Goal to a dictionary for serialization."""
    return {
        "goal_id": goal.goal_id,
        "user_id": goal.user_id,
        "title": goal.title,
        "description": goal.description,
        "category": goal.category,
        "priority": goal.priority,
        "status": goal.status,
        "deadline": goal.deadline,
        "estimated_duration_days": goal.estimated_duration_days,
        "difficulty": goal.difficulty,
        "progress_percentage": goal.progress_percentage,
        "milestones": [_milestone_to_dict(m) for m in goal.milestones],
        "dependencies": goal.dependencies,
        "related_memory_ids": goal.related_memory_ids,
        "related_timeline_events": goal.related_timeline_events,
        "related_people": goal.related_people,
        "related_conversations": goal.related_conversations,
        "emotional_importance": goal.emotional_importance,
        "confidence_score": goal.confidence_score,
        "motivation_score": goal.motivation_score,
        "last_interaction": goal.last_interaction,
        "created_at": goal.created_at,
        "completed_at": goal.completed_at,
        "metadata": goal.metadata,
    }


def _milestone_to_dict(milestone: GoalMilestone) -> Dict[str, Any]:
    """Convert a GoalMilestone to a dictionary."""
    return {
        "milestone_id": milestone.milestone_id,
        "title": milestone.title,
        "description": milestone.description,
        "status": milestone.status,
        "deadline": milestone.deadline,
        "completed_at": milestone.completed_at,
        "progress_contribution": milestone.progress_contribution,
        "metadata": milestone.metadata,
    }


def _dict_to_goal(data: Dict[str, Any]) -> Goal:
    """Convert a dictionary to a Goal."""
    goal = Goal(
        goal_id=data.get("goal_id", str(uuid.uuid4())),
        user_id=data.get("user_id", ""),
        title=data.get("title", ""),
        description=data.get("description", ""),
        category=data.get("category", GoalCategory.PERSONAL.value),
        priority=data.get("priority", 3),
        status=data.get("status", GoalStatus.ACTIVE.value),
        deadline=data.get("deadline"),
        estimated_duration_days=data.get("estimated_duration_days", 30),
        difficulty=data.get("difficulty", 0.5),
        progress_percentage=data.get("progress_percentage", 0.0),
        dependencies=data.get("dependencies", []),
        related_memory_ids=data.get("related_memory_ids", []),
        related_timeline_events=data.get("related_timeline_events", []),
        related_people=data.get("related_people", []),
        related_conversations=data.get("related_conversations", []),
        emotional_importance=data.get("emotional_importance", 0.5),
        confidence_score=data.get("confidence_score", 0.5),
        motivation_score=data.get("motivation_score", 0.5),
        last_interaction=data.get("last_interaction", 0.0),
        created_at=data.get("created_at", 0.0),
        completed_at=data.get("completed_at"),
        metadata=data.get("metadata", {}),
    )
    goal.milestones = [
        GoalMilestone(
            milestone_id=m.get("milestone_id", str(uuid.uuid4())),
            title=m.get("title", ""),
            description=m.get("description", ""),
            status=m.get("status", MilestoneStatus.PENDING.value),
            deadline=m.get("deadline"),
            completed_at=m.get("completed_at"),
            progress_contribution=m.get("progress_contribution", 0.0),
            metadata=m.get("metadata", {}),
        )
        for m in data.get("milestones", [])
    ]
    return goal


def _dict_to_milestone(data: Dict[str, Any]) -> GoalMilestone:
    """Convert a dictionary to a GoalMilestone."""
    return GoalMilestone(
        milestone_id=data.get("milestone_id", str(uuid.uuid4())),
        title=data.get("title", ""),
        description=data.get("description", ""),
        status=data.get("status", MilestoneStatus.PENDING.value),
        deadline=data.get("deadline"),
        completed_at=data.get("completed_at"),
        progress_contribution=data.get("progress_contribution", 0.0),
        metadata=data.get("metadata", {}),
    )