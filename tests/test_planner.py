"""Tests for brain.planner module."""

import pytest
from brain.planner import Planner
from brain.interfaces import (
    Context,
    EmotionalState,
    ExecutionPlan,
    InputAnalysis,
    Intent,
    MemoryItem,
    PlanStepType,
    ReasoningOutput,
    ReasoningStrategy,
    Sentiment,
    Urgency,
    ConversationType,
    UserProfile,
)


@pytest.fixture
def planner():
    return Planner()


def _make_context(message="Hello", memories=None, memory_worthy=False):
    return Context(
        user_message=message,
        user_id="user1",
        conversation_history=[],
        memories=memories or [],
        user_profile=UserProfile(user_id="user1"),
        emotional_state=EmotionalState(),
        tool_outputs={},
        input_analysis=InputAnalysis(
            raw_text=message,
            intent=Intent.CASUAL_CHAT,
            urgency=Urgency.MEDIUM,
            sentiment=Sentiment.NEUTRAL,
            conversation_type=ConversationType.CONTINUATION,
            is_question=False,
            is_command=False,
            is_follow_up=False,
            memory_worthy=memory_worthy,
            emotional_cues=[],
            entities=[],
        ),
    )


def _make_reasoning(
    strategy=ReasoningStrategy.DIRECT_RESPONSE,
    needs_memory=False,
    needs_search=False,
    needs_tools=False,
    tool_names=None,
):
    return ReasoningOutput(
        strategy=strategy,
        confidence=0.7,
        needs_memory=needs_memory,
        needs_search=needs_search,
        needs_tools=needs_tools,
        tool_names=tool_names or [],
        reasoning_chain=["test"],
    )


# ============================================================
# Plan creation
# ============================================================


@pytest.mark.asyncio
async def test_direct_response_plan(planner):
    ctx = _make_context()
    reasoning = _make_reasoning()
    plan = await planner.create_plan(ctx, reasoning)
    assert isinstance(plan, ExecutionPlan)
    assert plan.step_count >= 2  # think + respond


@pytest.mark.asyncio
async def test_plan_with_memory(planner):
    ctx = _make_context()
    reasoning = _make_reasoning(needs_memory=True)
    plan = await planner.create_plan(ctx, reasoning)
    step_types = [s.step_type for s in plan.steps]
    assert PlanStepType.RETRIEVE_MEMORY in step_types


@pytest.mark.asyncio
async def test_plan_with_tools(planner):
    ctx = _make_context(message="Search for pizza")
    reasoning = _make_reasoning(
        needs_tools=True,
        tool_names=["search_web"],
    )
    plan = await planner.create_plan(ctx, reasoning)
    tool_steps = [s for s in plan.steps if s.step_type == PlanStepType.CALL_TOOL]
    assert len(tool_steps) >= 1


@pytest.mark.asyncio
async def test_plan_with_search(planner):
    ctx = _make_context(message="What is quantum computing?")
    reasoning = _make_reasoning(needs_search=True)
    plan = await planner.create_plan(ctx, reasoning)
    tool_steps = [s for s in plan.steps if s.step_type == PlanStepType.CALL_TOOL]
    assert len(tool_steps) >= 1


@pytest.mark.asyncio
async def test_plan_stores_memory_when_worthy(planner):
    ctx = _make_context(memory_worthy=True)
    reasoning = _make_reasoning()
    plan = await planner.create_plan(ctx, reasoning)
    step_types = [s.step_type for s in plan.steps]
    assert PlanStepType.STORE_MEMORY in step_types


@pytest.mark.asyncio
async def test_plan_updates_state(planner):
    ctx = _make_context()
    reasoning = _make_reasoning()
    plan = await planner.create_plan(ctx, reasoning)
    step_types = [s.step_type for s in plan.steps]
    assert PlanStepType.UPDATE_STATE in step_types


@pytest.mark.asyncio
async def test_plan_steps_ordered(planner):
    ctx = _make_context()
    reasoning = _make_reasoning(needs_memory=True)
    plan = await planner.create_plan(ctx, reasoning)
    orders = [s.order for s in plan.steps]
    assert orders == sorted(orders)


@pytest.mark.asyncio
async def test_plan_strategy_set(planner):
    ctx = _make_context()
    reasoning = _make_reasoning(strategy=ReasoningStrategy.EMOTIONAL_SUPPORT)
    plan = await planner.create_plan(ctx, reasoning)
    assert plan.strategy == ReasoningStrategy.EMOTIONAL_SUPPORT


@pytest.mark.asyncio
async def test_tool_params_weather(planner):
    ctx = _make_context(message="Weather in London")
    reasoning = _make_reasoning(needs_tools=True, tool_names=["get_weather"])
    plan = await planner.create_plan(ctx, reasoning)
    weather_step = next(s for s in plan.steps if s.parameters.get("tool_name") == "get_weather")
    assert "city" in weather_step.parameters
