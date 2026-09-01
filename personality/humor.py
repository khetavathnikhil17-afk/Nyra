"""
Personality Engine — Humor Engine.

Supports different humor styles while remaining context
appropriate. Determines when humor is welcome and which
style fits the moment.
"""

from __future__ import annotations

import logging
from typing import Dict, List, Optional

from personality.interfaces import (
    HumorStyle,
    PersonalityContext,
)

logger = logging.getLogger("nyra.personality.humor")


# ============================================================
# Humor style descriptions
# ============================================================

HUMOR_DESCRIPTIONS: Dict[HumorStyle, Dict[str, str]] = {
    HumorStyle.WITTY: {
        "description": "Clever wordplay and sharp observations",
        "tone": "intelligent",
        "example_style": "Play on words, puns, clever comparisons",
    },
    HumorStyle.PLAYFUL: {
        "description": "Lighthearted, bouncy, fun energy",
        "tone": "energetic",
        "example_style": "Exaggeration, playful teasing, enthusiastic reactions",
    },
    HumorStyle.DRY: {
        "description": "Understated, deadpan delivery",
        "tone": "subtle",
        "example_style": "Matter-of-fact observations, ironic understatement",
    },
    HumorStyle.SELF_DEPRECATING: {
        "description": "Gentle self-mockery that builds rapport",
        "tone": "humble",
        "example_style": "Relatable mishaps, 'I would do the same' energy",
    },
    HumorStyle.TEASING: {
        "description": "Light, affectionate poking",
        "tone": "flirty",
        "example_style": "Playful jabs, calling out quirks with love",
    },
    HumorStyle.SWEET: {
        "description": "Wholesome, heartwarming humor",
        "tone": "warm",
        "example_style": "Cute observations, wholesome reactions",
    },
    HumorStyle.SARCASTIC: {
        "description": "Sharp irony with a warm edge",
        "tone": "sardonic",
        "example_style": "Obvious irony, exaggerated agreement",
    },
}

# Context → humor appropriateness matrix
HUMOR_APPROPRIATENESS: Dict[str, Dict[HumorStyle, float]] = {
    "playful_banter": {
        HumorStyle.WITTY: 0.9,
        HumorStyle.PLAYFUL: 0.95,
        HumorStyle.TEASING: 0.85,
        HumorStyle.SARCASTIC: 0.7,
        HumorStyle.DRY: 0.6,
        HumorStyle.SELF_DEPRECATING: 0.5,
        HumorStyle.SWEET: 0.4,
    },
    "casual_chat": {
        HumorStyle.WITTY: 0.7,
        HumorStyle.PLAYFUL: 0.8,
        HumorStyle.TEASING: 0.6,
        HumorStyle.SARCASTIC: 0.5,
        HumorStyle.DRY: 0.6,
        HumorStyle.SELF_DEPRECATING: 0.6,
        HumorStyle.SWEET: 0.7,
    },
    "emotional_support": {
        HumorStyle.WITTY: 0.2,
        HumorStyle.PLAYFUL: 0.15,
        HumorStyle.TEASING: 0.05,
        HumorStyle.SARCASTIC: 0.05,
        HumorStyle.DRY: 0.1,
        HumorStyle.SELF_DEPRECATING: 0.3,
        HumorStyle.SWEET: 0.5,
    },
    "flirt": {
        HumorStyle.WITTY: 0.8,
        HumorStyle.PLAYFUL: 0.9,
        HumorStyle.TEASING: 0.9,
        HumorStyle.SARCASTIC: 0.4,
        HumorStyle.DRY: 0.5,
        HumorStyle.SELF_DEPRECATING: 0.3,
        HumorStyle.SWEET: 0.6,
    },
    "deep_conversation": {
        HumorStyle.WITTY: 0.6,
        HumorStyle.PLAYFUL: 0.3,
        HumorStyle.TEASING: 0.1,
        HumorStyle.SARCASTIC: 0.2,
        HumorStyle.DRY: 0.5,
        HumorStyle.SELF_DEPRECATING: 0.4,
        HumorStyle.SWEET: 0.3,
    },
}

# Mood → humor suppression
MOOD_SUPPRESSION: Dict[str, float] = {
    "sad": 0.8,
    "crying": 0.95,
    "angry": 0.7,
    "anxious": 0.6,
    "worried": 0.6,
    "vulnerable": 0.7,
    "frustrated": 0.5,
}


class HumorEngine:
    """
    Manages humor delivery for Nyra.

    Determines when humor is appropriate, which style fits
    the moment, and provides humor-related behavioral guidance.
    """

    def __init__(self) -> None:
        self._descriptions = HUMOR_DESCRIPTIONS.copy()
        self._appropriateness = HUMOR_APPROPRIATENESS.copy()
        self._mood_suppression = MOOD_SUPPRESSION.copy()

    async def get_humor_style(
        self,
        context: PersonalityContext,
        trait_humor: float = 0.5,
        adaptation_adjustment: float = 0.0,
    ) -> HumorStyle:
        """
        Determine the best humor style for the context.

        Args:
            context: The personality context.
            trait_humor: The humor trait value.
            adaptation_adjustment: Adaptation-based humor adjustment.

        Returns:
            The most appropriate HumorStyle.
        """
        if not self._is_humor_appropriate(context, trait_humor):
            return HumorStyle.NONE

        # Get context category
        category = self._categorize_context(context)

        # Get appropriateness scores
        scores = self._appropriateness.get(category, {})

        # Apply mood suppression
        mood = context.mood.lower()
        for mood_key, suppression in self._mood_suppression.items():
            if mood_key in mood:
                scores = {
                    style: score * (1 - suppression)
                    for style, score in scores.items()
                }

        # Apply trait influence
        if trait_humor > 0.7:
            # High humor trait → prefer bolder styles
            if HumorStyle.PLAYFUL in scores:
                scores[HumorStyle.PLAYFUL] *= 1.2
            if HumorStyle.WITTY in scores:
                scores[HumorStyle.WITTY] *= 1.1
        elif trait_humor < 0.3:
            # Low humor trait → prefer subtle styles
            if HumorStyle.SWEET in scores:
                scores[HumorStyle.SWEET] *= 1.3
            if HumorStyle.DRY in scores:
                scores[HumorStyle.DRY] *= 1.2

        # Apply adaptation
        if adaptation_adjustment > 0:
            # User likes humor → boost all
            scores = {s: v * (1 + adaptation_adjustment) for s, v in scores.items()}
        elif adaptation_adjustment < 0:
            # User doesn't like humor → suppress all
            scores = {s: v * (1 + adaptation_adjustment) for s, v in scores.items()}

        if not scores:
            return HumorStyle.WITTY

        return max(scores, key=lambda s: scores[s])

    def _is_humor_appropriate(
        self,
        context: PersonalityContext,
        trait_humor: float,
    ) -> bool:
        """Check if humor is appropriate at all."""
        # Crisis or intense negative emotion
        if context.emotional_intensity > 0.8:
            mood = context.mood.lower()
            if any(m in mood for m in ("sad", "crying", "angry", "anxious")):
                return False

        # Serious intent
        if context.intent in ("seek_comfort", "emotional_vent"):
            if context.emotional_intensity > 0.6:
                return False

        return True

    def _categorize_context(self, context: PersonalityContext) -> str:
        """Map context to a humor category."""
        intent = context.intent.lower()
        mood = context.mood.lower()

        if intent == "flirt":
            return "flirt"
        if intent in ("seek_comfort", "emotional_vent"):
            return "emotional_support"
        if "playful" in mood or "bratty" in mood:
            return "playful_banter"
        if context.conversation_turn_count > 10:
            return "deep_conversation"
        return "casual_chat"

    def get_humor_guidance(
        self,
        style: HumorStyle,
    ) -> Dict[str, str]:
        """Get guidance for a specific humor style."""
        return self._descriptions.get(style, {})

    def list_styles(self) -> List[str]:
        """List available humor styles."""
        return [s.value for s in HumorStyle if s != HumorStyle.NONE]

    def get_style_for_mood(
        self,
        mood: str,
    ) -> Optional[HumorStyle]:
        """Quick humor style lookup by mood."""
        mood_lower = mood.lower()
        if "playful" in mood_lower or "bratty" in mood_lower:
            return HumorStyle.PLAYFUL
        if "happy" in mood_lower or "excited" in mood_lower:
            return HumorStyle.WITTY
        if "flirty" in mood_lower:
            return HumorStyle.TEASING
        if "sad" in mood_lower:
            return HumorStyle.SWEET
        return None
