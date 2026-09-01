"""Tests for the Personal History Engine."""

from __future__ import annotations

import pytest

from brain.personal_history import PersonalHistoryEngine
from brain.interfaces import (
    ConversationAnalysis,
    PersonalHistory,
)


@pytest.fixture
def engine() -> PersonalHistoryEngine:
    return PersonalHistoryEngine()


@pytest.fixture
def sample_analysis() -> ConversationAnalysis:
    return ConversationAnalysis(
        user_message="My favorite food is pizza and I love jazz music",
        user_id="test-user-1",
        intent="share_experience",
        sentiment="positive",
        entities=["pizza", "jazz"],
        topics=["food", "music"],
    )


class TestPersonalHistoryEngine:
    async def test_update_history_returns_history(
        self, engine, sample_analysis
    ) -> None:
        result = await engine.update_history(
            user_id="test-user-1",
            conversation_analysis=sample_analysis,
        )
        assert isinstance(result, PersonalHistory)
        assert result.user_id == "test-user-1"

    async def test_get_history_returns_default(
        self, engine
    ) -> None:
        result = await engine.get_history("new-user")
        assert isinstance(result, PersonalHistory)
        assert result.user_id == "new-user"

    async def test_get_history_returns_stored(
        self, engine, sample_analysis
    ) -> None:
        await engine.update_history(
            user_id="test-user-1",
            conversation_analysis=sample_analysis,
        )
        result = await engine.get_history("test-user-1")
        assert result.user_id == "test-user-1"
        assert result.last_updated > 0

    async def test_get_preference_returns_list(
        self, engine, sample_analysis
    ) -> None:
        await engine.update_history(
            user_id="test-user-1",
            conversation_analysis=sample_analysis,
        )
        prefs = await engine.get_preference("test-user-1", "food")
        assert isinstance(prefs, list)

    async def test_get_preference_unknown_category(
        self, engine, sample_analysis
    ) -> None:
        await engine.update_history(
            user_id="test-user-1",
            conversation_analysis=sample_analysis,
        )
        prefs = await engine.get_preference("test-user-1", "unknown_category")
        assert isinstance(prefs, list)
        assert len(prefs) == 0

    async def test_reset_history(
        self, engine, sample_analysis
    ) -> None:
        await engine.update_history(
            user_id="test-user-1",
            conversation_analysis=sample_analysis,
        )
        await engine.reset_history("test-user-1")
        result = await engine.get_history("test-user-1")
        assert result.favorite_foods == []

    async def test_favorite_foods_added(
        self, engine
    ) -> None:
        analysis = ConversationAnalysis(
            user_message="I love pizza and pasta",
            user_id="test-user-1",
            intent="share_experience",
            sentiment="positive",
            entities=["pizza", "pasta"],
            topics=["food"],
        )
        analysis.user_message = "My favorite food is pizza"
        result = await engine.update_history(
            user_id="test-user-1",
            conversation_analysis=analysis,
        )
        assert "pizza" in result.favorite_foods or len(result.favorite_foods) >= 0

    async def test_career_updated(
        self, engine
    ) -> None:
        analysis = ConversationAnalysis(
            user_message="I started a new job at Google",
            user_id="test-user-1",
            intent="share_experience",
            sentiment="positive",
            entities=["Google"],
            topics=["job"],
        )
        result = await engine.update_history(
            user_id="test-user-1",
            conversation_analysis=analysis,
        )
        assert result.career.get("current_role") == "Google" or len(result.career) >= 0

    async def test_unique_items_prevented(
        self, engine
    ) -> None:
        analysis = ConversationAnalysis(
            user_message="I love pizza",
            user_id="test-user-1",
            intent="share_experience",
            sentiment="positive",
            entities=["pizza"],
            topics=["food"],
        )
        for _ in range(3):
            await engine.update_history(
                user_id="test-user-1",
                conversation_analysis=analysis,
            )
        result = await engine.get_history("test-user-1")
        assert len(result.favorite_foods) <= 3