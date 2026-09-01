"""Comprehensive tests for the Milestone Engine — generation, tracking, dependencies, and auto-advance."""

from __future__ import annotations

import time
import uuid

import pytest

from brain.exceptions import MilestoneError
from brain.interfaces import Goal, GoalMilestone, GoalStatus, MilestoneStatus
from brain.milestone_engine import MilestoneEngine


@pytest.fixture
def engine() -> MilestoneEngine:
    return MilestoneEngine()


@pytest.fixture
def sample_goal() -> Goal:
    return Goal(
        goal_id=str(uuid.uuid4()),
        user_id="user1",
        title="Learn Python",
        category="learning",
        estimated_duration_days=90,
        status=GoalStatus.ACTIVE.value,
    )


# ============================================================
# Milestone Generation Tests
# ============================================================


class TestMilestoneGeneration:
    """Test milestone generation from goals."""

    async def test_generate_milestones_learning(self, engine: MilestoneEngine, sample_goal: Goal) -> None:
        milestones = await engine.generate_milestones(sample_goal)
        assert len(milestones) > 0
        assert all(m.status == MilestoneStatus.PENDING.value for m in milestones)

    async def test_generate_milestones_fitness(self, engine: MilestoneEngine) -> None:
        goal = Goal(goal_id="f1", user_id="user1", title="Get Fit", category="fitness", estimated_duration_days=60)
        milestones = await engine.generate_milestones(goal)
        assert len(milestones) > 0

    async def test_generate_milestones_habit(self, engine: MilestoneEngine) -> None:
        goal = Goal(goal_id="h1", user_id="user1", title="Build Habit", category="habit")
        milestones = await engine.generate_milestones(goal)
        assert len(milestones) > 0

    async def test_generate_milestones_project(self, engine: MilestoneEngine) -> None:
        goal = Goal(goal_id="p1", user_id="user1", title="Build App", category="project")
        milestones = await engine.generate_milestones(goal)
        assert len(milestones) > 0

    async def test_generate_milestones_generic(self, engine: MilestoneEngine) -> None:
        goal = Goal(goal_id="g1", user_id="user1", title="Do Something", category="other")
        milestones = await engine.generate_milestones(goal)
        assert len(milestones) > 0

    async def test_milestones_have_contributions(self, engine: MilestoneEngine, sample_goal: Goal) -> None:
        milestones = await engine.generate_milestones(sample_goal)
        total = sum(m.progress_contribution for m in milestones)
        assert total > 0.9  # Templates may sum slightly over 1.0

    async def test_generate_custom_milestones(self, engine: MilestoneEngine, sample_goal: Goal) -> None:
        custom = [
            {"title": "Step 1", "description": "First", "progress_contribution": 0.5},
            {"title": "Step 2", "description": "Second", "progress_contribution": 0.5},
        ]
        milestones = await engine.generate_custom_milestones(sample_goal, custom)
        assert len(milestones) == 2
        assert milestones[0].title == "Step 1"


# ============================================================
# Milestone Tracking Tests
# ============================================================


class TestMilestoneTracking:
    """Test milestone status tracking."""

    async def test_track_milestone(self, engine: MilestoneEngine, sample_goal: Goal) -> None:
        milestones = await engine.generate_milestones(sample_goal)
        sample_goal.milestones = milestones
        result = await engine.track_milestone(sample_goal, milestones[0].milestone_id, MilestoneStatus.COMPLETED.value)
        assert result.status == MilestoneStatus.COMPLETED.value

    async def test_track_milestone_not_found(self, engine: MilestoneEngine, sample_goal: Goal) -> None:
        with pytest.raises(MilestoneError):
            await engine.track_milestone(sample_goal, "nonexistent", MilestoneStatus.COMPLETED.value)

    async def test_get_milestone(self, engine: MilestoneEngine, sample_goal: Goal) -> None:
        milestones = await engine.generate_milestones(sample_goal)
        sample_goal.milestones = milestones
        result = await engine.get_milestone(sample_goal, milestones[0].milestone_id)
        assert result is not None

    async def test_get_milestone_not_found(self, engine: MilestoneEngine, sample_goal: Goal) -> None:
        result = await engine.get_milestone(sample_goal, "nonexistent")
        assert result is None

    async def test_get_milestone_progress(self, engine: MilestoneEngine, sample_goal: Goal) -> None:
        milestones = await engine.generate_milestones(sample_goal)
        sample_goal.milestones = milestones
        progress = await engine.get_milestone_progress(sample_goal)
        assert progress["completed"] == 0
        assert progress["total"] == len(milestones)

    async def test_recalculate_remaining_work(self, engine: MilestoneEngine, sample_goal: Goal) -> None:
        milestones = await engine.generate_milestones(sample_goal)
        sample_goal.milestones = milestones
        remaining = await engine.recalculate_remaining_work(sample_goal)
        assert remaining == 1.0


# ============================================================
# Milestone Advancement Tests
# ============================================================


class TestMilestoneAdvancement:
    """Test automatic milestone advancement."""

    async def test_auto_advance_milestones(self, engine: MilestoneEngine) -> None:
        goal = Goal(goal_id="a1", user_id="user1", title="Auto Advance", category="learning")
        m1 = GoalMilestone(milestone_id="m1", title="M1", status=MilestoneStatus.COMPLETED.value, progress_contribution=0.5)
        m2 = GoalMilestone(milestone_id="m2", title="M2", status=MilestoneStatus.PENDING.value, progress_contribution=0.5)
        goal.milestones = [m1, m2]
        advanced = await engine.auto_advance_milestones(goal)
        assert len(advanced) == 1
        assert advanced[0].status == MilestoneStatus.IN_PROGRESS.value

    async def test_suggest_next_milestone(self, engine: MilestoneEngine) -> None:
        goal = Goal(goal_id="s1", user_id="user1", title="Suggest", category="learning")
        m1 = GoalMilestone(milestone_id="m1", title="M1", status=MilestoneStatus.COMPLETED.value)
        m2 = GoalMilestone(milestone_id="m2", title="M2", status=MilestoneStatus.PENDING.value)
        goal.milestones = [m1, m2]
        suggested = await engine.suggest_next_milestone(goal)
        assert suggested is not None
        assert suggested.milestone_id == "m2"


# ============================================================
# Blocked Milestones Tests
# ============================================================


class TestBlockedMilestones:
    """Test blocked milestone detection."""

    async def test_detect_blocked_milestones(self, engine: MilestoneEngine) -> None:
        goal = Goal(goal_id="b1", user_id="user1", title="Blocked", category="project")
        m1 = GoalMilestone(milestone_id="m1", title="M1", status=MilestoneStatus.COMPLETED.value)
        m2 = GoalMilestone(milestone_id="m2", title="M2", status=MilestoneStatus.IN_PROGRESS.value)
        goal.milestones = [m1, m2]
        deps_map = {"m2": ["m1"]}
        blocked = await engine.detect_blocked_milestones(goal, deps_map)
        assert len(blocked) == 0  # m1 is completed, so m2 is not blocked

    async def test_detect_blocked_milestones_with_block(self, engine: MilestoneEngine) -> None:
        goal = Goal(goal_id="b2", user_id="user1", title="Blocked", category="project")
        m1 = GoalMilestone(milestone_id="m1", title="M1", status=MilestoneStatus.PENDING.value)
        m2 = GoalMilestone(milestone_id="m2", title="M2", status=MilestoneStatus.IN_PROGRESS.value)
        goal.milestones = [m1, m2]
        deps_map = {"m2": ["m1"]}
        blocked = await engine.detect_blocked_milestones(goal, deps_map)
        assert len(blocked) == 1


# ============================================================
# Completion Summary Tests
# ============================================================


class TestCompletionSummary:
    """Test completion summary generation."""

    async def test_get_completion_summary(self, engine: MilestoneEngine) -> None:
        goal = Goal(goal_id="c1", user_id="user1", title="Summary", category="learning")
        m1 = GoalMilestone(milestone_id="m1", title="M1", status=MilestoneStatus.COMPLETED.value)
        m2 = GoalMilestone(milestone_id="m2", title="M2", status=MilestoneStatus.PENDING.value)
        m3 = GoalMilestone(milestone_id="m3", title="M3", status=MilestoneStatus.BLOCKED.value)
        goal.milestones = [m1, m2, m3]
        summary = await engine.get_completion_summary(goal)
        assert summary["total"] == 3
        assert summary["by_status"][MilestoneStatus.COMPLETED.value] == 1
        assert summary["by_status"][MilestoneStatus.PENDING.value] == 1
        assert summary["by_status"][MilestoneStatus.BLOCKED.value] == 1

    async def test_get_milestone_timeline(self, engine: MilestoneEngine) -> None:
        goal = Goal(goal_id="t1", user_id="user1", title="Timeline", category="learning")
        m1 = GoalMilestone(milestone_id="m1", title="M1", deadline=str(time.time() + 86400))
        m2 = GoalMilestone(milestone_id="m2", title="M2", deadline=str(time.time() + 172800))
        goal.milestones = [m2, m1]
        timeline = await engine.get_milestone_timeline(goal)
        assert len(timeline) == 2
        assert timeline[0]["title"] == "M1"  # Earlier deadline first
