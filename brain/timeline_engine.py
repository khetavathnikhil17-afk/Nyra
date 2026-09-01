"""
Timeline Engine — Stores and manages chronological life events.

Maintains a persistent timeline of life events for each user,
organizes them into chapters, and provides retrieval for
relationship-aware conversation.
"""

from __future__ import annotations

import logging
import time
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from brain.exceptions import TimelineError
from brain.interfaces import (
    LifeChapter,
    TimelineEvent,
)

logger = logging.getLogger("nyra.brain.timeline_engine")

_CATEGORY_CHAPTERS = {
    "education": "School",
    "career": "Career",
    "travel": "Travel",
    "health": "Health",
    "family": "Family",
    "relationship": "Relationships",
    "personal": "Personal Growth",
    "fitness": "Fitness",
    "achievement": "Achievements",
}

_TIMELINE_KEYWORDS = {
    "started": ["started new job", "new position", "career move"],
    "graduated": ["graduated", "finished degree", "diploma", "degree"],
    "birthday": ["birthday", "born", "years old"],
    "vacation": ["vacation", "trip", "travel", "visited"],
    "lost": ["lost", "passed away", "gone"],
    "met": ["met", "introduced"],
    "bought": ["bought", "purchased", "acquired"],
    "learned": ["learned", "teaching", "course", "skill"],
    "completed": ["completed", "finished", "done"],
    "moved": ["moved", "relocated", "new city"],
    "medical": ["doctor", "hospital", "surgery", "checkup"],
    "family": ["family", "relative", "parent", "child", "baby"],
    "milestone": ["anniversary", "celebration", "achievement", "success"],
}


class TimelineEngine:
    """Stores and manages chronological life events for users."""

    def __init__(self) -> None:
        self._events: Dict[str, List[TimelineEvent]] = {}
        self._chapters: Dict[str, List[LifeChapter]] = {}
        self._event_index: Dict[str, TimelineEvent] = {}

    async def add_event(self, event: TimelineEvent) -> str:
        """Add a timeline event for a user."""
        try:
            if not event.event_id:
                event.event_id = str(uuid.uuid4())

            if not event.timestamp:
                event.timestamp = str(time.time())

            if not event.chapter:
                event.chapter = self._infer_chapter(event)

            user_events = self._events.setdefault(event.user_id, [])
            user_events.append(event)
            user_events.sort(key=lambda e: e.timestamp)

            self._event_index[event.event_id] = event

            await self._update_chapters(event.user_id)

            logger.debug(
                "Timeline event added for %s: %s (%s)",
                event.user_id,
                event.title,
                event.category,
            )

            return event.event_id

        except Exception as exc:
            raise TimelineError(
                message=f"Failed to add timeline event: {exc}",
                module="timeline_engine",
                cause=exc,
            ) from exc

    async def get_events(
        self,
        user_id: str,
        category: Optional[str] = None,
        limit: int = 100,
    ) -> List[TimelineEvent]:
        """Get timeline events for a user, optionally filtered by category."""
        events = self._events.get(user_id, [])

        if category:
            events = [e for e in events if e.category == category]

        return sorted(events, key=lambda e: e.timestamp, reverse=True)[:limit]

    async def get_event(self, event_id: str) -> Optional[TimelineEvent]:
        """Get a specific timeline event by ID."""
        return self._event_index.get(event_id)

    async def get_chapters(self, user_id: str) -> List[LifeChapter]:
        """Get life chapters for a user."""
        return self._chapters.get(user_id, [])

    async def update_chapters(self, user_id: str) -> List[LifeChapter]:
        """Reorganize timeline events into chapters."""
        return await self._update_chapters(user_id)

    async def add_events_from_analysis(
        self,
        user_id: str,
        user_message: str,
    ) -> List[str]:
        """Automatically detect and add timeline events from user message."""
        events_added: List[str] = []
        msg_lower = user_message.lower()

        for keyword, triggers in _TIMELINE_KEYWORDS.items():
            for trigger in triggers:
                if trigger in msg_lower:
                    event = TimelineEvent(
                        user_id=user_id,
                        title=f"{trigger.title()} mentioned",
                        description=user_message[:200],
                        category=keyword,
                        timestamp=str(time.time()),
                        importance=self._compute_importance(keyword, user_message),
                        emotion="neutral",
                        people_involved=[],
                        location="",
                        related_memory_ids=[],
                        follow_up_reminders=[],
                    )
                    event_id = await self.add_event(event)
                    events_added.append(event_id)
                    break

        return events_added

    def _infer_chapter(self, event: TimelineEvent) -> str:
        """Infer the chapter name from the event category."""
        return _CATEGORY_CHAPTERS.get(event.category, "Personal Growth")

    def _compute_importance(self, keyword: str, message: str) -> float:
        """Compute the importance score of a timeline event."""
        base = 0.5

        high_importance_keywords = {
            "lost", "graduated", "bought", "medical", "family",
            "milestone", "met",
        }
        low_importance_keywords = {"learned", "completed", "moved"}

        if keyword in high_importance_keywords:
            base += 0.2
        elif keyword in low_importance_keywords:
            base += 0.1

        if len(message.split()) > 30:
            base += 0.1

        return min(1.0, base)

    async def _update_chapters(self, user_id: str) -> List[LifeChapter]:
        """Reorganize timeline events into chapters."""
        events = self._events.get(user_id, [])
        chapters: Dict[str, LifeChapter] = {}

        for event in events:
            chapter_name = event.chapter or self._infer_chapter(event)
            if chapter_name not in chapters:
                chapters[chapter_name] = LifeChapter(
                    user_id=user_id,
                    chapter_id=str(uuid.uuid4()),
                    name=chapter_name,
                    category=event.category,
                    start_timestamp=event.timestamp,
                    end_timestamp=event.timestamp,
                    summary=f"{chapter_name} chapter",
                    events=[event.event_id],
                )
            else:
                chapter = chapters[chapter_name]
                chapter.events.append(event.event_id)
                if event.timestamp < chapter.start_timestamp:
                    chapter.start_timestamp = event.timestamp
                if event.timestamp > chapter.end_timestamp:
                    chapter.end_timestamp = event.timestamp

        for chapter in chapters.values():
            chapter.milestones = self._count_milestones(chapter, events)
            chapter.growth_indicators = self._extract_growth_indicators(events)
            if "sad" in chapter.emotional_theme.lower():
                chapter.emotional_theme = "transformative"
            elif any(e.emotion == "joyful" for e in events if e.event_id in chapter.events):
                chapter.emotional_theme = "joyful"
            elif any(e.emotion == "reflective" for e in events if e.event_id in chapter.events):
                chapter.emotional_theme = "reflective"

        self._chapters[user_id] = list(chapters.values())
        return self._chapters[user_id]

    def _count_milestones(
        self, chapter: LifeChapter, all_events: List[TimelineEvent]
    ) -> int:
        """Count milestones in a chapter."""
        chapter_events = [
            e for e in all_events if e.event_id in chapter.events
        ]
        return sum(1 for e in chapter_events if e.is_milestone)

    def _extract_growth_indicators(
        self, events: List[TimelineEvent]
    ) -> List[str]:
        """Extract growth indicators from events."""
        indicators: List[str] = []
        for event in events:
            if event.category in ("achievement", "completed", "learned"):
                indicators.append(f"Growth through {event.title}")
        return list(set(indicators))[:5]