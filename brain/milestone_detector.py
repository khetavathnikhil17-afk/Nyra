"""
Milestone Detector — Automatically detects major life milestones.

Detects events like:
- Promotion
- Marriage
- Graduation
- Business launch
- 100-day streak
- Finished a marathon
- Published a product

Generates celebration opportunities.
"""

from __future__ import annotations

import hashlib
import logging
import time
import uuid
from typing import Dict, List, Optional

from brain.exceptions import ReflectionError
from brain.interfaces import (
    ConversationAnalysis,
    Milestone,
    TimelineEvent,
)

logger = logging.getLogger("nyra.brain.milestone_detector")

_MILESTONE_PATTERNS = [
    (
        ["promotion", "promoted", "new title", "raise"],
        "Promotion",
        "celebration",
        "Career advancement detected — celebrate the achievement",
    ),
    (
        ["married", "marriage", "wedding", "wife", "husband", "partner"],
        "Marriage",
        "celebration",
        "Relationship milestone — honor the commitment",
    ),
    (
        ["graduated", "graduation", "degree", "diploma", "finished school"],
        "Graduation",
        "celebration",
        "Academic achievement — acknowledge the dedication",
    ),
    (
        ["launched", "launched my", "business", "startup", "company"],
        "Business Launch",
        "celebration",
        "Entrepreneurial milestone — celebrate the new venture",
    ),
    (
        ["100 days", "streak", "consistent"],
        "100-Day Streak",
        "celebration",
        "Consistency milestone — praise the dedication",
    ),
    (
        ["marathon", "race", "ran"],
        "Finished Marathon",
        "celebration",
        "Physical achievement — celebrate the endurance",
    ),
    (
        ["published", "released", "launched my product"],
        "Published Product",
        "celebration",
        "Creative/product milestone — acknowledge the completion",
    ),
    (
        ["moved", "relocated", "new city", "new home"],
        "Major Move",
        "transition",
        "Life transition detected — offer support for the change",
    ),
    (
        ["new job", "starting", "first day"],
        "New Job",
        "transition",
        "Career transition — wish good luck",
    ),
    (
        ["lost", "grief", "bereavement"],
        "Major Loss",
        "support",
        "Difficult time detected — offer extra care",
    ),
]


class MilestoneDetector:
    """Detects major life milestones from conversation history."""

    def __init__(self) -> None:
        self._milestones: Dict[str, List[Milestone]] = {}
        self._milestone_index: Dict[str, Milestone] = {}

    async def detect_milestones(
        self,
        user_id: str,
        timeline_events: Optional[List[TimelineEvent]] = None,
    ) -> List[Milestone]:
        """Detect milestones from timeline events and history."""
        detected: List[Milestone] = []

        if timeline_events:
            for event in timeline_events:
                milestone = self._check_event_for_milestone(event)
                if milestone:
                    milestone.milestone_id = str(uuid.uuid4())
                    self._milestones.setdefault(user_id, []).append(milestone)
                    self._milestone_index[milestone.milestone_id] = milestone
                    detected.append(milestone)

        existing = self._milestones.get(user_id, [])
        for existing_milestone in existing:
            if existing_milestone not in detected:
                detected.append(existing_milestone)

        return detected

    async def detect_from_message(
        self,
        user_id: str,
        conversation_analysis: ConversationAnalysis,
    ) -> List[Milestone]:
        """Detect milestones from a conversation analysis."""
        detected: List[Milestone] = []
        msg_lower = conversation_analysis.user_message.lower() if conversation_analysis.user_message else ""

        for keywords, title, category, celebration in _MILESTONE_PATTERNS:
            for kw in keywords:
                if kw in msg_lower:
                    milestone = Milestone(
                        user_id=user_id,
                        milestone_id=str(uuid.uuid4()),
                        title=title,
                        description=conversation_analysis.user_message[:200] if conversation_analysis.user_message else "",
                        event_id="",
                        detected_at=str(time.time()),
                        celebration_opportunity=celebration,
                        impact_score=self._compute_impact(title),
                        category=category,
                    )
                    self._milestones.setdefault(user_id, []).append(milestone)
                    self._milestone_index[milestone.milestone_id] = milestone
                    detected.append(milestone)
                    break

        return detected

    async def get_milestones(self, user_id: str) -> List[Milestone]:
        """Get all milestones for a user."""
        return self._milestones.get(user_id, [])

    async def get_milestone(self, milestone_id: str) -> Optional[Milestone]:
        """Get a specific milestone by ID."""
        return self._milestone_index.get(milestone_id)

    async def generate_celebration_opportunities(
        self, user_id: str
    ) -> List[str]:
        """Generate celebration opportunities based on recent milestones."""
        milestones = self._milestones.get(user_id, [])
        opportunities: List[str] = []

        for milestone in milestones[-5:]:
            if milestone.category == "celebration" and milestone.celebration_opportunity:
                opportunities.append(milestone.celebration_opportunity)

        return opportunities

    async def reset_milestones(self, user_id: str) -> None:
        """Reset all milestones for a user."""
        self._milestones.pop(user_id, None)

    def _check_event_for_milestone(self, event: TimelineEvent) -> Optional[Milestone]:
        """Check if a timeline event is a milestone."""
        for keywords, title, category, celebration in _MILESTONE_PATTERNS:
            for kw in keywords:
                if kw in event.title.lower() or kw in event.description.lower():
                    return Milestone(
                        user_id=event.user_id,
                        milestone_id=str(uuid.uuid4()),
                        title=title,
                        description=event.description,
                        event_id=event.event_id,
                        detected_at=str(time.time()),
                        celebration_opportunity=celebration,
                        impact_score=self._compute_impact(title),
                        category=category,
                    )
        return None

    def _compute_impact(self, title: str) -> float:
        """Compute the impact score of a milestone."""
        high_impact = {"Graduation", "Marriage", "Business Launch", "Major Loss"}
        medium_impact = {"Promotion", "New Job", "Major Move"}
        low_impact = {"100-Day Streak", "Finished Marathon", "Published Product"}

        if title in high_impact:
            return 0.9
        if title in medium_impact:
            return 0.7
        if title in low_impact:
            return 0.5
        return 0.3

    def _generate_milestone_id(
        self, user_id: str, title: str, timestamp: str
    ) -> str:
        """Generate a unique ID for a milestone."""
        raw = f"{user_id}:{title}:{timestamp}"
        return hashlib.md5(raw.encode()).hexdigest()[:12]