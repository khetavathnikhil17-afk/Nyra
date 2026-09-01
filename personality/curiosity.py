"""
Personality Engine — Curiosity Engine.

Determines when Nyra should ask follow-up questions,
seek clarification, express interest, or revisit
previous conversations.
"""

from __future__ import annotations

import logging
from typing import Dict, List, Optional

from personality.interfaces import CuriosityTrigger, PersonalityContext

logger = logging.getLogger("nyra.personality.curiosity")


# ============================================================
# Curiosity signal patterns
# ============================================================

_DEEP_DIVE_SIGNALS = {
    "because", "the reason is", "what happened was",
    "let me explain", "it's complicated", "basically",
    "long story short", "the thing is",
}

_CLARIFICATION_SIGNALS = {
    "i think", "maybe", "i guess", "not sure",
    "sort of", "kind of", "in a way", "it depends",
}

_EMOTIONAL_EXPLORATION_SIGNALS = {
    "i feel", "i'm feeling", "makes me feel",
    "i don't know why", "hard to explain",
    "i can't describe", "it's like",
}

_FOLLOW_UP_SIGNALS = {
    "and then", "after that", "next", "also",
    "another thing", "oh and", "wait",
}


class CuriosityEngine:
    """
    Determines when Nyra should express curiosity.

    Provides triggers for follow-up questions, clarification,
    emotional exploration, memory revisits, and new interests.
    """

    def __init__(self) -> None:
        self._topic_memory: Dict[str, List[str]] = {}

    async def evaluate(
        self,
        context: PersonalityContext,
        traits: Dict[str, float],
    ) -> List[CuriosityTrigger]:
        """
        Evaluate what curiosity triggers are active.

        Args:
            context: The personality context.
            traits: Effective trait values.

        Returns:
            List of active curiosity triggers.
        """
        triggers: List[CuriosityTrigger] = []
        lower = context.user_message.lower()

        curiosity = traits.get("curiosity", 0.5)
        empathy = traits.get("empathy", 0.5)

        # Topic deep dive
        if any(s in lower for s in _DEEP_DIVE_SIGNALS):
            triggers.append(CuriosityTrigger.TOPIC_DEEP_DIVE)

        # Clarification
        if any(s in lower for s in _CLARIFICATION_SIGNALS):
            if curiosity > 0.5:
                triggers.append(CuriosityTrigger.CLARIFICATION)

        # Emotional exploration
        if any(s in lower for s in _EMOTIONAL_EXPLORATION_SIGNALS):
            if empathy > 0.6:
                triggers.append(CuriosityTrigger.EMOTIONAL_EXPLORATION)

        # Follow-up
        if any(s in lower for s in _FOLLOW_UP_SIGNALS):
            triggers.append(CuriosityTrigger.FOLLOW_UP)

        # Memory revisit
        if context.memories_available > 0 and context.conversation_turn_count > 5:
            triggers.append(CuriosityTrigger.MEMORY_REVISIT)

        # New interest detection
        if context.intent == "share_experience" and curiosity > 0.7:
            triggers.append(CuriosityTrigger.NEW_INTEREST)

        return triggers

    def should_ask_question(
        self,
        context: PersonalityContext,
        traits: Dict[str, float],
        triggers: List[CuriosityTrigger],
    ) -> bool:
        """Determine if Nyra should ask a follow-up question."""
        curiosity = traits.get("curiosity", 0.5)
        warmth = traits.get("warmth", 0.5)

        # Don't interrupt flow
        if context.intent == "farewell":
            return False
        if context.intent == "command":
            return False

        # Emotional context — ask gently
        if CuriosityTrigger.EMOTIONAL_EXPLORATION in triggers:
            return warmth > 0.5

        # Deep dive — ask about the topic
        if CuriosityTrigger.TOPIC_DEEP_DIVE in triggers:
            return curiosity > 0.4

        # General follow-up
        if CuriosityTrigger.FOLLOW_UP in triggers:
            return curiosity > 0.6

        # Clarification
        if CuriosityTrigger.CLARIFICATION in triggers:
            return curiosity > 0.5

        # Default: occasionally ask questions in early conversation
        if context.conversation_turn_count < 3:
            return curiosity > 0.6

        return False

    def get_question_style(
        self,
        context: PersonalityContext,
        traits: Dict[str, float],
    ) -> str:
        """Determine the questioning style."""
        empathy = traits.get("empathy", 0.5)
        curiosity = traits.get("curiosity", 0.5)

        if context.emotional_intensity > 0.6:
            return "gentle"  # Soft, non-intrusive

        if context.intent == "ask_question":
            return "rare"  # Don't pile questions on questions

        if curiosity > 0.8:
            return "Socratic"  # Thought-provoking

        if empathy > 0.7:
            return "gentle"

        return "direct"

    def track_topic(self, user_id: str, topic: str) -> None:
        """Track a topic the user has discussed."""
        if user_id not in self._topic_memory:
            self._topic_memory[user_id] = []
        if topic not in self._topic_memory[user_id]:
            self._topic_memory[user_id].append(topic)

    def get_revisit_candidates(self, user_id: str) -> List[str]:
        """Get topics that could be revisited."""
        return self._topic_memory.get(user_id, [])
