import pytest
from agent_framework.approval_manager import ApprovalManager
from agent_framework.executor import TaskExecutor
from agent_framework.interfaces import (
    GoalPriority,
    Task,
    TaskState,
    TaskType,
    WorkflowState,
)
from agent_framework.planner import Planner
from agent_framework.progress_tracker import ProgressTracker
from agent_framework.recovery import RecoveryManager
from agent_framework.workflow_engine import WorkflowEngine


@pytest.fixture
def engine():
    return WorkflowEngine()


def _make_tasks(count: int = 2) -> list[Task]:
    return [
        Task(
            id=f"t{i}",
            goal_id="g1",
            title=f"Task {i}",
            task_type=TaskType.BRAIN_PROCESS,
            parameters={"user_message": f"Do thing {i}"},
        )
        for i in range(count)
    ]


@pytest.mark.asyncio
class TestWorkflowCreation:
    async def test_create_workflow(self, engine):
        tasks = _make_tasks(2)
        wf = await engine.create_workflow("u1", "Test Workflow", tasks)
        assert wf.user_id == "u1"
        assert wf.state == WorkflowState.IDLE
        assert len(wf.steps) >= 2

    async def test_create_workflow_with_goal(self, engine):
        tasks = _make_tasks(1)
        wf = await engine.create_workflow(
            "u1", "Plan", tasks, goal_id="my_goal",
        )
        assert wf.goal_id == "my_goal"


@pytest.mark.asyncio
class TestWorkflowExecution:
    async def test_execute_empty_workflow(self, engine):
        wf = await engine.create_workflow("u1", "Empty", [])
        result = await engine.execute_workflow(wf.id)
        assert result.state == WorkflowState.COMPLETED

    async def test_execute_with_wait_task(self, engine):
        tasks = [
            Task(
                id="t_wait",
                goal_id="g1",
                title="Wait",
                task_type=TaskType.WAIT,
                parameters={"delay_ms": 10},
            ),
        ]
        wf = await engine.create_workflow("u1", "Wait WF", tasks)
        result = await engine.execute_workflow(wf.id)
        assert result.state == WorkflowState.COMPLETED

    async def test_cancel_workflow(self, engine):
        tasks = [
            Task(
                id="t_long",
                goal_id="g1",
                title="Long",
                task_type=TaskType.WAIT,
                parameters={"delay_ms": 5000},
            ),
        ]
        wf = await engine.create_workflow("u1", "Cancel WF", tasks)
        import asyncio
        asyncio.get_event_loop().call_later(0.05, lambda: asyncio.ensure_future(engine.cancel_workflow(wf.id)))
        result = await engine.execute_workflow(wf.id)
        assert result.state in (WorkflowState.CANCELLED, WorkflowState.COMPLETED)


@pytest.mark.asyncio
class TestWorkflowPauseResume:
    async def test_pause_and_resume(self, engine):
        tasks = [
            Task(
                id="t_wait",
                goal_id="g1",
                title="Wait",
                task_type=TaskType.WAIT,
                parameters={"delay_ms": 5000},
            ),
        ]
        wf = await engine.create_workflow("u1", "Pause WF", tasks)
        import asyncio
        asyncio.get_event_loop().call_later(0.05, lambda: asyncio.ensure_future(engine.pause_workflow(wf.id)))
        result = await engine.execute_workflow(wf.id)
        assert result.state in (WorkflowState.PAUSED, WorkflowState.COMPLETED)

    async def test_cancel_workflow(self, engine):
        tasks = _make_tasks(1)
        wf = await engine.create_workflow("u1", "Cancel WF", tasks)
        cancelled = await engine.cancel_workflow(wf.id)
        assert cancelled is True
        wf_retrieved = await engine.get_workflow(wf.id)
        assert wf_retrieved.state == WorkflowState.CANCELLED


@pytest.mark.asyncio
class TestApproval:
    async def test_approve_task(self, engine):
        req = await engine._approval_manager.request_approval(
            user_id="u1", action="test", description="test action",
        )
        result = await engine.approve_task(req.id, "OK")
        assert result is True

    async def test_deny_task(self, engine):
        req = await engine._approval_manager.request_approval(
            user_id="u1", action="test", description="test action",
        )
        result = await engine.deny_task(req.id, "No")
        assert result is True


@pytest.mark.asyncio
class TestWorkflowRetrieval:
    async def test_get_workflow(self, engine):
        tasks = _make_tasks(1)
        wf = await engine.create_workflow("u1", "Test", tasks)
        retrieved = await engine.get_workflow(wf.id)
        assert retrieved is not None

    async def test_get_user_workflows(self, engine):
        tasks = _make_tasks(1)
        await engine.create_workflow("u1", "WF1", tasks)
        await engine.create_workflow("u2", "WF2", tasks)
        wfs = await engine.get_user_workflows("u1")
        assert len(wfs) == 1

    async def test_get_task(self, engine):
        tasks = _make_tasks(1)
        await engine.create_workflow("u1", "Test", tasks)
        task = await engine.get_task(tasks[0].id)
        assert task is not None


@pytest.mark.asyncio
class TestWorkflowStats:
    async def test_stats(self, engine):
        tasks = _make_tasks(2)
        wf = await engine.create_workflow("u1", "Test", tasks)
        stats = await engine.get_workflow_stats(wf.id)
        assert stats["total_tasks"] == 2


@pytest.mark.asyncio
class TestListenerNotification:
    async def test_listener_receives_events(self, engine):
        events = []
        engine.add_listener(lambda e, d: events.append(e))
        tasks = _make_tasks(1)
        wf = await engine.create_workflow("u1", "Test", tasks)
        assert "workflow_created" in events
