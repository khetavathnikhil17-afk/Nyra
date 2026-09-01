"""Tests for the Routines Engine."""

from __future__ import annotations

import pytest

from brain.routines import RoutinesEngine
from brain.interfaces import (
    ConversationAnalysis,
    Routine,
)


@pytest.fixture
def engine() -> RoutinesEngine:
    return RoutinesEngine()


@pytest.fixture
def sample_analysis() -> ConversationAnalysis:
    return ConversationAnalysis(
        user_message="I have coffee every morning and gym on Mondays",
        user_id="test-user-1",
        intent="casual_chat",
        sentiment="positive",
        topics=["routine", "habit"],
    )


class TestRoutinesEngine:
    async def test_detect_routines_returns_list(
        self, engine, sample_analysis
    ) -> None:
        result = await engine.detect_routines(
            user_id="test-user-1",
            conversation_analysis=sample_analysis,
        )
        assert isinstance(result, list)

    async def test_detect_morning_coffee_routine(
        self, engine
    ) -> None:
        analysis = ConversationAnalysis(
            user_message="I have morning coffee every day",
            user_id="test-user-1",
            intent="casual_chat",
        )
        result = await engine.detect_routines(
            user_id="test-user-1",
            conversation_analysis=analysis,
        )
        assert any(r.name == "Morning coffee" for r in result)

    async def test_get_routines_returns_list(
        self, engine, sample_analysis
    ) -> None:
        await engine.detect_routines(
            user_id="test-user-1",
            conversation_analysis=sample_analysis,
        )
        result = await engine.get_routines("test-user-1")
        assert isinstance(result, list)
        assert len(result) > 0

    async def test_get_routine_by_id(
        self, engine, sample_analysis
    ) -> None:
        routines = await engine.detect_routines(
            user_id="test-user-1",
            conversation_analysis=sample_analysis,
        )
        if routines:
            routine = await engine.get_routine(routines[0].routine_id)
            assert routine is not None
            assert routine.routine_id == routines[0].routine_id

    async def test_get_routine_not_found(self, engine) -> None:
        routine = await engine.get_routine("nonexistent-id")
        assert routine is None

    async def test_detect_changes_returns_list(
        self, engine, sample_analysis
    ) -> None:
        await engine.detect_routines(
            user_id="test-user-1",
            conversation_analysis=sample_analysis,
        )
        result = await engine.detect_changes("test-user-1")
        assert isinstance(result, list)

    async def test_detect_changes_empty_for_new_user(
        self, engine
    ) -> None:
        result = await engine.detect_changes("new-user")
        assert result == []

    async def test_reset_routines(
        self, engine, sample_analysis
    ) -> None:
        await engine.detect_routines(
            user_id="test-user-1",
            conversation_analysis=sample_analysis,
        )
        await engine.reset_routines("test-user-1")
        result = await engine.get_routines("test-user-1")
        assert len(result) == 0

    async def test_routine_occurrence_incremented(
        self, engine
    ) -> None:
        analysis = ConversationAnalysis(
            user_message="Coffee every morning again",
            user_id="test-user-1",
            intent="casual_chat",
        )
        await engine.detect_routines(
            user_id="test-user-1",
            conversation_analysis=analysis,
        )
        await engine.detect_routines(
            user_id="test-user-1",
            conversation_analysis=analysis,
        )
        result = await engine.get_routines("test-user-1")
        assert any(r.occurrence_count >= 2 for r in result)

    async def test_no_routines_for_unrelated_message(
        self, engine
    ) -> None:
        analysis = ConversationAnalysis(
            user_message="The weather is nice today",
            user_id="test-user-1",
            intent="casual_chat",
        )
        result = await engine.detect_routines(
            user_id="test-user-1",
            conversation_analysis=analysis,
        )
        assert len(result) == 0