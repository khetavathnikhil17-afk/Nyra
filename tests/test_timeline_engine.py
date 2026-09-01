"""Tests for the Timeline Engine."""

from __future__ import annotations

import pytest

from brain.timeline_engine import TimelineEngine
from brain.interfaces import (
    TimelineEvent,
    LifeChapter,
)


@pytest.fixture
def engine() -> TimelineEngine:
    return TimelineEngine()


@pytest.fixture
def sample_event() -> TimelineEvent:
    return TimelineEvent(
        user_id="test-user-1",
        title="Started new job",
        description="Started a new position at Acme Corp",
        category="career",
        timestamp="1000000000",
        importance=0.8,
        emotion="excited",
        people_involved=["manager"],
        location="New York",
        related_memory_ids=[],
        follow_up_reminders=["Check in on first month"],
        is_milestone=True,
    )


class TestTimelineEngine:
    async def test_add_event_returns_id(self, engine, sample_event) -> None:
        event_id = await engine.add_event(sample_event)
        assert event_id != ""

    async def test_get_events_returns_list(
        self, engine, sample_event
    ) -> None:
        await engine.add_event(sample_event)
        events = await engine.get_events("test-user-1")
        assert len(events) > 0

    async def test_get_events_filtered_by_category(
        self, engine, sample_event
    ) -> None:
        await engine.add_event(sample_event)
        events = await engine.get_events("test-user-1", category="career")
        assert len(events) > 0

    async def test_get_events_filtered_by_limit(
        self, engine, sample_event
    ) -> None:
        for i in range(5):
            event = TimelineEvent(
                user_id="test-user-1",
                title=f"Event {i}",
                description="",
                category="personal",
                timestamp=f"100000{i}",
                importance=0.5,
                emotion="neutral",
            )
            await engine.add_event(event)
        events = await engine.get_events("test-user-1", limit=2)
        assert len(events) == 2

    async def test_get_event_by_id(self, engine, sample_event) -> None:
        event_id = await engine.add_event(sample_event)
        event = await engine.get_event(event_id)
        assert event is not None
        assert event.title == "Started new job"

    async def test_get_event_not_found(self, engine) -> None:
        event = await engine.get_event("nonexistent-id")
        assert event is None

    async def test_get_chapters_returns_list(
        self, engine, sample_event
    ) -> None:
        await engine.add_event(sample_event)
        chapters = await engine.get_chapters("test-user-1")
        assert isinstance(chapters, list)

    async def test_update_chapters(self, engine, sample_event) -> None:
        await engine.add_event(sample_event)
        chapters = await engine.update_chapters("test-user-1")
        assert len(chapters) > 0
        assert any(c.name == "Career" for c in chapters)

    async def test_add_events_from_analysis(
        self, engine
    ) -> None:
        event_ids = await engine.add_events_from_analysis(
            user_id="test-user-1",
            user_message="I just graduated from university!",
        )
        assert len(event_ids) > 0

    async def test_add_events_no_match(
        self, engine
    ) -> None:
        event_ids = await engine.add_events_from_analysis(
            user_id="test-user-1",
            user_message="Hello, how are you today?",
        )
        assert len(event_ids) == 0

    async def test_get_events_empty_for_new_user(
        self, engine
    ) -> None:
        events = await engine.get_events("new-user")
        assert len(events) == 0

    async def test_events_sorted_by_timestamp(
        self, engine
    ) -> None:
        for ts in ["200", "100", "300"]:
            event = TimelineEvent(
                user_id="test-user-1",
                title=f"Event {ts}",
                description="",
                category="personal",
                timestamp=ts,
                importance=0.5,
                emotion="neutral",
            )
            await engine.add_event(event)
        events = await engine.get_events("test-user-1")
        assert events[0].timestamp == "300"
        assert events[2].timestamp == "100"