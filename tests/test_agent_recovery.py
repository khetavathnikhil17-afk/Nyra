import pytest
from agent_framework.interfaces import (
    RecoveryStrategy,
    Task,
    TaskState,
    WorkflowContext,
)
from agent_framework.recovery import RecoveryManager


@pytest.fixture
def rm():
    return RecoveryManager()


def _make_task(**kwargs) -> Task:
    defaults = {"id": "t1", "goal_id": "g1", "title": "Test task", "error": "something failed"}
    defaults.update(kwargs)
    return Task(**defaults)


def _make_context() -> WorkflowContext:
    return WorkflowContext(user_id="u1", workflow_id="wf1", goal_id="g1")


@pytest.mark.asyncio
class TestRecoveryStrategies:
    async def test_retry(self, rm):
        task = _make_task(max_retries=3)
        ctx = _make_context()
        action = await rm.handle_failure(
            task, RuntimeError("timeout"), ctx, RecoveryStrategy.RETRY,
        )
        assert action.executed is True
        assert task.retry_count == 1

    async def test_skip(self, rm):
        task = _make_task()
        ctx = _make_context()
        action = await rm.handle_failure(
            task, RuntimeError("fail"), ctx, RecoveryStrategy.SKIP,
        )
        assert action.executed is True
        assert task.state == TaskState.SKIPPED

    async def test_pause_and_notify(self, rm):
        task = _make_task()
        ctx = _make_context()
        action = await rm.handle_failure(
            task, RuntimeError("critical"), ctx, RecoveryStrategy.PAUSE_AND_NOTIFY,
        )
        assert action.executed is True
        assert task.state == TaskState.PAUSED
        assert ctx.get_variable("pause_reason") is not None

    async def test_abort(self, rm):
        task = _make_task()
        ctx = _make_context()
        action = await rm.handle_failure(
            task, RuntimeError("fatal"), ctx, RecoveryStrategy.ABORT,
        )
        assert action.executed is True
        assert task.state == TaskState.FAILED

    async def test_fallback(self, rm):
        task = _make_task(task_type="custom")
        ctx = _make_context()
        rm.register_fallback("custom", lambda t, c: "fallback_result")
        action = await rm.handle_failure(
            task, RuntimeError("fail"), ctx, RecoveryStrategy.FALLBACK,
        )
        assert action.executed is True
        assert task.result == "fallback_result"


@pytest.mark.asyncio
class TestAutoStrategy:
    async def test_auto_retry_when_retries_remaining(self, rm):
        task = _make_task(max_retries=3, retry_count=0)
        ctx = _make_context()
        action = await rm.handle_failure(task, RuntimeError("timeout"), ctx)
        assert action.strategy == RecoveryStrategy.RETRY

    async def test_auto_pause_when_retries_exhausted(self, rm):
        task = _make_task(max_retries=0, retry_count=0)
        ctx = _make_context()
        action = await rm.handle_failure(task, RuntimeError("fail"), ctx)
        assert action.strategy == RecoveryStrategy.PAUSE_AND_NOTIFY


@pytest.mark.asyncio
class TestRecoveryStats:
    async def test_stats(self, rm):
        task = _make_task()
        ctx = _make_context()
        await rm.handle_failure(task, RuntimeError("e1"), ctx, RecoveryStrategy.RETRY)
        await rm.handle_failure(task, RuntimeError("e2"), ctx, RecoveryStrategy.SKIP)
        stats = rm.get_stats()
        assert stats["total_recoveries"] == 2
