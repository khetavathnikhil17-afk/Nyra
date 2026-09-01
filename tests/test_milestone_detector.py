"""Tests for the Milestone Detector."""

from __future__ import annotations

import pytest

from brain.milestone_detector import MilestoneDetector
from brain.interfaces import (
    ConversationAnalysis,
    Milestone,
    TimelineEvent,
)


@pytest.fixture
def engine() -> MilestoneDetector:
    return MilestoneDetector()


@pytest.fixture
def sample_conversation_analysis() -> ConversationAnalysis:
    return ConversationAnalysis(
        user_message="I just got promoted!",
        user_id="test-user-1",
        intent="share_experience",
        sentiment="very_positive",
        entities=[],
        topics=["career"],
    )


@pytest.fixture
def sample_timeline_event() -> TimelineEvent:
    return TimelineEvent(
        user_id="test-user-1",
        event_id="event-1",
        title="Graduated with honors",
        description="Finished university with honors",
        category="education",
        timestamp="1000000000",
        importance=0.9,
        emotion="joyful",
    )


class TestMilestoneDetector:
    async def test_detect_from_message_returns_list(
        self, engine, sample_conversation_analysis
    ) -> None:
        result = await engine.detect_from_message(
            user_id="test-user-1",
            conversation_analysis=sample_conversation_analysis,
        )
        assert isinstance(result, list)
        assert len(result) > 0

    async def test_detect_promotion_milestone(
        self, engine
    ) -> None:
        analysis = ConversationAnalysis(
            user_message="I got promoted to senior engineer!",
            user_id="test-user-1",
        )
        result = await engine.detect_from_message(
            user_id="test-user-1",
            conversation_analysis=analysis,
        )
        assert any(m.title == "Promotion" for m in result)

    async def test_detect_graduation_milestone(
        self, engine
    ) -> None:
        analysis = ConversationAnalysis(
            user_message="I graduated from university!",
            user_id="test-user-1",
        )
        result = await engine.detect_from_message(
            user_id="test-user-1",
            conversation_analysis=analysis,
        )
        assert any(m.title == "Graduation" for m in result)

    async def test_detect_from_timeline_events(
        self, engine, sample_timeline_event
    ) -> None:
        result = await engine.detect_milestones(
            user_id="test-user-1",
            timeline_events=[sample_timeline_event],
        )
        assert any(m.title == "Graduation" for m in result)

    async def test_get_milestones_returns_list(
        self, engine
    ) -> None:
        result = await engine.get_milestones("new-user")
        assert isinstance(result, list)

    async def test_generate_celebration_opportunities(
        self, engine
    ) -> None:
        analysis = ConversationAnalysis(
            user_message="I graduated!",
            user_id="test-user-1",
        )
        await engine.detect_from_message(
            user_id="test-user-1",
            conversation_analysis=analysis,
        )
        opportunities = await engine.generate_celebration_opportunities("test-user-1")
        assert isinstance(opportunities, list)
        assert len(opportunities) > 0

    async def test_no_milestones_for_unrelated_message(
        self, engine
    ) -> None:
        analysis = ConversationAnalysis(
            user_message="The weather is nice",
            user_id="test-user-1",
        )
        result = await engine.detect_from_message(
            user_id="test-user-1",
            conversation_analysis=analysis,
        )
        assert len(result) == 0

    async def test_milestone_has_impact_score(
        self, engine, sample_conversation_analysis
    ) -> None:
        result = await engine.detect_from_message(
            user_id="test-user-1",
            conversation_analysis=sample_conversation_analysis,
        )
        for milestone in result:
            assert 0.0 <= milestone.impact_score <= 1.0

    async def test_milestone_has_category(
        self, engine, sample_conversation_analysis
    ) -> None:
        result = await engine.detect_from_message(
            user_id="test-user-1",
            conversation_analysis=sample_conversation_analysis,
        )
        for milestone in result:
            assert milestone.category != ""

    async def test_reset_milestones(
        self, engine
    ) -> None:
        analysis = ConversationAnalysis(
            user_message="I graduated!",
            user_id="test-user-1",
        )
        await engine.detect_from_message(
            user_id="test-user-1",
            conversation_analysis=analysis,
        )
        await engine.reset_milestones("test-user-1")
        result = await engine.get_milestones("test-user-1")
        assert len(result) == 0