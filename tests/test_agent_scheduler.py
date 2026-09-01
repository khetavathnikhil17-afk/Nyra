import pytest
from agent_framework.scheduler import Scheduler


@pytest.fixture
def sched():
    return Scheduler()


@pytest.mark.asyncio
class TestScheduler:
    async def test_schedule_entry(self, sched):
        entry = await sched.schedule("wf1", "test_action", delay_seconds=1.0)
        assert entry.workflow_id == "wf1"
        assert entry.action == "test_action"
        assert entry.cancelled is False

    async def test_cancel_entry(self, sched):
        entry = await sched.schedule("wf1", "test_action", delay_seconds=1.0)
        result = await sched.cancel(entry.id)
        assert result is True
        retrieved = await sched.get_entry(entry.id)
        assert retrieved.cancelled is True

    async def test_cancel_workflow(self, sched):
        await sched.schedule("wf1", "a1", delay_seconds=1.0)
        await sched.schedule("wf1", "a2", delay_seconds=1.0)
        cancelled = await sched.cancel_workflow("wf1")
        assert cancelled == 2

    async def test_get_entries(self, sched):
        await sched.schedule("wf1", "a1", delay_seconds=1.0)
        await sched.schedule("wf2", "a2", delay_seconds=1.0)
        entries = await sched.get_entries("wf1")
        assert len(entries) == 1

    async def test_callback_execution(self, sched):
        results = []
        sched.register_callback("test_action", lambda e: results.append(e.id))
        entry = await sched.schedule("wf1", "test_action", delay_seconds=0.0)
        executed = await sched.check_and_execute()
        assert len(executed) == 1
        assert len(results) == 1

    async def test_recurring_execution(self, sched):
        count = []
        sched.register_callback("counter", lambda e: count.append(1))
        entry = await sched.schedule(
            "wf1", "counter", delay_seconds=0.0,
            recurring=True, interval_seconds=0.0, max_occurrences=3,
        )
        await sched.check_and_execute()
        await sched.check_and_execute()
        await sched.check_and_execute()
        assert len(count) == 3

    async def test_stats(self, sched):
        await sched.schedule("wf1", "a1", delay_seconds=1.0)
        stats = sched.get_stats()
        assert stats["total_entries"] == 1
