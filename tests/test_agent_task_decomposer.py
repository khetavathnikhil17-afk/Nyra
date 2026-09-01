import pytest
from agent_framework.interfaces import Goal, GoalPriority, Task, TaskState, TaskType
from agent_framework.task_decomposer import TaskDecomposer


@pytest.fixture
def td():
    return TaskDecomposer()


def _make_goal(**kwargs) -> Goal:
    defaults = {"user_id": "u1", "title": "Test Goal", "description": "desc"}
    defaults.update(kwargs)
    return Goal(**defaults)


@pytest.mark.asyncio
class TestDecomposition:
    async def test_decompose_generic(self, td):
        goal = _make_goal()
        tasks = await td.decompose(goal)
        assert len(tasks) >= 1
        assert tasks[0].goal_id == goal.id

    async def test_decompose_from_spec(self, td):
        goal = _make_goal()
        specs = [
            {"title": "Task 1", "type": "skill_call", "skill_name": "calc"},
            {"title": "Task 2", "type": "brain_process"},
        ]
        tasks = await td.decompose(goal, {"tasks": specs})
        assert len(tasks) == 2
        assert tasks[0].skill_name == "calc"

    async def test_decompose_with_parallel(self, td):
        goal = _make_goal()
        specs = [
            {"title": "P1", "parallel": True},
            {"title": "P2", "parallel": True},
            {"title": "S1"},
        ]
        tasks = await td.decompose(goal, {"tasks": specs})
        assert len(tasks) == 3
        p1 = next(t for t in tasks if t.title == "P1")
        assert len(p1.dependencies) >= 1


@pytest.mark.asyncio
class TestRecursiveDecomposition:
    async def test_recursive_with_subgoal(self, td):
        goal = _make_goal()
        specs = [
            {
                "title": "With subgoal",
                "type": "conditional",
                "parameters": {
                    "subgoal": {"title": "Sub", "description": "Sub desc"},
                },
            },
        ]
        tasks = await td.decompose_recursive(goal, max_depth=3)
        assert len(tasks) >= 1


@pytest.mark.asyncio
class TestParallelGroup:
    async def test_create_parallel_group(self, td):
        specs = [
            {"title": "A", "parameters": {"x": 1}},
            {"title": "B", "parameters": {"y": 2}},
        ]
        tasks = await td.create_parallel_group("g1", specs)
        assert len(tasks) == 2
        for t in tasks:
            assert len(t.dependencies) == 1


@pytest.mark.asyncio
class TestTaskRetrieval:
    async def test_get_task(self, td):
        goal = _make_goal()
        tasks = await td.decompose(goal)
        retrieved = await td.get_task(tasks[0].id)
        assert retrieved is not None

    async def test_get_tasks_for_goal(self, td):
        goal = _make_goal()
        await td.decompose(goal)
        tasks = await td.get_tasks_for_goal(goal.id)
        assert len(tasks) >= 1

    async def test_get_ready_tasks(self, td):
        goal = _make_goal()
        specs = [
            {"title": "T1", "type": "skill_call"},
            {"title": "T2", "type": "skill_call"},
        ]
        await td.decompose(goal, {"tasks": specs})
        ready = await td.get_ready_tasks(goal.id)
        assert len(ready) >= 1


@pytest.mark.asyncio
class TestDependencyGraph:
    async def test_dependency_graph(self, td):
        goal = _make_goal()
        specs = [
            {"title": "T1"},
            {"title": "T2"},
        ]
        await td.decompose(goal, {"tasks": specs})
        graph = await td.get_dependency_graph(goal.id)
        assert len(graph) >= 2
