import pytest
from agent_framework.interfaces import WorkflowState
from agent_framework.progress_tracker import ProgressTracker


@pytest.fixture
def pt():
    return ProgressTracker()


@pytest.mark.asyncio
class TestProgressTracking:
    async def test_start_tracking(self, pt):
        pt.start_tracking("wf1")
        elapsed = pt.get_elapsed_ms("wf1")
        assert elapsed >= 0

    async def test_record_step(self, pt):
        pt.start_tracking("wf1")
        pt.record_step_start("wf1", "s1")
        elapsed = pt.record_step_complete("wf1", "s1")
        assert elapsed >= 0

    async def test_update_progress(self, pt):
        pt.start_tracking("wf1")
        update = await pt.update_progress(
            workflow_id="wf1",
            current_step=1,
            total_steps=5,
            completed_steps=1,
            state=WorkflowState.EXECUTING,
        )
        assert update.current_step == 1
        assert update.total_steps == 5

    async def test_get_latest_update(self, pt):
        pt.start_tracking("wf1")
        await pt.update_progress("wf1", 1, 3, 1)
        await pt.update_progress("wf1", 2, 3, 2)
        latest = pt.get_latest_update("wf1")
        assert latest.current_step == 2

    async def test_summary(self, pt):
        pt.start_tracking("wf1")
        await pt.update_progress("wf1", 1, 3, 1)
        summary = pt.get_summary("wf1")
        assert summary["has_data"] is True
        assert summary["total_steps"] == 3

    async def test_empty_summary(self, pt):
        summary = pt.get_summary("wf_nonexistent")
        assert summary["has_data"] is False
