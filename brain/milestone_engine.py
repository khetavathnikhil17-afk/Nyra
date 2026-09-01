"""
Milestone Engine — Automatically divides goals into milestones.

Tracks milestone status (completed, pending, blocked, failed, skipped),
automatically recalculates remaining work, and provides milestone generation
from goal descriptions.
"""

from __future__ import annotations

import logging
import time
import uuid
from typing import List, Optional

from brain.exceptions import MilestoneError
from brain.interfaces import Goal, GoalMilestone, GoalStatus, MilestoneStatus

logger = logging.getLogger("nyra.brain.milestone_engine")


class MilestoneEngine:
    """Generates and manages milestones for goals."""

    def __init__(self) -> None:
        self._milestone_templates: dict = self._build_templates()

    def _build_templates(self) -> dict:
        """Build milestone templates for common goal categories."""
        return {
            "learning": [
                {"title": "Research and gather resources", "description": "Identify the best learning materials, courses, or tutorials.", "progress_contribution": 0.1},
                {"title": "Set up learning environment", "description": "Create a dedicated space and schedule for learning.", "progress_contribution": 0.05},
                {"title": "Complete first module/section", "description": "Finish the initial portion of the learning material.", "progress_contribution": 0.15},
                {"title": "Practice and apply knowledge", "description": "Do exercises or projects to reinforce learning.", "progress_contribution": 0.25},
                {"title": "Midpoint review", "description": "Assess progress and adjust the learning plan.", "progress_contribution": 0.15},
                {"title": "Complete remaining material", "description": "Finish all remaining learning content.", "progress_contribution": 0.2},
                {"title": "Final assessment or project", "description": "Demonstrate mastery through a test or project.", "progress_contribution": 0.2},
            ],
            "fitness": [
                {"title": "Health assessment", "description": "Measure current fitness level and set baseline.", "progress_contribution": 0.1},
                {"title": "Set realistic targets", "description": "Define achievable weekly goals.", "progress_contribution": 0.05},
                {"title": "Start routine", "description": "Begin consistent exercise schedule.", "progress_contribution": 0.15},
                {"title": "Month 1 milestone", "description": "Reach 4-week consistency.", "progress_contribution": 0.2},
                {"title": "Month 2 milestone", "description": "Reach 8-week consistency.", "progress_contribution": 0.2},
                {"title": "Month 3 milestone", "description": "Reach 12-week consistency.", "progress_contribution": 0.2},
                {"title": "Evaluate and celebrate", "description": "Assess results and celebrate progress.", "progress_contribution": 0.1},
            ],
            "habit": [
                {"title": "Define the habit clearly", "description": "Write down exactly what you want to change.", "progress_contribution": 0.1},
                {"title": "Start small (Day 1-7)", "description": "Begin with a minimal version of the habit.", "progress_contribution": 0.15},
                {"title": "Week 2 reinforcement", "description": "Strengthen the habit pattern.", "progress_contribution": 0.15},
                {"title": "Week 3 consistency", "description": "Maintain the habit despite challenges.", "progress_contribution": 0.15},
                {"title": "Week 4 habit solidified", "description": "Reach 4-week consistency.", "progress_contribution": 0.15},
                {"title": "Month 2 maintenance", "description": "Continue without conscious effort.", "progress_contribution": 0.15},
                {"title": "Month 3 automaticity", "description": "Habit is now automatic.", "progress_contribution": 0.15},
            ],
            "project": [
                {"title": "Project plan and scope", "description": "Define goals, timeline, and deliverables.", "progress_contribution": 0.15},
                {"title": "Resource gathering", "description": "Collect all necessary tools, information, and team.", "progress_contribution": 0.1},
                {"title": "Phase 1: Initial implementation", "description": "Complete the first major phase.", "progress_contribution": 0.2},
                {"title": "Phase 2: Core features", "description": "Build the main functionality.", "progress_contribution": 0.25},
                {"title": "Testing and refinement", "description": "Test, debug, and improve.", "progress_contribution": 0.15},
                {"title": "Final delivery", "description": "Complete and deliver the project.", "progress_contribution": 0.15},
            ],
            "generic": [
                {"title": "Plan and research", "description": "Define steps and gather resources.", "progress_contribution": 0.15},
                {"title": "Start implementation", "description": "Begin working on the goal.", "progress_contribution": 0.25},
                {"title": "Midpoint checkpoint", "description": "Review progress halfway through.", "progress_contribution": 0.2},
                {"title": "Final push", "description": "Complete remaining work.", "progress_contribution": 0.2},
                {"title": "Review and celebrate", "description": "Evaluate results and celebrate.", "progress_contribution": 0.2},
            ],
        }

    async def generate_milestones(self, goal: Goal) -> List[GoalMilestone]:
        """Generate appropriate milestones for a goal based on category."""
        try:
            templates = self._milestone_templates.get(
                goal.category,
                self._milestone_templates.get("generic", self._milestone_templates["generic"]),
            )

            estimated_days = goal.estimated_duration_days if goal.estimated_duration_days > 0 else 30
            milestones: List[GoalMilestone] = []

            for i, template in enumerate(templates):
                milestone = GoalMilestone(
                    milestone_id=str(uuid.uuid4()),
                    title=template["title"],
                    description=template["description"],
                    status=MilestoneStatus.PENDING.value,
                    deadline=self._estimate_deadline(estimated_days, i, len(templates)),
                    progress_contribution=template["progress_contribution"],
                )
                milestones.append(milestone)

            if not milestones:
                milestones = [
                    GoalMilestone(
                        milestone_id=str(uuid.uuid4()),
                        title="Complete goal",
                        description=f"Work toward: {goal.title}",
                        status=MilestoneStatus.PENDING.value,
                        progress_contribution=1.0,
                    )
                ]

            logger.debug("Generated %d milestones for goal: %s", len(milestones), goal.title)
            return milestones
        except Exception as exc:
            raise MilestoneError(
                message=f"Milestone generation failed: {exc}",
                module="milestone_engine",
                cause=exc,
            ) from exc

    def _estimate_deadline(self, total_days: int, index: int, total: int) -> Optional[str]:
        """Estimate a deadline for a milestone based on its position."""
        if total == 0:
            return None
        offset_days = (total_days * (index + 1)) / total
        deadline_time = time.time() + (offset_days * 86400)
        return str(deadline_time)

    async def track_milestone(
        self, goal: Goal, milestone_id: str, status: str
    ) -> GoalMilestone:
        """Update a specific milestone's status within a goal."""
        for milestone in goal.milestones:
            if milestone.milestone_id == milestone_id:
                milestone.status = status
                if status == MilestoneStatus.COMPLETED.value:
                    milestone.completed_at = str(time.time())
                return milestone
        raise MilestoneError(f"Milestone not found: {milestone_id}")

    async def get_milestone(self, goal: Goal, milestone_id: str) -> Optional[GoalMilestone]:
        """Get a specific milestone from a goal."""
        for milestone in goal.milestones:
            if milestone.milestone_id == milestone_id:
                return milestone
        return None

    async def get_milestone_progress(self, goal: Goal) -> dict:
        """Calculate milestone-based progress for a goal."""
        if not goal.milestones:
            return {"progress": 0.0, "completed": 0, "total": 0}

        completed = sum(
            1 for m in goal.milestones
            if m.status == MilestoneStatus.COMPLETED.value
        )
        total = len(goal.milestones)
        progress = completed / total

        return {
            "progress": progress,
            "completed": completed,
            "total": total,
        }

    async def recalculate_remaining_work(self, goal: Goal) -> float:
        """Recalculate the remaining work (as a fraction) for a goal."""
        milestone_progress = await self.get_milestone_progress(goal)
        return 1.0 - milestone_progress["progress"]

    async def detect_blocked_milestones(
        self, goal: Goal, dependencies_map: dict
    ) -> List[GoalMilestone]:
        """Detect milestones that are blocked by incomplete prerequisites."""
        blocked: List[GoalMilestone] = []
        for milestone in goal.milestones:
            prereqs = dependencies_map.get(milestone.milestone_id, [])
            prereqs_incomplete = any(
                dep_milestone.status != MilestoneStatus.COMPLETED.value
                for dep_id in prereqs
                for dep_milestone in [next((m for m in goal.milestones if m.milestone_id == dep_id), None)]
                if dep_milestone
            )
            if milestone.status == MilestoneStatus.IN_PROGRESS.value and prereqs_incomplete:
                milestone.status = MilestoneStatus.BLOCKED.value
                blocked.append(milestone)
        return blocked

    async def suggest_next_milestone(
        self, goal: Goal
    ) -> Optional[GoalMilestone]:
        """Suggest the next milestone to work on."""
        pending = [
            m for m in goal.milestones
            if m.status in (MilestoneStatus.PENDING.value, MilestoneStatus.IN_PROGRESS.value)
        ]
        if pending:
            return pending[0]

        completed_count = sum(
            1 for m in goal.milestones
            if m.status == MilestoneStatus.COMPLETED.value
        )
        next_index = completed_count
        if next_index < len(goal.milestones):
            milestone = goal.milestones[next_index]
            milestone.status = MilestoneStatus.IN_PROGRESS.value
            return milestone
        return None

    async def get_completion_summary(self, goal: Goal) -> dict:
        """Get a summary of milestone completion status."""
        statuses = {
            MilestoneStatus.COMPLETED.value: 0,
            MilestoneStatus.PENDING.value: 0,
            MilestoneStatus.IN_PROGRESS.value: 0,
            MilestoneStatus.BLOCKED.value: 0,
            MilestoneStatus.FAILED.value: 0,
            MilestoneStatus.SKIPPED.value: 0,
        }
        for m in goal.milestones:
            if m.status in statuses:
                statuses[m.status] += 1

        return {
            "total": len(goal.milestones),
            "by_status": statuses,
            "completion_rate": statuses[MilestoneStatus.COMPLETED.value] / max(len(goal.milestones), 1),
        }

    async def auto_advance_milestones(self, goal: Goal) -> List[GoalMilestone]:
        """Automatically advance milestones based on completion of predecessors."""
        advanced = []
        completed_indices = set()
        for i, m in enumerate(goal.milestones):
            if m.status == MilestoneStatus.COMPLETED.value:
                completed_indices.add(i)

        for i, m in enumerate(goal.milestones):
            if m.status == MilestoneStatus.PENDING.value and i > 0:
                if (i - 1) in completed_indices:
                    m.status = MilestoneStatus.IN_PROGRESS.value
                    advanced.append(m)
                    completed_indices.add(i)
            elif m.status == MilestoneStatus.BLOCKED.value:
                all_deps_met = all(
                    goal.milestones[j].status == MilestoneStatus.COMPLETED.value
                    for j in range(i)
                    if j < len(goal.milestones)
                )
                if all_deps_met:
                    m.status = MilestoneStatus.IN_PROGRESS.value
                    advanced.append(m)
        return advanced

    async def generate_custom_milestones(
        self, goal: Goal, custom_templates: List[dict]
    ) -> List[GoalMilestone]:
        """Generate milestones from custom templates instead of defaults."""
        import uuid as _uuid
        estimated_days = goal.estimated_duration_days if goal.estimated_duration_days > 0 else 30
        milestones: List[GoalMilestone] = []
        for i, template in enumerate(custom_templates):
            milestone = GoalMilestone(
                milestone_id=str(_uuid.uuid4()),
                title=template.get("title", f"Step {i + 1}"),
                description=template.get("description", ""),
                status=MilestoneStatus.PENDING.value,
                deadline=self._estimate_deadline(estimated_days, i, len(custom_templates)),
                progress_contribution=template.get("progress_contribution", 1.0 / max(len(custom_templates), 1)),
            )
            milestones.append(milestone)
        return milestones

    async def get_milestone_timeline(self, goal: Goal) -> List[Dict[str, Any]]:
        """Get milestones ordered by their expected completion timeline."""
        timeline = []
        for m in goal.milestones:
            entry = {
                "milestone_id": m.milestone_id,
                "title": m.title,
                "status": m.status,
                "deadline": m.deadline,
                "completed_at": m.completed_at,
                "progress_contribution": m.progress_contribution,
            }
            if m.deadline:
                try:
                    entry["deadline_timestamp"] = float(m.deadline)
                except (ValueError, TypeError):
                    entry["deadline_timestamp"] = None
            timeline.append(entry)
        timeline.sort(key=lambda x: x.get("deadline_timestamp") or float("inf"))
        return timeline