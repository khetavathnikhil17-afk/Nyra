import pytest
from agent_framework.state_machine import InvalidTransition, WorkflowStateMachine
from agent_framework.interfaces import WorkflowState


@pytest.fixture
def sm():
    return WorkflowStateMachine("wf_test")


@pytest.mark.asyncio
class TestStateMachine:
    async def test_initial_state(self, sm):
        assert sm.state == WorkflowState.IDLE

    async def test_valid_transition(self, sm):
        result = await sm.transition(WorkflowState.PLANNING)
        assert result is True
        assert sm.state == WorkflowState.PLANNING

    async def test_invalid_transition(self, sm):
        with pytest.raises(InvalidTransition):
            await sm.transition(WorkflowState.COMPLETED)

    async def test_full_lifecycle(self, sm):
        await sm.transition(WorkflowState.PLANNING)
        await sm.transition(WorkflowState.EXECUTING)
        await sm.transition(WorkflowState.COMPLETED)
        assert sm.state == WorkflowState.COMPLETED

    async def test_pause_and_resume(self, sm):
        await sm.transition(WorkflowState.PLANNING)
        await sm.transition(WorkflowState.EXECUTING)
        await sm.transition(WorkflowState.PAUSED)
        assert sm.state == WorkflowState.PAUSED
        await sm.transition(WorkflowState.EXECUTING)
        assert sm.state == WorkflowState.EXECUTING

    async def test_cancel_from_any_active(self, sm):
        await sm.transition(WorkflowState.PLANNING)
        await sm.transition(WorkflowState.CANCELLED)
        assert sm.state == WorkflowState.CANCELLED

    async def test_terminal_no_transitions(self, sm):
        await sm.transition(WorkflowState.PLANNING)
        await sm.transition(WorkflowState.EXECUTING)
        await sm.transition(WorkflowState.COMPLETED)
        assert not sm.can_transition(WorkflowState.EXECUTING)

    async def test_history_tracking(self, sm):
        await sm.transition(WorkflowState.PLANNING)
        await sm.transition(WorkflowState.EXECUTING)
        history = sm.history
        assert len(history) == 2

    async def test_reset(self, sm):
        await sm.transition(WorkflowState.PLANNING)
        sm.reset()
        assert sm.state == WorkflowState.IDLE

    async def test_stats(self, sm):
        await sm.transition(WorkflowState.PLANNING)
        stats = sm.get_stats()
        assert stats["total_transitions"] == 1
        assert stats["current_state"] == "planning"
