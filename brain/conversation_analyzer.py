"""
Conversation Analyzer — Converts brain Context into ConversationAnalysis
for the Long-Term Relationship & Life Timeline Engine.

This acts as a bridge between the existing brain pipeline and the
new relationship/timeline/personal history systems.
"""

from __future__ import annotations

import logging
from typing import List

from brain.interfaces import (
    BrainResponse,
    Context,
    ConversationAnalysis,
)

logger = logging.getLogger("nyra.brain.conversation_analyzer")

_RELATIONSHIP_KEYWORDS = [
    "trust", "safe", "comfort", "home", "always", "together",
    "shared", "bond", "connection", "understand",
    "appreciate", "grateful", "cherish", "miss", "need you",
    "love", "care about", "important", "meaningful",
]

_TIMELINE_KEYWORDS = [
    "birthday", "anniversary", "holiday", "christmas", "new year",
    "graduated", "promotion", "promoted", "new job", "moved",
    "vacation", "trip", "travel", "married", "marriage",
    "started", "finished", "completed", "born",
]

_MEMORY_KEYWORDS = [
    "remember", "remember when", "recall", "previous", "before",
    "last time", "earlier", "ago",
]

_ROUTINE_KEYWORDS = [
    "every day", "everyday", "daily", "every morning",
    "every evening", "every night", "every week", "weekly",
    "on monday", "on tuesday", "on wednesday",
    "on thursday", "on friday", "on saturday", "on sunday",
]

_MILESTONE_KEYWORDS = [
    "promotion", "married", "graduated", "launched",
    "100 days", "streak", "marathon", "published",
    "moved", "new home", "new city",
]

_PERSONAL_INFO_KEYWORDS = [
    "name", "age", "born", "live", "work", "job",
    "study", "school", "university", "college",
    "family", "parent", "child", "pet", "dog", "cat",
    "favorite", "prefer", "like", "dislike",
]

_STRESS_INDICATORS = [
    "stressed", "anxious", "overwhelmed", "exhausted",
    "tired", "frustrated", "angry", "upset",
    "can't sleep", "worried", "pressure",
]

_TRUST_SIGNALS = [
    "i trust", "i believe", "i have faith",
    "i'm comfortable", "i feel safe",
    "i can be myself", "i'm open",
]

_GOAL_KEYWORDS = [
    "goal", "want to", "aim to", "plan to",
    "trying to", "working on", "saving for",
    "dream of", "hope to",
]


class ConversationAnalyzer:
    """Converts brain Context into ConversationAnalysis for relationship engine."""

    async def analyze(
        self,
        context: Context,
        response: BrainResponse,
    ) -> ConversationAnalysis:
        """Convert a brain Context and BrainResponse into ConversationAnalysis."""
        analysis = ConversationAnalysis(
            user_message=context.user_message,
            user_id=context.user_id,
            emotional_state=context.emotional_state.mood,
            intent=context.input_analysis.intent.value,
            entities=context.input_analysis.entities,
            sentiment=context.input_analysis.sentiment.value,
            topics=context.input_analysis.keywords if hasattr(context.input_analysis, 'keywords') else [],
            trust_signals=self._extract_keywords(context.user_message, _TRUST_SIGNALS),
            relationship_keywords=self._extract_keywords(context.user_message, _RELATIONSHIP_KEYWORDS),
            timeline_keywords=self._extract_keywords(context.user_message, _TIMELINE_KEYWORDS),
            memory_keywords=self._extract_keywords(context.user_message, _MEMORY_KEYWORDS),
            routine_keywords=self._extract_keywords(context.user_message, _ROUTINE_KEYWORDS),
            milestone_keywords=self._extract_keywords(context.user_message, _MILESTONE_KEYWORDS),
            personal_info_keywords=self._extract_keywords(context.user_message, _PERSONAL_INFO_KEYWORDS),
            stress_indicators=self._extract_keywords(context.user_message, _STRESS_INDICATORS),
            goals_mentioned=self._extract_keywords(context.user_message, _GOAL_KEYWORDS),
            achievements_mentioned=[],
        )

        return analysis

    def _extract_keywords(
        self, message: str, keywords: List[str]
    ) -> List[str]:
        """Extract keywords from a message."""
        msg_lower = message.lower()
        found = []
        for kw in keywords:
            if kw in msg_lower:
                found.append(kw)
        return found