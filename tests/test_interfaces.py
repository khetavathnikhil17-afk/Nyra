"""Tests for brain.interfaces module — dataclass construction and serialization."""

import pytest
from brain.interfaces import (
    BrainResponse,
    ConversationTurn,
    Context,
    ConversationType,
    EmotionalState,
    ExecutionPlan,
    InputAnalysis,
    Intent,
    MemoryItem,
    OutputModality,
    PlanStep,
    PlanStepType,
    ReflectionResult,
    ReasoningOutput,
    ReasoningStrategy,
    ResponsePart,
    Sentiment,
    Urgency,
    UserProfile,
)


def test_input_analysis_construction():
    ia = InputAnalysis(
        raw_text="hello",
        intent=Intent.GREET,
        urgency=Urgency.LOW,
        sentiment=Sentiment.NEUTRAL,
        conversation_type=ConversationType.OPENING,
        is_question=False,
        is_command=False,
        is_follow_up=False,
        memory_worthy=False,
        emotional_cues=[],
        entities=[],
    )
    assert ia.intent == Intent.GREET
    assert ia.raw_text == "hello"


def test_memory_item_construction():
    m = MemoryItem(
        id="1",
        content="test memory",
        category="identity",
        importance=0.9,
        created_at="2025-01-01",
    )
    assert m.importance == 0.9


def test_emotional_state_defaults():
    es = EmotionalState()
    assert es.mood == "comfortable_quiet"
    assert es.intensity == 0.5


def test_user_profile_construction():
    up = UserProfile(user_id="u1", name="Nikhil", relationship_days=30)
    assert up.name == "Nikhil"
    assert up.relationship_days == 30


def test_context_to_context_string():
    ctx = Context(
        user_message="test",
        user_id="u1",
        conversation_history=[],
        memories=[],
        user_profile=UserProfile(user_id="u1", name="Nikhil"),
        emotional_state=EmotionalState(mood="sad_quiet"),
        tool_outputs={},
        input_analysis=InputAnalysis(
            raw_text="test",
            intent=Intent.CASUAL_CHAT,
            urgency=Urgency.MEDIUM,
            sentiment=Sentiment.NEUTRAL,
            conversation_type=ConversationType.CONTINUATION,
            is_question=False,
            is_command=False,
            is_follow_up=False,
            memory_worthy=False,
            emotional_cues=[],
            entities=[],
        ),
    )
    s = ctx.to_context_string()
    assert "Nikhil" in s
    assert "sad quiet" in s


def test_reasoning_output_construction():
    ro = ReasoningOutput(
        strategy=ReasoningStrategy.DIRECT_RESPONSE,
        confidence=0.8,
        needs_memory=False,
        needs_search=False,
        needs_tools=False,
        tool_names=[],
        reasoning_chain=["step1"],
    )
    assert ro.confidence == 0.8


def test_execution_plan_step_count():
    plan = ExecutionPlan(
        steps=[
            PlanStep(step_type=PlanStepType.THINK, description="think", order=0),
            PlanStep(step_type=PlanStepType.RESPOND, description="respond", order=1),
        ]
    )
    assert plan.step_count == 2


def test_brain_response_primary_text():
    resp = BrainResponse(
        parts=[
            ResponsePart(modality=OutputModality.VOICE, content="audio"),
            ResponsePart(modality=OutputModality.TEXT, content="hello world"),
        ]
    )
    assert resp.primary_text == "hello world"


def test_brain_response_has_voice():
    resp = BrainResponse(
        parts=[ResponsePart(modality=OutputModality.VOICE, content="audio")]
    )
    assert resp.has_voice is True


def test_brain_response_no_voice():
    resp = BrainResponse(
        parts=[ResponsePart(modality=OutputModality.TEXT, content="text")]
    )
    assert resp.has_voice is False


def test_brain_response_empty_primary_text():
    resp = BrainResponse(parts=[])
    assert resp.primary_text == ""


def test_reflection_result_construction():
    rr = ReflectionResult(
        what_happened="User shared feelings",
        what_was_learned=["user is sad"],
        should_store_memory=True,
        memory_content="user felt sad",
        importance_score=0.8,
        relationship_impact=-0.2,
        future_reminders=["check in tomorrow"],
        topics_to_revisit=["sadness"],
    )
    assert rr.should_store_memory is True
    assert rr.importance_score == 0.8


def test_enums_have_values():
    assert Intent.GREET.value == "greet"
    assert Urgency.HIGH.value == "high"
    assert Sentiment.POSITIVE.value == "positive"
    assert ReasoningStrategy.EMOTIONAL_SUPPORT.value == "emotional_support"
    assert PlanStepType.CALL_TOOL.value == "call_tool"
    assert OutputModality.TEXT.value == "text"
