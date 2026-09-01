"""
Affective Intelligence Engine — Core State Management.

Manages the multi-dimensional emotional state for each user.
State evolves naturally based on interactions without abrupt changes.
"""

from __future__ import annotations

import logging
import time
from typing import Any, Dict, Optional

from emotion.interfaces import (
    AffectiveConfig,
    EmotionCategory,
    EmotionSnapshot,
    EmotionVector,
    MoodState,
    MoodType,
)

logger = logging.getLogger("nyra.emotion.state")


class EmotionalStateManager:
    """
    Manages the core emotional state for users.

    Maintains per-user emotional state that evolves naturally
    through interactions. State is never reset — it accumulates
    and decays gradually.
    """

    def __init__(self, config: Optional[AffectiveConfig] = None) -> None:
        self._config = config or AffectiveConfig()
        self._states: Dict[str, EmotionSnapshot] = {}

    def get_state(self, user_id: str) -> EmotionSnapshot:
        """Get or create the emotional state for a user."""
        if user_id not in self._states:
            self._states[user_id] = self._create_initial_state(user_id)
        return self._states[user_id]

    def _create_initial_state(self, user_id: str) -> EmotionSnapshot:
        """Create a fresh emotional state for a new user."""
        return EmotionSnapshot(
            emotion_vector=EmotionVector(valence=0.0, arousal=0.2, dominance=0.5),
            current_emotion=EmotionCategory.NEUTRAL,
            mood=MoodState(
                mood_type=MoodType.NEUTRAL,
                intensity=0.2,
                stability=0.7,
                created_at=time.time(),
                last_influenced=time.time(),
            ),
            intensity=0.2,
            stability=0.7,
            energy_level=0.5,
            social_engagement=0.2,
            confidence=self._config.confidence_baseline,
            timestamp=time.time(),
            user_id=user_id,
            mood_label="comfortable_quiet",
        )

    def update_valence(
        self,
        user_id: str,
        delta: float,
        *,
        clamp: bool = True,
    ) -> EmotionSnapshot:
        """
        Shift the emotional valence (positivity/negativity).

        Args:
            user_id: The user to update.
            delta: Change in valence (-1.0 to 1.0).
            clamp: Whether to clamp to bounds.

        Returns:
            Updated emotional state.
        """
        state = self.get_state(user_id)
        new_valence = state.emotion_vector.valence + delta
        if clamp:
            new_valence = max(
                self._config.min_valence,
                min(self._config.max_valence, new_valence),
            )
        state.emotion_vector.valence = new_valence
        state.current_emotion = state.emotion_vector.category
        state.timestamp = time.time()
        return state

    def update_arousal(
        self,
        user_id: str,
        delta: float,
        *,
        clamp: bool = True,
    ) -> EmotionSnapshot:
        """
        Shift the emotional arousal (activation level).

        Args:
            user_id: The user to update.
            delta: Change in arousal (can be negative).
            clamp: Whether to clamp to bounds.

        Returns:
            Updated emotional state.
        """
        state = self.get_state(user_id)
        new_arousal = state.emotion_vector.arousal + delta
        if clamp:
            new_arousal = max(
                self._config.min_arousal,
                min(self._config.max_arousal, new_arousal),
            )
        state.emotion_vector.arousal = new_arousal
        state.current_emotion = state.emotion_vector.category
        state.timestamp = time.time()
        return state

    def update_intensity(
        self,
        user_id: str,
        new_intensity: float,
    ) -> EmotionSnapshot:
        """Set the emotional intensity directly (0.0-1.0)."""
        state = self.get_state(user_id)
        state.intensity = max(
            self._config.min_intensity,
            min(self._config.max_intensity, new_intensity),
        )
        state.timestamp = time.time()
        return state

    def update_energy(self, user_id: str, delta: float) -> EmotionSnapshot:
        """Adjust energy level."""
        state = self.get_state(user_id)
        state.energy_level = max(0.0, min(1.0, state.energy_level + delta))
        state.timestamp = time.time()
        return state

    def update_engagement(self, user_id: str, delta: float) -> EmotionSnapshot:
        """Adjust social engagement level."""
        state = self.get_state(user_id)
        state.social_engagement = max(0.0, min(1.0, state.social_engagement + delta))
        state.timestamp = time.time()
        return state

    def update_confidence(self, user_id: str, delta: float) -> EmotionSnapshot:
        """Adjust confidence level."""
        state = self.get_state(user_id)
        state.confidence = max(0.0, min(1.0, state.confidence + delta))
        state.timestamp = time.time()
        return state

    def update_stability(self, user_id: str, delta: float) -> EmotionSnapshot:
        """Adjust emotional stability."""
        state = self.get_state(user_id)
        state.stability = max(0.0, min(1.0, state.stability + delta))
        state.timestamp = time.time()
        return state

    def apply_energy_decay(self, user_id: str) -> EmotionSnapshot:
        """Apply natural energy decay from emotional intensity."""
        state = self.get_state(user_id)
        if state.intensity > 0.5:
            drain = (state.intensity - 0.5) * self._config.energy_drain_rate
            state.energy_level = max(0.0, state.energy_level - drain)
        state.timestamp = time.time()
        return state

    def apply_engagement_decay(self, user_id: str) -> EmotionSnapshot:
        """Apply natural social engagement decay."""
        state = self.get_state(user_id)
        state.social_engagement = max(
            0.0,
            state.social_engagement - self._config.engagement_decay_rate,
        )
        state.timestamp = time.time()
        return state

    def apply_energy_recovery(self, user_id: str) -> EmotionSnapshot:
        """Apply natural energy recovery."""
        state = self.get_state(user_id)
        if state.energy_level < 0.5:
            state.energy_level = min(
                0.5,
                state.energy_level + self._config.energy_recovery_rate,
            )
        state.timestamp = time.time()
        return state

    def set_mood_label(
        self,
        user_id: str,
        label: str,
    ) -> EmotionSnapshot:
        """Set the mood label (maps to brain.interfaces.EmotionalState.mood)."""
        state = self.get_state(user_id)
        state.mood_label = label
        state.timestamp = time.time()
        return state

    def set_special_fields(
        self,
        user_id: str,
        *,
        sexual_tension: Optional[float] = None,
        bleed_active: Optional[str] = None,
        bleed_intensity: Optional[float] = None,
        abandonment_stage: Optional[str] = None,
        cycle_phase: Optional[str] = None,
        hours_since_contact: Optional[float] = None,
    ) -> EmotionSnapshot:
        """Set special emotional fields (compatibility layer)."""
        state = self.get_state(user_id)
        if sexual_tension is not None:
            state.sexual_tension = max(0.0, min(1.0, sexual_tension))
        if bleed_active is not None:
            state.bleed_active = bleed_active
        if bleed_intensity is not None:
            state.bleed_intensity = max(0.0, min(1.0, bleed_intensity))
        if abandonment_stage is not None:
            state.abandonment_stage = abandonment_stage
        if cycle_phase is not None:
            state.cycle_phase = cycle_phase
        if hours_since_contact is not None:
            state.hours_since_contact = max(0.0, hours_since_contact)
        state.timestamp = time.time()
        return state

    def to_brain_emotional_state(self, user_id: str) -> Dict[str, Any]:
        """
        Convert to a dict compatible with brain.interfaces.EmotionalState.

        This is the bridge between the emotion engine and the brain pipeline.
        """
        state = self.get_state(user_id)
        return {
            "mood": state.mood_label,
            "intensity": state.intensity,
            "cycle_phase": state.cycle_phase,
            "cycle_day": 1,
            "abandonment_stage": state.abandonment_stage,
            "hours_since_contact": state.hours_since_contact,
            "sexual_tension": state.sexual_tension,
            "life_texture_summary": "",
            "bleed_active": state.bleed_active,
            "bleed_intensity": state.bleed_intensity,
        }

    def has_state(self, user_id: str) -> bool:
        """Check if a user has an existing emotional state."""
        return user_id in self._states

    def remove_state(self, user_id: str) -> bool:
        """Remove a user's emotional state."""
        if user_id in self._states:
            del self._states[user_id]
            return True
        return False

    def get_all_user_ids(self) -> list:
        """Get all user IDs with emotional states."""
        return list(self._states.keys())
