"""
Routines Engine — Detects and tracks recurring routines.

Recognizes patterns like "Morning coffee", "Gym every Monday",
"Friday coding", "Sunday family dinner", "Late-night studying".
Automatically recognizes changes over time.
"""

from __future__ import annotations

import hashlib
import logging
import re
import time
from typing import Dict, List, Optional

from brain.exceptions import ReflectionError
from brain.interfaces import (
    ConversationAnalysis,
    Routine,
)

logger = logging.getLogger("nyra.brain.routines")

_ROUTINE_PATTERNS = [
    (re.compile(r"\bmorning\s+coffee\b", re.I), "Morning coffee"),
    (re.compile(r"\bcoffee\s+in\s+the\s+morning\b", re.I), "Morning coffee"),
    (re.compile(r"\bgym\b.*\b(monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b", re.I), "Gym routine"),
    (re.compile(r"\b(friday|saturday|sunday).*\b(coding|programming|work)\b", re.I), "Weekend coding"),
    (re.compile(r"\b(monday|tuesday|wednesday|thursday|friday).*\b(coding|programming|work)\b", re.I), "Weekly coding"),
    (re.compile(r"\bsunday.*family.*dinner\b", re.I), "Sunday family dinner"),
    (re.compile(r"\blate.?night.*(study|work|code)\b", re.I), "Late-night study/work"),
    (re.compile(r"\b(every day|everyday|daily).*\b(.+?)\b", re.I), "Daily habit"),
    (re.compile(r"\b(monday|tuesday|wednesday|thursday|friday|saturday|sunday).*\b(.+?)\b", re.I), "Weekly habit"),
    (re.compile(r"\b(every morning|every evening|every night)\b", re.I), "Recurring time-based routine"),
]

_TIME_KEYWORDS = {
    "morning": ["morning", "wake", "coffee", "breakfast"],
    "evening": ["evening", "night", "dinner", "late"],
    "weekend": ["weekend", "saturday", "sunday", "friday"],
    "weekday": ["monday", "tuesday", "wednesday", "thursday", "friday"],
}


class RoutinesEngine:
    """Detects and tracks recurring routines for users."""

    def __init__(self) -> None:
        self._routines: Dict[str, List[Routine]] = {}
        self._detection_history: Dict[str, List[Dict[str, str]]] = {}

    async def detect_routines(
        self,
        user_id: str,
        conversation_analysis: ConversationAnalysis,
    ) -> List[Routine]:
        """Detect routines from a conversation analysis."""
        detected: List[Routine] = []
        msg = conversation_analysis.user_message.lower() if conversation_analysis.user_message else ""

        for pattern, name in _ROUTINE_PATTERNS:
            if pattern.search(msg):
                routine = await self._register_routine(
                    user_id=user_id,
                    name=name,
                    pattern=pattern.pattern,
                    frequency=self._infer_frequency(msg),
                    associated_topics=conversation_analysis.topics,
                )
                if routine:
                    detected.append(routine)

        for kw in conversation_analysis.routine_keywords:
            routine = await self._register_routine(
                user_id=user_id,
                name=f"Routine: {kw}",
                pattern=kw,
                frequency="unknown",
                associated_topics=conversation_analysis.topics,
            )
            if routine:
                detected.append(routine)

        return detected

    async def get_routines(self, user_id: str) -> List[Routine]:
        """Get all detected routines for a user."""
        return self._routines.get(user_id, [])

    async def get_routine(self, routine_id: str) -> Optional[Routine]:
        """Get a specific routine by ID."""
        for user_routines in self._routines.values():
            for routine in user_routines:
                if routine.routine_id == routine_id:
                    return routine
        return None

    async def detect_changes(
        self, user_id: str
    ) -> List[Dict[str, str]]:
        """Detect changes in routine patterns over time."""
        history = self._detection_history.get(user_id, [])
        changes: List[Dict[str, str]] = []

        if len(history) < 2:
            return changes

        recent = history[-5:]
        older = history[-10:-5] if len(history) >= 10 else history[:5]

        recent_set = set(h["routine"] for h in recent)
        older_set = set(h["routine"] for h in older)

        new_routines = recent_set - older_set
        for routine in new_routines:
            changes.append({"change": "new", "routine": routine})

        removed = older_set - recent_set
        for routine in removed:
            changes.append({"change": "removed", "routine": routine})

        return changes

    async def reset_routines(self, user_id: str) -> None:
        """Reset all routines for a user."""
        self._routines.pop(user_id, None)
        self._detection_history.pop(user_id, None)

    def _infer_frequency(self, message: str) -> str:
        """Infer the frequency of a routine from message context."""
        msg = message.lower()

        if any(kw in msg for kw in ["every day", "everyday", "daily"]):
            return "daily"
        if any(kw in msg for kw in ["every week", "weekly", "each week"]):
            return "weekly"
        if any(kw in msg for kw in ["every month", "monthly"]):
            return "monthly"
        if any(kw in msg for kw in ["every monday", "every tuesday", "every wednesday", "every thursday", "every friday", "every saturday", "every sunday"]):
            return "weekly"

        return "unknown"

    def _generate_routine_id(self, user_id: str, name: str, pattern: str) -> str:
        """Generate a unique ID for a routine."""
        raw = f"{user_id}:{name}:{pattern}"
        return hashlib.md5(raw.encode()).hexdigest()[:12]

    async def _register_routine(
        self,
        user_id: str,
        name: str,
        pattern: str,
        frequency: str,
        associated_topics: List[str],
    ) -> Optional[Routine]:
        """Register a new or update an existing routine."""
        routine_id = self._generate_routine_id(user_id, name, pattern)
        existing_routines = self._routines.get(user_id, [])

        for routine in existing_routines:
            if routine.routine_id == routine_id:
                routine.occurrence_count += 1
                routine.last_occurred = str(time.time())
                return routine

        routine = Routine(
            user_id=user_id,
            routine_id=routine_id,
            name=name,
            pattern=pattern,
            frequency=frequency,
            first_detected=str(time.time()),
            last_occurred=str(time.time()),
            occurrence_count=1,
            confidence=0.5,
            associated_topics=associated_topics,
        )
        existing_routines.append(routine)
        self._routines[user_id] = existing_routines

        history = self._detection_history.setdefault(user_id, [])
        history.append({
            "routine": name,
            "timestamp": str(time.time()),
            "confidence": "0.5",
        })

        return routine