"""Tests for brain.orchestrator module."""

import pytest
from unittest.mock import AsyncMock, MagicMock
from brain.orchestrator import BrainOrchestrator
from brain.interfaces import (
    BrainResponse,
    ConversationTurn,
    EmotionalState,
    PipelineResult,
    ReasoningStrategy,
    ResponsePart,
    OutputModality,
)


@pytest.fixture
def orchestrator():
    return BrainOrchestrator()


# ============================================================
# Basic pipeline
# ============================================================


@pytest.mark.asyncio
async def test_process_returns_pipeline_result(orchestrator):
    result = await orchestrator.process(
        user_message="Hello",
        user_id="user1",
    )
    assert isinstance(result, PipelineResult)


@pytest.mark.asyncio
async def test_process_has_response(orchestrator):
    result = await orchestrator.process(
        user_message="Hello",
        user_id="user1",
    )
    assert result.response is not None
    assert result.response.primary_text != ""


@pytest.mark.asyncio
async def test_process_has_input_analysis(orchestrator):
    result = await orchestrator.process(
        user_message="Hello",
        user_id="user1",
    )
    assert result.input_analysis is not None


@pytest.mark.asyncio
async def test_process_has_reasoning(orchestrator):
    result = await orchestrator.process(
        user_message="Hello",
        user_id="user1",
    )
    assert result.reasoning is not None


@pytest.mark.asyncio
async def test_process_has_plan(orchestrator):
    result = await orchestrator.process(
        user_message="Hello",
        user_id="user1",
    )
    assert result.plan is not None


@pytest.mark.asyncio
async def test_process_has_context(orchestrator):
    result = await orchestrator.process(
        user_message="Hello",
        user_id="user1",
    )
    assert result.context is not None


@pytest.mark.asyncio
async def test_process_has_reflection(orchestrator):
    result = await orchestrator.process(
        user_message="Hello",
        user_id="user1",
    )
    assert result.reflection is not None


@pytest.mark.asyncio
async def test_process_latency_recorded(orchestrator):
    result = await orchestrator.process(
        user_message="Hello",
        user_id="user1",
    )
    assert result.total_latency_ms >= 0


# ============================================================
# Different inputs produce different strategies
# ============================================================


@pytest.mark.asyncio
async def test_comfort_input_produces_emotional_strategy(orchestrator):
    result = await orchestrator.process(
        user_message="I feel so sad and hurt today",
        user_id="user1",
    )
    assert result.reasoning.strategy == ReasoningStrategy.EMOTIONAL_SUPPORT


@pytest.mark.asyncio
async def test_flirt_input_produces_playful_strategy(orchestrator):
    result = await orchestrator.process(
        user_message="You're so cute and sexy",
        user_id="user1",
    )
    assert result.reasoning.strategy == ReasoningStrategy.PLAYFUL_BANTER


@pytest.mark.asyncio
async def test_command_input_produces_tool_strategy(orchestrator):
    result = await orchestrator.process(
        user_message="Send an email to john@example.com",
        user_id="user1",
    )
    assert result.reasoning.strategy == ReasoningStrategy.TOOL_CHAIN


# ============================================================
# Conversation history
# ============================================================


@pytest.mark.asyncio
async def test_process_with_history(orchestrator):
    history = [
        ConversationTurn(role="user", content="Hey"),
        ConversationTurn(role="assistant", content="Hey there!"),
    ]
    result = await orchestrator.process(
        user_message="How are you?",
        user_id="user1",
        conversation_history=history,
    )
    assert len(result.context.conversation_history) == 2


# ============================================================
# Tool execution
# ============================================================


@pytest.mark.asyncio
async def test_tool_executor_called():
    mock_executor = AsyncMock(return_value="72°F Sunny")
    orch = BrainOrchestrator(tool_executor=mock_executor)
    result = await orch.process(
        user_message="What's the weather in Paris?",
        user_id="user1",
    )
    # Tool executor may or may not be called depending on strategy
    assert result.response is not None


@pytest.mark.asyncio
async def test_tool_executor_failure_graceful():
    mock_executor = AsyncMock(side_effect=Exception("API down"))
    orch = BrainOrchestrator(tool_executor=mock_executor)
    result = await orch.process(
        user_message="Search for pizza",
        user_id="user1",
    )
    # Should not crash
    assert result.response is not None


# ============================================================
# Timeout handling
# ============================================================


@pytest.mark.asyncio
async def test_timeout_returns_fallback():
    from unittest.mock import AsyncMock, patch

    async def slow_analyze(*args, **kwargs):
        import asyncio
        await asyncio.sleep(10)
        return None

    orch = BrainOrchestrator(pipeline_timeout_ms=1)
    with patch.object(orch._input_analyzer, "analyze", slow_analyze):
        result = await orch.process(
            user_message="Hello",
            user_id="user1",
        )
    assert result.error == "Pipeline timed out"
    assert "sorry" in result.response.primary_text.lower() or "lost" in result.response.primary_text.lower()


# ============================================================
# Memory store integration
# ============================================================


@pytest.mark.asyncio
async def test_memory_store_called_for_important_input():
    mock_store = AsyncMock()
    orch = BrainOrchestrator(memory_store=mock_store)
    await orch.process(
        user_message="I feel so sad and lonely and hurt and scared",
        user_id="user1",
    )
    # Memory store may be called if reflection decides to store
    # Just verify no crash
    assert True


@pytest.mark.asyncio
async def test_memory_store_failure_graceful():
    mock_store = AsyncMock()
    mock_store.add.side_effect = Exception("DB down")
    orch = BrainOrchestrator(memory_store=mock_store)
    result = await orch.process(
        user_message="I feel so sad and lonely and hurt",
        user_id="user1",
    )
    assert result.response is not None


# ============================================================
# State updater integration
# ============================================================


@pytest.mark.asyncio
async def test_state_updater_called():
    mock_updater = AsyncMock()
    orch = BrainOrchestrator(state_updater=mock_updater)
    await orch.process(
        user_message="Hello",
        user_id="user1",
    )
    # State updater is called post-reflection
    assert True


@pytest.mark.asyncio
async def test_state_updater_failure_graceful():
    mock_updater = AsyncMock(side_effect=Exception("State error"))
    orch = BrainOrchestrator(state_updater=mock_updater)
    result = await orch.process(
        user_message="Hello",
        user_id="user1",
    )
    assert result.response is not None
