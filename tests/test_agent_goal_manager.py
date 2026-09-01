import pytest
from agent_framework.goal_manager import GoalManager
from agent_framework.interfaces import Goal, GoalPriority, GoalState


@pytest.fixture
def gm():
    return GoalManager()


@pytest.mark.asyncio
class TestGoalCRUD:
    async def test_create_goal(self, gm):
        goal = await gm.create_goal("u1", "Test Goal", "Description")
        assert goal.user_id == "u1"
        assert goal.title == "Test Goal"
        assert goal.state == GoalState.DRAFT

    async def test_get_goal(self, gm):
        goal = await gm.create_goal("u1", "Test")
        retrieved = await gm.get_goal(goal.id)
        assert retrieved is not None
        assert retrieved.title == "Test"

    async def test_get_nonexistent_goal(self, gm):
        result = await gm.get_goal("nonexistent")
        assert result is None

    async def test_update_goal(self, gm):
        goal = await gm.create_goal("u1", "Original")
        goal.title = "Updated"
        result = await gm.update_goal(goal)
        assert result is True
        retrieved = await gm.get_goal(goal.id)
        assert retrieved.title == "Updated"


@pytest.mark.asyncio
class TestGoalLifecycle:
    async def test_activate_goal(self, gm):
        goal = await gm.create_goal("u1", "Test")
        result = await gm.activate_goal(goal.id)
        assert result is True
        retrieved = await gm.get_goal(goal.id)
        assert retrieved.state == GoalState.ACTIVE

    async def test_activate_with_unmet_dependency(self, gm):
        dep = await gm.create_goal("u1", "Dep")
        goal = await gm.create_goal("u1", "Test", dependencies=[dep.id])
        result = await gm.activate_goal(goal.id)
        assert result is False

    async def test_activate_with_met_dependency(self, gm):
        dep = await gm.create_goal("u1", "Dep")
        await gm.activate_goal(dep.id)
        await gm.complete_goal(dep.id)
        goal = await gm.create_goal("u1", "Test", dependencies=[dep.id])
        result = await gm.activate_goal(goal.id)
        assert result is True

    async def test_complete_goal(self, gm):
        goal = await gm.create_goal("u1", "Test")
        await gm.activate_goal(goal.id)
        result = await gm.complete_goal(goal.id, "done")
        assert result is True
        retrieved = await gm.get_goal(goal.id)
        assert retrieved.state == GoalState.COMPLETED
        assert retrieved.result == "done"

    async def test_fail_goal(self, gm):
        goal = await gm.create_goal("u1", "Test")
        await gm.activate_goal(goal.id)
        result = await gm.fail_goal(goal.id, "error")
        assert result is True
        retrieved = await gm.get_goal(goal.id)
        assert retrieved.state == GoalState.FAILED

    async def test_cancel_goal(self, gm):
        goal = await gm.create_goal("u1", "Test")
        result = await gm.cancel_goal(goal.id)
        assert result is True
        retrieved = await gm.get_goal(goal.id)
        assert retrieved.state == GoalState.CANCELLED

    async def test_cancel_cascades_to_children(self, gm):
        parent = await gm.create_goal("u1", "Parent")
        child = await gm.create_goal("u1", "Child", parent_goal_id=parent.id)
        await gm.cancel_goal(parent.id)
        child_retrieved = await gm.get_goal(child.id)
        assert child_retrieved.state == GoalState.CANCELLED

    async def test_pause_and_resume(self, gm):
        goal = await gm.create_goal("u1", "Test")
        await gm.activate_goal(goal.id)
        await gm.pause_goal(goal.id)
        retrieved = await gm.get_goal(goal.id)
        assert retrieved.state == GoalState.PAUSED
        await gm.resume_goal(goal.id)
        retrieved = await gm.get_goal(goal.id)
        assert retrieved.state == GoalState.ACTIVE


@pytest.mark.asyncio
class TestGoalPrioritization:
    async def test_prioritize(self, gm):
        goal = await gm.create_goal("u1", "Test", GoalPriority.LOW)
        await gm.prioritize(goal.id, GoalPriority.HIGH)
        retrieved = await gm.get_goal(goal.id)
        assert retrieved.priority == GoalPriority.HIGH

    async def test_user_goals_sorted_by_priority(self, gm):
        await gm.create_goal("u1", "Low", priority=GoalPriority.LOW)
        await gm.create_goal("u1", "High", priority=GoalPriority.HIGH)
        goals = await gm.get_user_goals("u1")
        assert goals[0].priority == GoalPriority.HIGH


@pytest.mark.asyncio
class TestGoalDependencies:
    async def test_add_task_to_goal(self, gm):
        goal = await gm.create_goal("u1", "Test")
        await gm.add_task_to_goal(goal.id, "task_1")
        retrieved = await gm.get_goal(goal.id)
        assert "task_1" in retrieved.task_ids

    async def test_check_dependencies_met(self, gm):
        dep = await gm.create_goal("u1", "Dep")
        await gm.activate_goal(dep.id)
        await gm.complete_goal(dep.id)
        goal = await gm.create_goal("u1", "Test", dependencies=[dep.id])
        result = await gm.check_dependencies(goal.id)
        assert result is True

    async def test_check_dependencies_not_met(self, gm):
        dep = await gm.create_goal("u1", "Dep")
        goal = await gm.create_goal("u1", "Test", dependencies=[dep.id])
        result = await gm.check_dependencies(goal.id)
        assert result is False


@pytest.mark.asyncio
class TestGoalHistory:
    async def test_history_tracks_events(self, gm):
        goal = await gm.create_goal("u1", "Test")
        await gm.activate_goal(goal.id)
        await gm.complete_goal(goal.id)
        history = await gm.get_history("u1")
        events = [h["event"] for h in history]
        assert "created" in events
        assert "activated" in events
        assert "completed" in events


@pytest.mark.asyncio
class TestGoalStats:
    async def test_stats(self, gm):
        await gm.create_goal("u1", "G1")
        await gm.create_goal("u1", "G2")
        stats = await gm.get_stats("u1")
        assert stats["total_goals"] == 2
