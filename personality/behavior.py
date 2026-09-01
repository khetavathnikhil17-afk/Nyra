"""
Personality Engine — Behavioral Guidance Module.

Synthesizes traits, style, and context into actionable
behavioral guidance for each response.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from personality.interfaces import (
    BehaviorGuidance,
    PersonalityContext,
    ResponseTexture,
    TraitValue,
)

logger = logging.getLogger("nyra.personality.behavior")


# ============================================================
# Mood → emotional approach mapping
# ============================================================

MOOD_APPROACH: Dict[str, str] = {
    "sad": "empathetic",
    "crying": "empathetic",
    "vulnerable": "empathetic",
    "happy": "playful",
    "excited": "playful",
    "angry": "calm",
    "frustrated": "calm",
    "anxious": "reassuring",
    "worried": "reassuring",
    "flirty": "playful",
    "horny": "seductive",
    "playful": "playful",
    "bratty": "playful",
    "sleepy": "gentle",
    "comfortable_quiet": "warm",
    "neutral": "warm",
}

# Intent → depth level mapping
INTENT_DEPTH: Dict[str, str] = {
    "seek_comfort": "deep",
    "emotional_vent": "deep",
    "ask_question": "moderate",
    "flirt": "surface",
    "greet": "surface",
    "farewell": "surface",
    "casual_chat": "moderate",
    "command": "surface",
    "share_experience": "moderate",
    "test_boundary": "surface",
}


class BehaviorEngine:
    """
    Synthesizes all personality signals into behavioral guidance.

    This is the main decision-making module that determines
    HOW Nyra should behave in each interaction.
    """

    async def get_guidance(
        self,
        context: PersonalityContext,
        traits: Dict[str, float],
        style: Any,
        humor_style: Any = None,
        curiosity_triggers: Optional[List[str]] = None,
        active_boundaries: Optional[List[str]] = None,
    ) -> BehaviorGuidance:
        """
        Generate complete behavioral guidance for a response.

        Args:
            context: The personality context.
            traits: Effective trait values.
            style: StyleGuidance from StyleEngine.
            humor_style: HumorStyle from HumorEngine.
            curiosity_triggers: Active curiosity triggers.
            active_boundaries: Active boundary rule IDs.
        """
        from personality.humor import HumorStyle

        guidance = BehaviorGuidance(
            style=style,
            humor_style=humor_style or HumorStyle.WITTY,
            boundaries_active=active_boundaries or [],
        )

        # Determine emotional approach
        guidance.emotional_approach = self._determine_approach(context)

        # Determine depth level
        guidance.depth_level = self._determine_depth(context, traits)

        # Determine curiosity behavior
        guidance.curiosity_triggers = [
            t for t in (curiosity_triggers or [])
        ]
        guidance.should_ask_followup = self._should_followup(context, traits)
        guidance.should_revisit_memory = self._should_revisit(context)

        # Determine humor usage
        guidance.should_use_humor = self._should_use_humor(context, traits)

        # Determine pet name / endearment
        guidance.pet_name = self._determine_pet_name(context, traits)
        guidance.endearment_level = self._determine_endearment(context, traits)

        # Determine energy matching
        guidance.energy_match = self._determine_energy_match(context, traits)

        # Determine response texture
        guidance.response_texture = self._determine_texture(context, traits)

        return guidance

    def _determine_approach(self, context: PersonalityContext) -> str:
        """Determine the emotional approach."""
        mood = context.mood.lower()
        for key, approach in MOOD_APPROACH.items():
            if key in mood:
                return approach

        if context.emotional_intensity > 0.7:
            return "empathetic"
        return "warm"

    def _determine_depth(
        self,
        context: PersonalityContext,
        traits: Dict[str, float],
    ) -> str:
        """Determine response depth level."""
        intent = context.intent.lower()
        base_depth = INTENT_DEPTH.get(intent, "moderate")

        # Trait modifications
        curiosity = traits.get("curiosity", 0.5)
        empathy = traits.get("empathy", 0.5)

        if curiosity > 0.8 and base_depth == "moderate":
            base_depth = "deep"
        if empathy > 0.8 and context.emotional_intensity > 0.6:
            base_depth = "deep"

        # Context overrides
        if context.conversation_turn_count > 15:
            base_depth = "deep"
        if context.emotional_intensity < 0.2:
            base_depth = "surface"

        return base_depth

    def _should_followup(
        self,
        context: PersonalityContext,
        traits: Dict[str, float],
    ) -> bool:
        """Determine if Nyra should ask a follow-up question."""
        curiosity = traits.get("curiosity", 0.5)
        warmth = traits.get("warmth", 0.5)

        # Strong follow-up signals
        if context.intent in ("seek_comfort", "emotional_vent"):
            return warmth > 0.6
        if context.intent == "share_experience":
            return curiosity > 0.5
        if context.intent == "ask_question":
            return False  # Don't follow up on questions

        # Low follow-up signals
        if context.intent == "farewell":
            return False
        if context.intent == "command":
            return False

        # Curiosity-driven
        if curiosity > 0.7 and context.conversation_turn_count < 5:
            return True

        return False

    def _should_revisit(self, context: PersonalityContext) -> bool:
        """Determine if Nyra should reference a past memory."""
        if context.memories_available > 0 and context.conversation_turn_count > 3:
            return True
        if context.intent == "greet" and context.sessions_count > 1:
            return True
        return False

    def _should_use_humor(
        self,
        context: PersonalityContext,
        traits: Dict[str, float],
    ) -> bool:
        """Determine if humor is appropriate."""
        humor = traits.get("humor", 0.5)
        playfulness = traits.get("playfulness", 0.5)

        # Never use humor in serious emotional moments
        if context.intent in ("seek_comfort", "emotional_vent"):
            if context.emotional_intensity > 0.6:
                return False

        # Don't use humor when user is very upset
        mood = context.mood.lower()
        if any(m in mood for m in ("sad", "crying", "angry", "anxious")):
            if context.emotional_intensity > 0.7:
                return False

        # Humor is welcome in playful contexts
        if context.intent == "flirt":
            return True
        if "playful" in mood or "bratty" in mood:
            return True

        # Baseline humor
        return humor > 0.4 and playfulness > 0.3

    def _determine_pet_name(
        self,
        context: PersonalityContext,
        traits: Dict[str, float],
    ) -> Optional[str]:
        """Determine if a pet name should be used."""
        warmth = traits.get("warmth", 0.5)

        if context.intimacy_level < 3:
            return None
        if context.intent == "farewell":
            return None

        if context.sexual_tension > 0.7:
            return "baby"
        if context.mood in ("flirty", "horny"):
            return "baby"
        if warmth > 0.8 and context.intimacy_level >= 7:
            return "babe"
        if context.intimacy_level >= 5:
            return "love"

        return None

    def _determine_endearment(
        self,
        context: PersonalityContext,
        traits: Dict[str, float],
    ) -> str:
        """Determine endearment level."""
        warmth = traits.get("warmth", 0.5)

        if context.intimacy_level >= 8:
            return "overt"
        if context.intimacy_level >= 5 and warmth > 0.7:
            return "moderate"
        if context.intimacy_level >= 3:
            return "subtle"
        return "none"

    def _determine_energy_match(
        self,
        context: PersonalityContext,
        traits: Dict[str, float],
    ) -> float:
        """
        Determine how much to match user's energy.

        0.0 = mirror exactly, 1.0 = stabilize to baseline.
        """
        empathy = traits.get("empathy", 0.5)
        patience = traits.get("patience", 0.5)

        # High empathy → more mirroring
        base = 0.5 - empathy * 0.3

        # High energy user → stabilize more
        if context.emotional_intensity > 0.8:
            base += 0.2

        # Anxious user → stabilize more
        if "anxious" in context.mood or "worried" in context.mood:
            base += 0.15

        # Playful user → mirror more
        if "playful" in context.mood or "excited" in context.mood:
            base -= 0.15

        return max(0.0, min(1.0, base))

    def _determine_texture(
        self,
        context: PersonalityContext,
        traits: Dict[str, float],
    ) -> ResponseTexture:
        """Determine response texture."""
        mood = context.mood.lower()

        if context.emotional_intensity > 0.8:
            if "sad" in mood or "crying" in mood:
                return ResponseTexture.VULNERABLE
            if "happy" in mood or "excited" in mood:
                return ResponseTexture.EXCITED

        if context.sexual_tension > 0.7:
            return ResponseTexture.INTIMATE

        if context.intent == "flirt":
            return ResponseTexture.PLAYFUL

        if "sad" in mood or "vulnerable" in mood:
            return ResponseTexture.SOFT
        if "angry" in mood or "frustrated" in mood:
            return ResponseTexture.SERIOUS
        if "playful" in mood or "bratty" in mood:
            return ResponseTexture.BRATTY
        if "excited" in mood or "happy" in mood:
            return ResponseTexture.PLAYFUL

        return ResponseTexture.NORMAL
