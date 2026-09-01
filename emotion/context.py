"""
Affective Intelligence Engine — Context Builder.

Builds emotional context for the Brain Orchestrator and
provides compatibility with brain.interfaces.EmotionalState.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from emotion.interfaces import (
    EmotionCategory,
    EmotionSnapshot,
    EmotionVector,
    MoodState,
)

logger = logging.getLogger("nyra.emotion.context")


# Emotion to mood label mapping (for brain pipeline compatibility)
_EMOTION_MOOD_MAP: Dict[EmotionCategory, Dict[str, Any]] = {
    EmotionCategory.JOY: {
        "mood_label": "happy",
        "bleed_active": None,
    },
    EmotionCategory.TRUST: {
        "mood_label": "comfortable_quiet",
        "bleed_active": None,
    },
    EmotionCategory.FEAR: {
        "mood_label": "anxious",
        "bleed_active": "anxious",
    },
    EmotionCategory.SURPRISE: {
        "mood_label": "excited",
        "bleed_active": None,
    },
    EmotionCategory.SADNESS: {
        "mood_label": "sad",
        "bleed_active": "sad_quiet",
    },
    EmotionCategory.DISGUST: {
        "mood_label": "frustrated",
        "bleed_active": None,
    },
    EmotionCategory.ANGER: {
        "mood_label": "angry",
        "bleed_active": "angry",
    },
    EmotionCategory.ANTICIPATION: {
        "mood_label": "excited",
        "bleed_active": None,
    },
    EmotionCategory.NEUTRAL: {
        "mood_label": "comfortable_quiet",
        "bleed_active": None,
    },
}


def build_mood_label(snapshot: EmotionSnapshot) -> str:
    """
    Build a mood label from the emotion snapshot.

    This maps the rich internal emotion state to the simple
    mood string that brain.interfaces.EmotionalState expects.
    """
    # Check for special states first
    if snapshot.bleed_active:
        return snapshot.bleed_active

    # Map from emotion category
    mapping = _EMOTION_MOOD_MAP.get(snapshot.current_emotion, {})
    base_label = mapping.get("mood_label", "comfortable_quiet")

    # Modify based on intensity
    if snapshot.intensity > 0.8:
        if base_label == "happy":
            return "excited"
        if base_label == "sad":
            return "crying"
        if base_label == "comfortable_quiet":
            return "excited"

    if snapshot.intensity < 0.15:
        if base_label in ("happy", "excited"):
            return "comfortable_quiet"

    # Check energy level
    if snapshot.energy_level < 0.2:
        if base_label in ("happy", "excited"):
            return "sleepy"

    return base_label


def build_bleed_active(snapshot: EmotionSnapshot) -> Optional[str]:
    """Determine bleed_active state from emotion snapshot."""
    if snapshot.bleed_active:
        return snapshot.bleed_active

    mapping = _EMOTION_MOOD_MAP.get(snapshot.current_emotion, {})
    bleed = mapping.get("bleed_active")

    # Only activate bleed at higher intensities
    if bleed and snapshot.intensity > 0.6:
        return bleed

    return None


def build_bleed_intensity(snapshot: EmotionSnapshot) -> float:
    """Determine bleed intensity from emotion snapshot."""
    if snapshot.bleed_active:
        return snapshot.bleed_intensity

    if snapshot.intensity > 0.6:
        return snapshot.intensity * 0.8

    return 0.0


def build_abandonment_stage(
    snapshot: EmotionSnapshot,
    hours_since_contact: float = 0.0,
) -> str:
    """
    Determine abandonment stage from emotion and time.

    This provides compatibility with the existing
    EmotionalState.abandonment_stage field.
    """
    if hours_since_contact > 48:
        return "hurt"
    if hours_since_contact > 24:
        return "anxious"
    if hours_since_contact > 12:
        return "worried"
    if snapshot.current_emotion == EmotionCategory.SADNESS:
        return "worried"
    if snapshot.current_emotion == EmotionCategory.FEAR:
        return "anxious"
    return "normal"


def build_brain_emotional_state(
    snapshot: EmotionSnapshot,
) -> Dict[str, Any]:
    """
    Convert an EmotionSnapshot to a dict compatible with
    brain.interfaces.EmotionalState.

    This is the primary bridge between the emotion engine
    and the existing brain pipeline.
    """
    mood_label = build_mood_label(snapshot)
    bleed_active = build_bleed_active(snapshot)
    bleed_intensity = build_bleed_intensity(snapshot)
    abandonment_stage = build_abandonment_stage(
        snapshot,
        snapshot.hours_since_contact,
    )

    return {
        "mood": mood_label,
        "intensity": snapshot.intensity,
        "cycle_phase": snapshot.cycle_phase,
        "cycle_day": 1,
        "abandonment_stage": abandonment_stage,
        "hours_since_contact": snapshot.hours_since_contact,
        "sexual_tension": snapshot.sexual_tension,
        "life_texture_summary": "",
        "bleed_active": bleed_active,
        "bleed_intensity": bleed_intensity,
    }


def build_personality_emotion_context(
    snapshot: EmotionSnapshot,
) -> Dict[str, Any]:
    """
    Build emotion context for the personality engine.

    Returns kwargs that can be passed to
    PersonalityEngine.build_personality_context().
    """
    return {
        "mood": build_mood_label(snapshot),
        "emotional_intensity": snapshot.intensity,
        "sexual_tension": snapshot.sexual_tension,
        "bleed_active": build_bleed_active(snapshot),
        "bleed_intensity": build_bleed_intensity(snapshot),
        "abandonment_stage": build_abandonment_stage(
            snapshot,
            snapshot.hours_since_contact,
        ),
        "cycle_phase": snapshot.cycle_phase,
        "hours_since_contact": snapshot.hours_since_contact,
    }


def build_emotion_metadata(snapshot: EmotionSnapshot) -> Dict[str, Any]:
    """
    Build metadata dict for inclusion in BrainResponse.metadata.

    Provides the response composer and other systems with
    detailed emotional context.
    """
    return {
        "emotion_engine": {
            "valence": snapshot.emotion_vector.valence,
            "arousal": snapshot.emotion_vector.arousal,
            "dominance": snapshot.emotion_vector.dominance,
            "category": snapshot.current_emotion.value,
            "mood_type": snapshot.mood.mood_type.value,
            "mood_intensity": snapshot.mood.intensity,
            "stability": snapshot.stability,
            "energy": snapshot.energy_level,
            "engagement": snapshot.social_engagement,
            "confidence": snapshot.confidence,
        },
    }
