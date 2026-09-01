"""Tests for the Self-Improvement Orchestrator."""

from __future__ import annotations

import pytest

from brain.self_improver import SelfImprover
from brain.interfaces import (
    BrainResponse,
    Context,
    ConversationType,
    EmotionalState,
    InputAnalysis,
    Intent,
    MemoryItem,
    PipelineResult,
    ReflectionResult,
    Sentiment,
    Urgency,
    UserProfile,
)


@pytest.fixture
def self_improver() -> SelfImprover:
    return SelfImprover()


@pytest.fixture
def sample_context() -> Context:
    return Context(
        user_message="I'm feeling sad",
        user_id="test-user-1",
        emotional_state=EmotionalState(mood="sad", intensity=0.7),
        input_analysis=InputAnalysis(
            raw_text="I'm feeling sad",
            intent=Intent.SEEK_COMFORT,
            urgency=Urgency.HIGH,
            sentiment=Sentiment.VERY_NEGATIVE,
            conversation_type=ConversationType.CONTINUATION,
            is_question=False,
            is_command=False,
            is_follow_up=False,
            memory_worthy=True,
            emotional_cues=["crying"],
            entities=["family"],
        ),
        memories=[
            MemoryItem(
                id="mem-1",
                content="They lost a family member",
                category="personal",
                importance=0.8,
                created_at="2026-01-01T00:00:00Z",
            )
        ],
        tool_outputs={},
        user_profile=UserProfile(user_id="test-user-1"),
        conversation_history=[],
    )


@pytest.fixture
def sample_reflection() -> ReflectionResult:
    return ReflectionResult(
        what_happened="User sought comfort",
        what_was_learned=["User is going through a tough time"],
        should_store_memory=True,
        memory_content="User lost a family member",
        importance_score=0.8,
        relationship_impact=-0.3,
        future_reminders=["Check in on user next session"],
        topics_to_revisit=["Family situation"],
        reflection_latency_ms=15.0,
        conversation_summary="User sought comfort after family loss",
        success_score=0.7,
        confidence=0.8,
        mistakes_detected=[],
        knowledge_gained=["User lost a family member"],
        preferences_discovered=[],
        relationship_changes={"trust": -0.1, "attachment": -0.05, "overall": -0.075},
        emotion_changes={"mood": 0.7, "mood_label": -1.0},
        memory_candidates=["Family loss memory"],
        follow_up_suggestions=["Follow up on family situation"],
        future_reminders_extended=["Check in on user next session"],
        hallucination_risk=0.1,
        improvement_suggestions=[],
        quality_scores={
            "empathy": 0.8,
            "naturalness": 0.7,
            "helpfulness": 0.7,
            "accuracy": 0.7,
            "memory_usage": 0.6,
            "context_awareness": 0.7,
            "personality_consistency": 0.8,
            "emotional_consistency": 0.7,
            "reasoning_quality": 0.7,
            "tool_usage": 0.5,
            "overall": 0.7,
        },
        learning_recommendations=[],
        correction_priority=0.0,
        recurring_mistakes=[],
        tool_usage_correct=True,
        could_have_answered_better=False,
        misunderstood_user=False,
        retrieved_correct_memories=True,
        trust_change=-0.1,
        attachment_change=-0.05,
        new_preference=False,
        should_forget=False,
        forget_candidates=[],
    )


@pytest.fixture
def sample_result(sample_context, sample_reflection) -> PipelineResult:
    return PipelineResult(
        response=BrainResponse(
            parts=[],
            emotion_tag="compassionate",
            confidence=0.8,
            tool_citations=[],
            metadata={},
            composition_latency_ms=50.0,
        ),
        reflection=sample_reflection,
        input_analysis=sample_context.input_analysis,
        reasoning=None,
        plan=None,
        context=sample_context,
        total_latency_ms=100.0,
    )


class TestSelfImprover:
    async def test_process_reflection_returns_summary(
        self, self_improver, sample_result
    ) -> None:
        summary = await self_improver.process_reflection(
            user_id="test-user-1",
            result=sample_result,
        )
        assert isinstance(summary, dict)
        assert summary["processed"] is True
        assert "success_score" in summary

    async def test_process_reflection_with_no_improver(
        self, sample_result
    ) -> None:
        improver = SelfImprover()
        summary = await improver.process_reflection(
            user_id="test-user-1",
            result=sample_result,
        )
        assert isinstance(summary, dict)

    async def test_process_reflection_handles_errors(
        self, sample_result
    ) -> None:
        class BrokenImprover(SelfImprover):
            async def _feed_learning_engine(
                self, user_id, result, reflection
            ) -> None:
                raise RuntimeError("Broken")

        improver = BrokenImprover()
        summary = await improver.process_reflection(
            user_id="test-user-1",
            result=sample_result,
        )
        assert isinstance(summary, dict)

    async def test_feed_learning_engine_no_engine(
        self, self_improver, sample_result
    ) -> None:
        improver = SelfImprover(learning_engine=None)
        summary = await improver.process_reflection(
            user_id="test-user-1",
            result=sample_result,
        )
        assert isinstance(summary, dict)

    async def test_feed_memory_manager_no_manager(
        self, self_improver, sample_result
    ) -> None:
        improver = SelfImprover(memory_manager=None)
        summary = await improver.process_reflection(
            user_id="test-user-1",
            result=sample_result,
        )
        assert isinstance(summary, dict)

    async def test_feed_relationship_manager_no_manager(
        self, self_improver, sample_result
    ) -> None:
        improver = SelfImprover(relationship_manager=None)
        summary = await improver.process_reflection(
            user_id="test-user-1",
            result=sample_result,
        )
        assert isinstance(summary, dict)

    async def test_feed_preference_store_no_store(
        self, self_improver, sample_result
    ) -> None:
        improver = SelfImprover(preference_store=None)
        summary = await improver.process_reflection(
            user_id="test-user-1",
            result=sample_result,
        )
        assert isinstance(summary, dict)

    async def test_feed_knowledge_graph_no_graph(
        self, self_improver, sample_result
    ) -> None:
        improver = SelfImprover(knowledge_graph=None)
        summary = await improver.process_reflection(
            user_id="test-user-1",
            result=sample_result,
        )
        assert isinstance(summary, dict)

    async def test_feed_pattern_detector_no_detector(
        self, self_improver, sample_result
    ) -> None:
        improver = SelfImprover(pattern_detector=None)
        summary = await improver.process_reflection(
            user_id="test-user-1",
            result=sample_result,
        )
        assert isinstance(summary, dict)

    async def test_feed_false_memory_prevention_no_fmp(
        self, self_improver, sample_result
    ) -> None:
        improver = SelfImprover(false_memory_prevention=None)
        summary = await improver.process_reflection(
            user_id="test-user-1",
            result=sample_result,
        )
        assert isinstance(summary, dict)

    async def test_feed_confidence_scorer_no_scorer(
        self, self_improver, sample_result
    ) -> None:
        improver = SelfImprover(confidence_scorer=None)
        summary = await improver.process_reflection(
            user_id="test-user-1",
            result=sample_result,
        )
        assert isinstance(summary, dict)