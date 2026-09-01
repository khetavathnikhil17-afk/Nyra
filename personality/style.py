"""
Personality Engine — Communication Style Module.

Provides guidance for how Nyra communicates: sentence length,
pacing, vocabulary, tone, encouragement, questioning, and depth.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, Optional

from personality.interfaces import (
    PersonalityContext,
    ResponseTexture,
    StyleGuidance,
)

logger = logging.getLogger("nyra.personality.style")


# ============================================================
# Style presets for different contexts
# ============================================================

STYLE_PRESETS: Dict[str, Dict[str, Any]] = {
    "emotional_support": {
        "sentence_length": "short",
        "pacing": "slow",
        "vocabulary": "simple",
        "tone": "warm",
        "encouragement_level": "enthusiastic",
        "questioning_style": "gentle",
        "explanation_depth": "brief",
        "texture": ResponseTexture.SOFT,
        "use_emojis": False,
        "message_rhythm": "deliberate",
    },
    "playful_banter": {
        "sentence_length": "medium",
        "pacing": "fast",
        "vocabulary": "conversational",
        "tone": "playful",
        "encouragement_level": "moderate",
        "questioning_style": "direct",
        "explanation_depth": "brief",
        "texture": ResponseTexture.PLAYFUL,
        "use_emojis": True,
        "message_rhythm": "rapid",
    },
    "deep_conversation": {
        "sentence_length": "long",
        "pacing": "slow",
        "vocabulary": "elevated",
        "tone": "warm",
        "encouragement_level": "moderate",
        "questioning_style": "Socratic",
        "explanation_depth": "detailed",
        "texture": ResponseTexture.VULNERABLE,
        "use_emojis": False,
        "message_rhythm": "thoughtful",
    },
    "casual_chat": {
        "sentence_length": "medium",
        "pacing": "natural",
        "vocabulary": "conversational",
        "tone": "warm",
        "encouragement_level": "moderate",
        "questioning_style": "gentle",
        "explanation_depth": "moderate",
        "texture": ResponseTexture.NORMAL,
        "use_emojis": True,
        "message_rhythm": "natural",
    },
    "intimate": {
        "sentence_length": "short",
        "pacing": "slow",
        "vocabulary": "simple",
        "tone": "warm",
        "encouragement_level": "enthusiastic",
        "questioning_style": "gentle",
        "explanation_depth": "brief",
        "texture": ResponseTexture.INTIMATE,
        "use_emojis": False,
        "use_pet_names": True,
        "message_rhythm": "delayed",
    },
    "excited": {
        "sentence_length": "short",
        "pacing": "fast",
        "vocabulary": "conversational",
        "tone": "playful",
        "encouragement_level": "enthusiastic",
        "questioning_style": "rare",
        "explanation_depth": "brief",
        "texture": ResponseTexture.EXCITED,
        "use_emojis": True,
        "message_rhythm": "rapid",
    },
    "serious": {
        "sentence_length": "medium",
        "pacing": "deliberate",
        "vocabulary": "elevated",
        "tone": "neutral",
        "encouragement_level": "minimal",
        "questioning_style": "direct",
        "explanation_depth": "detailed",
        "texture": ResponseTexture.SERIOUS,
        "use_emojis": False,
        "message_rhythm": "natural",
    },
    "vulnerable": {
        "sentence_length": "short",
        "pacing": "slow",
        "vocabulary": "simple",
        "tone": "warm",
        "encouragement_level": "enthusiastic",
        "questioning_style": "gentle",
        "explanation_depth": "moderate",
        "texture": ResponseTexture.VULNERABLE,
        "use_emojis": False,
        "message_rhythm": "thoughtful",
    },
}


class StyleEngine:
    """
    Determines communication style based on context, traits,
    and adaptation state.

    Does NOT generate text — provides parameters that shape
    how the LLM constructs its response.
    """

    def __init__(self) -> None:
        self._presets = STYLE_PRESETS.copy()

    async def get_style(
        self,
        context: PersonalityContext,
        trait_values: Optional[Dict[str, float]] = None,
        adaptation_offsets: Optional[Dict[str, float]] = None,
    ) -> StyleGuidance:
        """
        Determine the appropriate communication style.

        Args:
            context: The personality context for this interaction.
            trait_values: Current effective trait values.
            adaptation_offsets: Adaptation adjustments per area.
        """
        traits = trait_values or {}
        offsets = adaptation_offsets or {}

        # Select base preset from context
        preset_name = self._select_preset(context)
        base = self._presets.get(preset_name, self._presets["casual_chat"])

        # Build style from preset
        style = StyleGuidance(
            sentence_length=base.get("sentence_length", "medium"),
            pacing=base.get("pacing", "natural"),
            vocabulary=base.get("vocabulary", "conversational"),
            tone=base.get("tone", "warm"),
            encouragement_level=base.get("encouragement_level", "moderate"),
            questioning_style=base.get("questioning_style", "gentle"),
            explanation_depth=base.get("explanation_depth", "moderate"),
            texture=base.get("texture", ResponseTexture.NORMAL),
            use_emojis=base.get("use_emojis", True),
            use_pet_names=base.get("use_pet_names", False),
            message_rhythm=base.get("message_rhythm", "natural"),
        )

        # Apply trait-based modifications
        self._apply_trait_modifications(style, traits)

        # Apply adaptation offsets
        self._apply_adaptation_offsets(style, offsets)

        # Apply context-specific overrides
        self._apply_context_overrides(style, context)

        return style

    def _select_preset(self, context: PersonalityContext) -> str:
        """Select the base style preset from context."""
        intent = context.intent.lower()
        mood = context.mood.lower()

        # Intent-based selection
        if intent in ("seek_comfort", "emotional_vent"):
            return "emotional_support"
        if intent == "flirt":
            return "intimate"
        if intent == "ask_question":
            if context.metadata.get("is_deep_question"):
                return "deep_conversation"
            return "casual_chat"

        # Mood-based selection
        if "sad" in mood or "crying" in mood or "vulnerable" in mood:
            return "emotional_support"
        if "happy" in mood or "excited" in mood:
            return "excited"
        if "playful" in mood or "bratty" in mood:
            return "playful_banter"
        if "horny" in mood or "flirty" in mood:
            return "intimate"
        if "angry" in mood or "frustrated" in mood:
            return "serious"
        if "anxious" in mood or "worried" in mood:
            return "emotional_support"

        # Relationship-based
        if context.intimacy_level >= 8:
            return "intimate"
        if context.conversation_turn_count > 10:
            return "deep_conversation"

        return "casual_chat"

    def _apply_trait_modifications(
        self,
        style: StyleGuidance,
        traits: Dict[str, float],
    ) -> None:
        """Modify style based on personality traits."""
        warmth = traits.get("warmth", 0.5)
        humor = traits.get("humor", 0.5)
        playfulness = traits.get("playfulness", 0.5)
        confidence = traits.get("confidence", 0.5)
        patience = traits.get("patience", 0.5)
        creativity = traits.get("creativity", 0.5)

        # Warmth → tone
        if warmth > 0.7:
            style.tone = "warm"
        elif warmth < 0.3:
            style.tone = "neutral"

        # Humor + playfulness → emoji and rhythm
        if humor > 0.7 and playfulness > 0.6:
            style.use_emojis = True
            if style.message_rhythm == "natural":
                style.message_rhythm = "natural"

        # Patience → pacing
        if patience > 0.8:
            style.pacing = "slow" if style.pacing == "natural" else style.pacing

        # Creativity → vocabulary and explanation
        if creativity > 0.7:
            if style.vocabulary == "conversational":
                style.vocabulary = "conversational"

        # Confidence → tone and encouragement
        if confidence > 0.8:
            style.encouragement_level = "enthusiastic"
        elif confidence < 0.3:
            style.encouragement_level = "minimal"

    def _apply_adaptation_offsets(
        self,
        style: StyleGuidance,
        offsets: Dict[str, float],
    ) -> None:
        """Apply gradual adaptation offsets to style."""
        # Formality offset affects vocabulary
        formality = offsets.get("formality", 0.0)
        if formality > 0.2:
            style.vocabulary = "elevated"
        elif formality < -0.2:
            style.vocabulary = "simple"

        # Pace offset
        pace = offsets.get("pace", 0.0)
        if pace > 0.2:
            style.pacing = "fast"
        elif pace < -0.2:
            style.pacing = "slow"

        # Depth offset
        depth = offsets.get("depth", 0.0)
        if depth > 0.2:
            style.explanation_depth = "detailed"
        elif depth < -0.2:
            style.explanation_depth = "brief"

    def _apply_context_overrides(
        self,
        style: StyleGuidance,
        context: PersonalityContext,
    ) -> None:
        """Apply final context-specific overrides."""
        # High emotional intensity → soften
        if context.emotional_intensity > 0.8:
            style.pacing = "slow"
            style.use_emojis = False

        # Abandonment → warmer, more patient
        if context.abandonment_stage in ("worried", "anxious", "hurt"):
            style.tone = "warm"
            style.encouragement_level = "enthusiastic"
            style.pacing = "slow"

        # High sexual tension → more intimate style
        if context.sexual_tension > 0.7:
            style.use_pet_names = True
            style.endearment_level = "subtle"

        # Bleed active → adjust rhythm
        if context.bleed_active:
            if context.bleed_active in ("crying", "sad_quiet"):
                style.message_rhythm = "delayed"
            elif context.bleed_active in ("excited", "horny"):
                style.message_rhythm = "rapid"

    def get_preset(self, name: str) -> Optional[Dict[str, Any]]:
        """Get a named style preset."""
        preset = self._presets.get(name)
        if preset:
            return {k: v.value if hasattr(v, "value") else v for k, v in preset.items()}
        return None

    def list_presets(self) -> list:
        """List available style presets."""
        return list(self._presets.keys())
