"""
Affective Intelligence Engine — Persistent Mood System.

Mood evolves slowly over time, influenced by conversation quality,
user interactions, shared experiences, and relationship history.
Moods persist across conversations with natural decay.
"""

from __future__ import annotations

import logging
import time
from typing import Dict, Optional

from emotion.interfaces import (
    AffectiveConfig,
    EmotionCategory,
    EmotionVector,
    MoodState,
    MoodType,
)

logger = logging.getLogger("nyra.emotion.mood")


# Mood influence rules: which emotions shift mood toward which types
_MOOD_INFLUENCE_MAP: Dict[EmotionCategory, Dict[MoodType, float]] = {
    EmotionCategory.JOY: {
        MoodType.CONTENT: 0.3,
        MoodType.EUPHORIC: 0.1,
        MoodType.ENERGETIC: 0.2,
    },
    EmotionCategory.TRUST: {
        MoodType.CALM: 0.2,
        MoodType.CONTENT: 0.15,
    },
    EmotionCategory.FEAR: {
        MoodType.ANXIOUS: 0.3,
        MoodType.IRRITABLE: 0.1,
    },
    EmotionCategory.SURPRISE: {
        MoodType.ENERGETIC: 0.1,
        MoodType.ANXIOUS: 0.05,
    },
    EmotionCategory.SADNESS: {
        MoodType.MELANCHOLY: 0.3,
        MoodType.REFLECTIVE: 0.1,
    },
    EmotionCategory.DISGUST: {
        MoodType.IRRITABLE: 0.2,
        MoodType.MELANCHOLY: 0.1,
    },
    EmotionCategory.ANGER: {
        MoodType.IRRITABLE: 0.3,
        MoodType.ENERGETIC: 0.1,
    },
    EmotionCategory.ANTICIPATION: {
        MoodType.ENERGETIC: 0.15,
        MoodType.REFLECTIVE: 0.1,
    },
}


class MoodEngine:
    """
    Manages persistent background mood for users.

    Moods evolve gradually and persist across conversations.
    They provide the emotional baseline that colors all interactions.
    """

    def __init__(self, config: Optional[AffectiveConfig] = None) -> None:
        self._config = config or AffectiveConfig()
        self._moods: Dict[str, MoodState] = {}

    def get_mood(self, user_id: str) -> MoodState:
        """Get or create the mood for a user."""
        if user_id not in self._moods:
            self._moods[user_id] = MoodState(
                mood_type=MoodType.NEUTRAL,
                intensity=0.2,
                stability=0.7,
                created_at=time.time(),
                last_influenced=time.time(),
            )
        return self._moods[user_id]

    def update_mood(
        self,
        user_id: str,
        emotion_category: EmotionCategory,
        emotion_intensity: float,
    ) -> MoodState:
        """
        Update mood based on an emotional experience.

        Args:
            user_id: The user.
            emotion_category: The dominant emotion category.
            emotion_intensity: How intense the emotion was (0.0-1.0).

        Returns:
            Updated mood state.
        """
        mood = self.get_mood(user_id)
        now = time.time()

        # Apply time decay first
        self._apply_time_decay(mood, now)

        # Get influence rules for this emotion
        influences = _MOOD_INFLUENCE_MAP.get(emotion_category, {})
        if not influences:
            return mood

        # Calculate mood shift
        weight = self._config.mood_influence_weight * emotion_intensity
        for target_mood, strength in influences.items():
            shift = strength * weight
            if mood.mood_type == target_mood:
                # Reinforcing current mood
                mood.intensity = min(1.0, mood.intensity + shift)
            else:
                # Shifting toward new mood
                transition_prob = shift * 0.3  # 30% chance per unit
                if mood.intensity < 0.3 or transition_prob > 0.5:
                    # Low current intensity or strong influence → shift
                    old_type = mood.mood_type
                    mood.mood_type = target_mood
                    mood.intensity = max(0.1, mood.intensity * 0.5 + shift)
                    logger.debug(
                        "Mood shifted: %s → %s (intensity=%.2f)",
                        old_type.value, mood.mood_type.value, mood.intensity,
                    )

        mood.last_influenced = now
        mood.influence_count += 1
        return mood

    def update_mood_from_sentiment(
        self,
        user_id: str,
        sentiment: str,
        intensity: float = 0.5,
    ) -> MoodState:
        """Update mood from sentiment analysis results."""
        mood = self.get_mood(user_id)

        sentiment_map = {
            "very_positive": (MoodType.CONTENT, 0.3),
            "positive": (MoodType.CONTENT, 0.15),
            "neutral": (None, 0.0),
            "negative": (MoodType.MELANCHOLY, 0.1),
            "very_negative": (MoodType.MELANCHOLY, 0.25),
        }

        result = sentiment_map.get(sentiment, (None, 0.0))
        target_mood, base_shift = result

        if target_mood is None:
            return mood

        shift = base_shift * intensity * self._config.mood_influence_weight

        if mood.mood_type == target_mood:
            mood.intensity = min(1.0, mood.intensity + shift)
        else:
            if mood.intensity < 0.3 or shift > 0.15:
                mood.mood_type = target_mood
                mood.intensity = max(0.1, shift)

        mood.last_influenced = time.time()
        mood.influence_count += 1
        return mood

    def apply_natural_decay(self, user_id: str) -> MoodState:
        """
        Apply natural mood decay toward neutral.

        Called periodically to prevent mood from persisting
        at extreme values indefinitely.
        """
        mood = self.get_mood(user_id)
        now = time.time()
        self._apply_time_decay(mood, now)

        # Gradually pull mood toward neutral
        if mood.mood_type != MoodType.NEUTRAL:
            mood.intensity -= self._config.mood_recovery_speed
            if mood.intensity <= 0.05:
                mood.mood_type = MoodType.NEUTRAL
                mood.intensity = 0.2
                logger.debug("Mood recovered to neutral for user %s", user_id)

        return mood

    def _apply_time_decay(self, mood: MoodState, now: float) -> None:
        """Apply time-based decay to mood intensity."""
        hours_elapsed = (now - mood.last_influenced) / 3600.0
        if hours_elapsed <= 0:
            return

        # Exponential decay based on time
        decay_factor = self._config.mood_decay_rate * hours_elapsed
        mood.intensity = max(0.0, mood.intensity * (1.0 - decay_factor))
        mood.decay_accumulator += decay_factor

    def get_mood_influence_on_vector(
        self,
        user_id: str,
    ) -> EmotionVector:
        """
        Get the mood's influence on the emotion vector.

        Returns an offset to add to the base emotion vector.
        """
        mood = self.get_mood(user_id)
        influence = EmotionVector()

        mood_valence_map = {
            MoodType.CONTENT: 0.2,
            MoodType.EUPHORIC: 0.4,
            MoodType.ENERGETIC: 0.1,
            MoodType.CALM: 0.1,
            MoodType.ANXIOUS: -0.2,
            MoodType.IRRITABLE: -0.2,
            MoodType.MELANCHOLY: -0.3,
            MoodType.REFLECTIVE: -0.05,
            MoodType.NEUTRAL: 0.0,
        }

        mood_arousal_map = {
            MoodType.CONTENT: 0.1,
            MoodType.EUPHORIC: 0.4,
            MoodType.ENERGETIC: 0.3,
            MoodType.CALM: -0.2,
            MoodType.ANXIOUS: 0.3,
            MoodType.IRRITABLE: 0.2,
            MoodType.MELANCHOLY: -0.1,
            MoodType.REFLECTIVE: -0.15,
            MoodType.NEUTRAL: 0.0,
        }

        valence_offset = mood_valence_map.get(mood.mood_type, 0.0)
        arousal_offset = mood_arousal_map.get(mood.mood_type, 0.0)

        influence.valence = valence_offset * mood.intensity
        influence.arousal = arousal_offset * mood.intensity

        return influence

    def get_mood_label(self, user_id: str) -> str:
        """Get a human-readable mood label for the brain pipeline."""
        mood = self.get_mood(user_id)
        label_map = {
            MoodType.CONTENT: "content",
            MoodType.MELANCHOLY: "melancholy",
            MoodType.ENERGETIC: "energetic",
            MoodType.CALM: "calm",
            MoodType.ANXIOUS: "anxious",
            MoodType.IRRITABLE: "irritable",
            MoodType.EUPHORIC: "euphoric",
            MoodType.REFLECTIVE: "reflective",
            MoodType.NEUTRAL: "comfortable_quiet",
        }
        return label_map.get(mood.mood_type, "comfortable_quiet")

    def set_mood_directly(
        self,
        user_id: str,
        mood_type: MoodType,
        intensity: float = 0.5,
    ) -> MoodState:
        """Set mood directly (for testing or initialization)."""
        mood = self.get_mood(user_id)
        mood.mood_type = mood_type
        mood.intensity = max(0.0, min(1.0, intensity))
        mood.last_influenced = time.time()
        return mood

    def to_dict(self, user_id: str) -> Dict:
        """Serialize mood state."""
        return self.get_mood(user_id).to_dict()

    def from_dict(self, user_id: str, data: Dict) -> MoodState:
        """Deserialize mood state."""
        mood = MoodState.from_dict(data)
        self._moods[user_id] = mood
        return mood
