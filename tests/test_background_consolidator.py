"""Tests for the Background Consolidator."""

from __future__ import annotations

import pytest

from brain.background_consolidator import BackgroundConsolidator
from brain.interfaces import (
    BrainResponse,
    Context,
    ConversationAnalysis,
    ConversationType,
    EmotionalState,
    InputAnalysis,
    Intent,
    MemoryItem,
    Sentiment,
    Urgency,
    UserProfile,
)
from brain.relationship_engine import RelationshipEngine
from brain.timeline_engine import TimelineEngine
from brain.personal_history import PersonalHistoryEngine
from brain.routines import RoutinesEngine
from brain.milestone_detector import MilestoneDetector
from brain.memory_graph import MemoryGraphEngine


@pytest.fixture
def full_engine() -> BackgroundConsolidator:
    return BackgroundConsolidator(
        relationship_engine=RelationshipEngine(),
        timeline_engine=TimelineEngine(),
        personal_history=PersonalHistoryEngine(),
        routines=RoutinesEngine(),
        milestone_detector=MilestoneDetector(),
        memory_graph=MemoryGraphEngine(),
    )


@pytest.fixture
def sample_analysis() -> ConversationAnalysis:
    return ConversationAnalysis(
        user_message="I graduated from university!",
        user_id="test-user-1",
        intent="share_experience",
        sentiment="very_positive",
        entities=[],
        topics=["education"],
    )


@pytest.fixture
def sample_response() -> BrainResponse:
    return BrainResponse(
        parts=[],
        emotion_tag="joyful",
        confidence=0.85,
        tool_citations=[],
        metadata={},
        composition_latency_ms=50.0,
    )


@pytest.fixture
def sample_context() -> Context:
    return Context(
        user_message="I graduated from university!",
        user_id="test-user-1",
        emotional_state=EmotionalState(mood="happy", intensity=0.8),
        input_analysis=InputAnalysis(
            raw_text="I graduated from university!",
            intent=Intent.SHARE_EXPERIENCE,
            urgency=Urgency.MEDIUM,
            sentiment=Sentiment.VERY_POSITIVE,
            conversation_type=ConversationType.CONTINUATION,
            is_question=False,
            is_command=False,
            is_follow_up=False,
            memory_worthy=True,
            emotional_cues=[],
            entities=[],
        ),
        memories=[],
        tool_outputs={},
        user_profile=UserProfile(user_id="test-user-1"),
        conversation_history=[],
    )


class TestBackgroundConsolidator:
    async def test_consolidate_returns_dict(
        self, full_engine
    ) -> None:
        result = await full_engine.consolidate("test-user-1")
        assert isinstance(result, dict)

    async def test_consolidate_skips_recently(
        self, full_engine
    ) -> None:
        await full_engine.consolidate("test-user-1")
        result = await full_engine.consolidate("test-user-1")
        assert result.get("skipped") is True

    async def test_schedule_consolidation_does_not_block(
        self, full_engine, sample_context, sample_response, sample_analysis
    ) -> None:
        await full_engine.schedule_consolidation("test-user-1")
        result = await full_engine.process_analysis(
            user_id="test-user-1",
            analysis=sample_analysis,
            response=sample_response,
        )
        assert isinstance(result, dict)

    async def test_process_analysis_returns_dict(
        self, full_engine, sample_analysis, sample_response
    ) -> None:
        result = await full_engine.process_analysis(
            user_id="test-user-1",
            analysis=sample_analysis,
            response=sample_response,
        )
        assert isinstance(result, dict)
        assert result["history_updated"] is True

    async def test_process_analysis_creates_timeline_events(
        self, full_engine, sample_analysis, sample_response
    ) -> None:
        result = await full_engine.process_analysis(
            user_id="test-user-1",
            analysis=sample_analysis,
            response=sample_response,
        )
        assert result["timeline_events_added"] > 0

    async def test_process_analysis_detects_milestones(
        self, full_engine, sample_analysis, sample_response
    ) -> None:
        result = await full_engine.process_analysis(
            user_id="test-user-1",
            analysis=sample_analysis,
            response=sample_response,
        )
        assert result["milestones_detected"] > 0

    async def test_process_analysis_updates_relationship(
        self, full_engine, sample_analysis, sample_response
    ) -> None:
        result = await full_engine.process_analysis(
            user_id="test-user-1",
            analysis=sample_analysis,
            response=sample_response,
        )
        assert result["relationship_updated"] is True
        assert "trust_level" in result

    async def test_empty_engine_returns_empty_dict(self) -> None:
        consolidator = BackgroundConsolidator()
        result = await consolidator.consolidate("test-user-1")
        assert isinstance(result, dict)
        assert len(result) == 0 or "skipped" in result

    async def test_process_analysis_with_empty_engine(self) -> None:
        consolidator = BackgroundConsolidator()
        result = await consolidator.process_analysis(
            user_id="test-user-1",
            analysis=ConversationAnalysis(
                user_message="test",
                user_id="test-user-1",
            ),
            response=BrainResponse(parts=[], emotion_tag="neutral", confidence=0.5, metadata={}, composition_latency_ms=10.0),
        )
        assert isinstance(result, dict)