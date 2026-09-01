"""Comprehensive tests for the Goal Engine — core CRUD, dependencies, search, and bulk operations."""

from __future__ import annotations

import time
import uuid

import pytest

from brain.exceptions import GoalError, MilestoneError
from brain.goal_engine import GoalEngine
from brain.interfaces import (
    Goal,
    GoalCategory,
    GoalDependency,
    GoalMilestone,
    GoalStatus,
    MilestoneStatus,
)


@pytest.fixture
def engine() -> GoalEngine:
    return GoalEngine()


@pytest.fixture
def sample_goal() -> Goal:
    return Goal(
        goal_id=str(uuid.uuid4()),
        user_id="user1",
        title="Learn Python",
        description="Master Python programming",
        category=GoalCategory.LEARNING.value,
        priority=4,
        status=GoalStatus.ACTIVE.value,
        estimated_duration_days=90,
        difficulty=0.6,
        progress_percentage=0.0,
        emotional_importance=0.8,
        confidence_score=0.7,
        motivation_score=0.7,
        created_at=time.time(),
    )


@pytest.fixture
def sample_milestone() -> GoalMilestone:
    return GoalMilestone(
        milestone_id=str(uuid.uuid4()),
        title="Complete basics",
        description="Learn variables and control flow",
        status=MilestoneStatus.PENDING.value,
        progress_contribution=0.3,
    )


# ============================================================
# Goal CRUD Tests
# ============================================================


class TestGoalCRUD:
    """Test core goal CRUD operations."""

    async def test_create_goal(self, engine: GoalEngine, sample_goal: Goal) -> None:
        result = await engine.create_goal(sample_goal)
        assert result.goal_id == sample_goal.goal_id
        assert result.title == "Learn Python"
        assert result.user_id == "user1"
        assert result.status == GoalStatus.ACTIVE.value

    async def test_create_goal_auto_id(self, engine: GoalEngine) -> None:
        goal = Goal(user_id="user1", title="Test Goal")
        result = await engine.create_goal(goal)
        assert result.goal_id != ""

    async def test_create_goal_requires_user_id(self, engine: GoalEngine) -> None:
        goal = Goal(title="No User Goal")
        with pytest.raises(GoalError):
            await engine.create_goal(goal)

    async def test_get_goal(self, engine: GoalEngine, sample_goal: Goal) -> None:
        await engine.create_goal(sample_goal)
        result = await engine.get_goal(sample_goal.goal_id)
        assert result is not None
        assert result.title == "Learn Python"

    async def test_get_goal_not_found(self, engine: GoalEngine) -> None:
        result = await engine.get_goal("nonexistent")
        assert result is None

    async def test_get_goals(self, engine: GoalEngine, sample_goal: Goal) -> None:
        await engine.create_goal(sample_goal)
        goals = await engine.get_goals("user1")
        assert len(goals) == 1

    async def test_get_goals_by_status(self, engine: GoalEngine, sample_goal: Goal) -> None:
        await engine.create_goal(sample_goal)
        goals = await engine.get_goals("user1", status=GoalStatus.ACTIVE.value)
        assert len(goals) == 1
        goals = await engine.get_goals("user1", status=GoalStatus.COMPLETED.value)
        assert len(goals) == 0

    async def test_update_goal(self, engine: GoalEngine, sample_goal: Goal) -> None:
        await engine.create_goal(sample_goal)
        sample_goal.title = "Learn Advanced Python"
        result = await engine.update_goal(sample_goal)
        assert result.title == "Learn Advanced Python"

    async def test_update_goal_not_found(self, engine: GoalEngine) -> None:
        goal = Goal(goal_id="nonexistent", user_id="user1")
        with pytest.raises(GoalError):
            await engine.update_goal(goal)

    async def test_delete_goal(self, engine: GoalEngine, sample_goal: Goal) -> None:
        await engine.create_goal(sample_goal)
        result = await engine.delete_goal(sample_goal.goal_id)
        assert result is True
        assert await engine.get_goal(sample_goal.goal_id) is None

    async def test_delete_goal_not_found(self, engine: GoalEngine) -> None:
        result = await engine.delete_goal("nonexistent")
        assert result is False


# ============================================================
# Progress Tests
# ============================================================


class TestProgress:
    """Test progress update operations."""

    async def test_update_progress(self, engine: GoalEngine, sample_goal: Goal) -> None:
        await engine.create_goal(sample_goal)
        result = await engine.update_progress(sample_goal.goal_id, 0.5)
        assert result.progress_percentage == 0.5

    async def test_update_progress_clamps(self, engine: GoalEngine, sample_goal: Goal) -> None:
        await engine.create_goal(sample_goal)
        result = await engine.update_progress(sample_goal.goal_id, 1.5)
        assert result.progress_percentage == 1.0

    async def test_update_progress_negative_clamps(self, engine: GoalEngine, sample_goal: Goal) -> None:
        await engine.create_goal(sample_goal)
        result = await engine.update_progress(sample_goal.goal_id, -0.5)
        assert result.progress_percentage == 0.0

    async def test_auto_complete_at_100(self, engine: GoalEngine, sample_goal: Goal) -> None:
        await engine.create_goal(sample_goal)
        result = await engine.update_progress(sample_goal.goal_id, 1.0)
        assert result.status == GoalStatus.COMPLETED.value
        assert result.completed_at is not None

    async def test_update_progress_not_found(self, engine: GoalEngine) -> None:
        with pytest.raises(GoalError):
            await engine.update_progress("nonexistent", 0.5)


# ============================================================
# Milestone Tests
# ============================================================


class TestMilestones:
    """Test milestone operations."""

    async def test_add_milestone(self, engine: GoalEngine, sample_goal: Goal, sample_milestone: GoalMilestone) -> None:
        await engine.create_goal(sample_goal)
        result = await engine.add_milestone(sample_goal.goal_id, sample_milestone)
        assert len(result.milestones) == 1

    async def test_complete_milestone(self, engine: GoalEngine, sample_goal: Goal, sample_milestone: GoalMilestone) -> None:
        await engine.create_goal(sample_goal)
        await engine.add_milestone(sample_goal.goal_id, sample_milestone)
        result = await engine.complete_milestone(sample_goal.goal_id, sample_milestone.milestone_id)
        assert result.milestones[0].status == MilestoneStatus.COMPLETED.value

    async def test_complete_milestone_recalculates_progress(self, engine: GoalEngine, sample_goal: Goal) -> None:
        await engine.create_goal(sample_goal)
        m1 = GoalMilestone(milestone_id="m1", title="M1", progress_contribution=0.5, status=MilestoneStatus.PENDING.value)
        m2 = GoalMilestone(milestone_id="m2", title="M2", progress_contribution=0.5, status=MilestoneStatus.PENDING.value)
        await engine.add_milestone(sample_goal.goal_id, m1)
        await engine.add_milestone(sample_goal.goal_id, m2)
        result = await engine.complete_milestone(sample_goal.goal_id, "m1")
        assert abs(result.progress_percentage - 0.5) < 0.01

    async def test_update_milestone_status(self, engine: GoalEngine, sample_goal: Goal, sample_milestone: GoalMilestone) -> None:
        await engine.create_goal(sample_goal)
        await engine.add_milestone(sample_goal.goal_id, sample_milestone)
        result = await engine.update_milestone_status(
            sample_goal.goal_id, sample_milestone.milestone_id, MilestoneStatus.IN_PROGRESS.value
        )
        assert result.milestones[0].status == MilestoneStatus.IN_PROGRESS.value

    async def test_get_pending_milestones(self, engine: GoalEngine, sample_goal: Goal) -> None:
        await engine.create_goal(sample_goal)
        m1 = GoalMilestone(milestone_id="m1", title="M1", status=MilestoneStatus.PENDING.value)
        m2 = GoalMilestone(milestone_id="m2", title="M2", status=MilestoneStatus.COMPLETED.value)
        await engine.add_milestone(sample_goal.goal_id, m1)
        await engine.add_milestone(sample_goal.goal_id, m2)
        pending = await engine.get_pending_milestones(sample_goal.goal_id)
        assert len(pending) == 1

    async def test_get_completed_milestones(self, engine: GoalEngine, sample_goal: Goal) -> None:
        await engine.create_goal(sample_goal)
        m1 = GoalMilestone(milestone_id="m1", title="M1", status=MilestoneStatus.COMPLETED.value)
        await engine.add_milestone(sample_goal.goal_id, m1)
        completed = await engine.get_completed_milestones(sample_goal.goal_id)
        assert len(completed) == 1


# ============================================================
# Dependency Tests
# ============================================================


class TestDependencies:
    """Test goal dependency operations."""

    async def test_add_dependency(self, engine: GoalEngine) -> None:
        g1 = Goal(goal_id="g1", user_id="user1", title="Goal 1")
        g2 = Goal(goal_id="g2", user_id="user1", title="Goal 2")
        await engine.create_goal(g1)
        await engine.create_goal(g2)
        result = await engine.add_dependency("g2", "g1")
        assert "g1" in result.dependencies

    async def test_remove_dependency(self, engine: GoalEngine) -> None:
        g1 = Goal(goal_id="g1", user_id="user1", title="Goal 1", dependencies=["g2"])
        await engine.create_goal(g1)
        result = await engine.remove_dependency("g1", "g2")
        assert "g2" not in result.dependencies

    async def test_resolve_dependencies(self, engine: GoalEngine) -> None:
        g1 = Goal(goal_id="g1", user_id="user1", title="Goal 1")
        g2 = Goal(goal_id="g2", user_id="user1", title="Goal 2", dependencies=["g1"])
        await engine.create_goal(g1)
        await engine.create_goal(g2)
        blocked = await engine.resolve_dependencies("g2")
        assert "g1" in blocked

    async def test_resolve_dependencies_completed(self, engine: GoalEngine) -> None:
        g1 = Goal(goal_id="g1", user_id="user1", title="Goal 1", status=GoalStatus.COMPLETED.value)
        g2 = Goal(goal_id="g2", user_id="user1", title="Goal 2", dependencies=["g1"])
        await engine.create_goal(g1)
        await engine.create_goal(g2)
        blocked = await engine.resolve_dependencies("g2")
        assert "g1" not in blocked

    async def test_get_goal_dependencies(self, engine: GoalEngine) -> None:
        g1 = Goal(goal_id="g1", user_id="user1", title="Goal 1", dependencies=["g2", "g3"])
        await engine.create_goal(g1)
        deps = await engine.get_goal_dependencies("g1")
        assert len(deps) == 2

    async def test_add_dependency_not_found(self, engine: GoalEngine) -> None:
        with pytest.raises(GoalError):
            await engine.add_dependency("nonexistent", "g1")


# ============================================================
# Search and Filter Tests
# ============================================================


class TestSearchAndFilter:
    """Test search and filtering operations."""

    async def test_search_goals(self, engine: GoalEngine) -> None:
        g1 = Goal(goal_id="g1", user_id="user1", title="Learn Python", description="Master Python")
        g2 = Goal(goal_id="g2", user_id="user1", title="Learn JavaScript", description="Master JS")
        await engine.create_goal(g1)
        await engine.create_goal(g2)
        results = await engine.search_goals("user1", "python")
        assert len(results) == 1
        assert results[0].title == "Learn Python"

    async def test_get_goals_by_category(self, engine: GoalEngine) -> None:
        g1 = Goal(goal_id="g1", user_id="user1", title="Learn Python", category=GoalCategory.LEARNING.value)
        g2 = Goal(goal_id="g2", user_id="user1", title="Run Marathon", category=GoalCategory.FITNESS.value)
        await engine.create_goal(g1)
        await engine.create_goal(g2)
        learning = await engine.get_goals_by_category("user1", GoalCategory.LEARNING.value)
        assert len(learning) == 1

    async def test_get_high_priority_goals(self, engine: GoalEngine) -> None:
        g1 = Goal(goal_id="g1", user_id="user1", title="Low", priority=2)
        g2 = Goal(goal_id="g2", user_id="user1", title="High", priority=5)
        await engine.create_goal(g1)
        await engine.create_goal(g2)
        high = await engine.get_high_priority_goals("user1", min_priority=4)
        assert len(high) == 1
        assert high[0].title == "High"

    async def test_get_overdue_goals(self, engine: GoalEngine) -> None:
        past_deadline = str(time.time() - 86400)
        g1 = Goal(goal_id="g1", user_id="user1", title="Overdue", deadline=past_deadline)
        await engine.create_goal(g1)
        overdue = await engine.get_overdue_goals("user1")
        assert len(overdue) == 1

    async def test_get_stalled_goals(self, engine: GoalEngine) -> None:
        old_time = time.time() - (20 * 86400)
        g1 = Goal(goal_id="g1", user_id="user1", title="Stalled", last_interaction=old_time)
        await engine.create_goal(g1)
        stalled = await engine.get_stalled_goals("user1", days_threshold=14)
        assert len(stalled) == 1


# ============================================================
# Bulk Operations Tests
# ============================================================


class TestBulkOperations:
    """Test bulk operations."""

    async def test_bulk_update_status(self, engine: GoalEngine) -> None:
        g1 = Goal(goal_id="g1", user_id="user1", title="Goal 1")
        g2 = Goal(goal_id="g2", user_id="user1", title="Goal 2")
        await engine.create_goal(g1)
        await engine.create_goal(g2)
        updated = await engine.bulk_update_status(["g1", "g2"], GoalStatus.COMPLETED.value)
        assert updated == 2
        goals = await engine.get_goals("user1")
        assert all(g.status == GoalStatus.COMPLETED.value for g in goals)

    async def test_bulk_update_nonexistent(self, engine: GoalEngine) -> None:
        updated = await engine.bulk_update_status(["nonexistent"], GoalStatus.COMPLETED.value)
        assert updated == 0


# ============================================================
# Archive and Recalculate Tests
# ============================================================


class TestArchiveAndRecalculate:
    """Test archive and recalculation operations."""

    async def test_archive_completed_goals(self, engine: GoalEngine) -> None:
        g1 = Goal(goal_id="g1", user_id="user1", title="Done", status=GoalStatus.COMPLETED.value)
        g2 = Goal(goal_id="g2", user_id="user1", title="Active", status=GoalStatus.ACTIVE.value)
        await engine.create_goal(g1)
        await engine.create_goal(g2)
        archived = await engine.archive_completed_goals("user1")
        assert archived == 1

    async def test_recalculate_all_progress(self, engine: GoalEngine) -> None:
        g1 = Goal(goal_id="g1", user_id="user1", title="Goal 1")
        m1 = GoalMilestone(milestone_id="m1", title="M1", progress_contribution=0.5, status=MilestoneStatus.COMPLETED.value)
        await engine.create_goal(g1)
        await engine.add_milestone("g1", m1)
        updated = await engine.recalculate_all_progress("user1")
        assert updated >= 1


# ============================================================
# Serialization Tests
# ============================================================


class TestSerialization:
    """Test serialization and deserialization."""

    async def test_to_dict(self, engine: GoalEngine, sample_goal: Goal) -> None:
        await engine.create_goal(sample_goal)
        data = engine.to_dict()
        assert sample_goal.goal_id in data
        assert data[sample_goal.goal_id]["title"] == "Learn Python"

    async def test_from_dict(self, engine: GoalEngine) -> None:
        data = {
            "g1": {
                "goal_id": "g1",
                "user_id": "user1",
                "title": "Test Goal",
                "description": "Test",
                "category": "learning",
                "priority": 3,
                "status": "active",
                "deadline": None,
                "estimated_duration_days": 30,
                "difficulty": 0.5,
                "progress_percentage": 0.0,
                "milestones": [],
                "dependencies": [],
                "related_memory_ids": [],
                "related_timeline_events": [],
                "related_people": [],
                "related_conversations": [],
                "emotional_importance": 0.5,
                "confidence_score": 0.5,
                "motivation_score": 0.5,
                "last_interaction": 0.0,
                "created_at": 1000.0,
                "completed_at": None,
                "metadata": {},
            }
        }
        engine.from_dict(data)
        goal = await engine.get_goal("g1")
        assert goal is not None
        assert goal.title == "Test Goal"

    async def test_link_memory(self, engine: GoalEngine, sample_goal: Goal) -> None:
        await engine.create_goal(sample_goal)
        result = await engine.link_memory(sample_goal.goal_id, "mem1")
        assert "mem1" in result.related_memory_ids

    async def test_link_conversation(self, engine: GoalEngine, sample_goal: Goal) -> None:
        await engine.create_goal(sample_goal)
        result = await engine.link_conversation(sample_goal.goal_id, "conv1")
        assert "conv1" in result.related_conversations
