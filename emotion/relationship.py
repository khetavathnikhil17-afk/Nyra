"""
Affective Intelligence Engine — Relationship Influence.

Tracks how relationship history influences emotional responses.
Manages trust, comfort, familiarity, and their effects on
emotional state evolution.

Enhanced with:
  - Time-based regression (trust/comfort decay without interaction)
  - Attachment repair (recovery from trust damage)
  - Trust decay mechanics
  - Relationship resilience tracking
"""

from __future__ import annotations

import logging
import time
from typing import Dict, Optional, Tuple

from emotion.interfaces import (
    AffectiveConfig,
    EmotionCategory,
    EmotionSnapshot,
    EmotionVector,
    RelationshipEmotionState,
    RelationshipPhase,
)

logger = logging.getLogger("nyra.emotion.relationship")


# Phase thresholds
_PHASE_THRESHOLDS = {
    RelationshipPhase.STRANGER: 0.0,
    RelationshipPhase.ACQUAINTANCE: 0.15,
    RelationshipPhase.FAMILIAR: 0.35,
    RelationshipPhase.CLOSE: 0.55,
    RelationshipPhase.INTIMATE: 0.75,
    RelationshipPhase.DEEP_BOND: 0.9,
}


class RelationshipEmotionEngine:
    """
    Manages how relationship history influences emotional responses.

    Tracks trust, comfort, familiarity and maps them to emotional
    biases that influence the emotion engine's outputs.

    Enhanced with:
    - Time-based regression when interaction is absent
    - Attachment repair after trust damage
    - Trust decay mechanics
    - Resilience tracking
    """

    def __init__(self, config: Optional[AffectiveConfig] = None) -> None:
        self._config = config or AffectiveConfig()
        self._states: Dict[str, RelationshipEmotionState] = {}

    def get_state(self, user_id: str) -> RelationshipEmotionState:
        """Get or create relationship state for a user."""
        if user_id not in self._states:
            self._states[user_id] = RelationshipEmotionState()
        return self._states[user_id]

    def record_interaction(
        self,
        user_id: str,
        *,
        is_positive: bool = True,
        sentiment: str = "neutral",
        shared_experience: bool = False,
        inside_joke: bool = False,
        important_date: bool = False,
        vulnerability: bool = False,
    ) -> RelationshipEmotionState:
        """
        Record an interaction and update relationship metrics.

        Args:
            user_id: The user.
            is_positive: Whether the interaction was positive.
            sentiment: Sentiment string from input analysis.
            shared_experience: Whether a shared experience was detected.
            inside_joke: Whether an inside joke was detected.
            important_date: Whether an important date was detected.
            vulnerability: Whether vulnerability was expressed.

        Returns:
            Updated relationship state.
        """
        state = self.get_state(user_id)
        now = time.time()

        # Apply time-based regression first
        self._apply_time_regression(state, now)

        state.conversation_count += 1
        state.last_interaction_timestamp = now

        if is_positive:
            state.positive_interactions += 1
            state.consecutive_positive_streak += 1

            # Trust build with repair bonus
            trust_gain = self._config.trust_build_rate
            if state.needs_repair:
                trust_gain = self._compute_repair_gain(state, trust_gain)

            state.trust_level = min(1.0, state.trust_level + trust_gain)

            # Update repair progress
            if state.needs_repair:
                state.repair_progress = min(
                    1.0,
                    state.repair_progress + trust_gain * 2,
                )
                if state.repair_progress >= 1.0:
                    state.needs_repair = False
                    state.repair_progress = 0.0
                    logger.info(
                        "Attachment repair completed for user %s",
                        user_id,
                    )
        else:
            state.negative_interactions += 1
            state.consecutive_positive_streak = 0

            # Trust damage
            trust_loss = self._config.trust_decay_rate
            state.trust_level = max(0.0, state.trust_level - trust_loss)

            # Mark for repair if trust drops below threshold
            if state.trust_level < self._config.repair_threshold:
                state.needs_repair = True
                state.repair_progress = 0.0
                logger.info(
                    "Trust repair needed for user %s (trust=%.2f)",
                    user_id, state.trust_level,
                )

        # Comfort builds from positive, stable interactions
        if is_positive and sentiment in ("positive", "very_positive"):
            state.comfort_level = min(
                1.0,
                state.comfort_level + self._config.comfort_build_rate,
            )

        # Familiarity builds with every conversation
        state.familiarity_level = min(
            1.0,
            state.familiarity_level + self._config.familiarity_build_rate,
        )

        # Shared experiences boost multiple dimensions
        if shared_experience:
            state.shared_experiences += 1
            state.trust_level = min(1.0, state.trust_level + 0.03)
            state.comfort_level = min(1.0, state.comfort_level + 0.02)

        # Inside jokes build intimacy
        if inside_joke:
            state.comfort_level = min(1.0, state.comfort_level + 0.04)
            state.familiarity_level = min(1.0, state.familiarity_level + 0.03)

        # Important dates build emotional significance
        if important_date:
            state.trust_level = min(1.0, state.trust_level + 0.02)

        # Vulnerability builds deep trust
        if vulnerability:
            state.trust_level = min(1.0, state.trust_level + 0.03)
            state.comfort_level = min(1.0, state.comfort_level + 0.02)

        # Update phase
        state.phase = self._compute_phase(state)

        return state

    def _apply_time_regression(
        self,
        state: RelationshipEmotionState,
        now: float,
    ) -> None:
        """
        Apply time-based regression to relationship metrics.

        Trust, comfort, and familiarity decay when there is no interaction.
        Higher-phase relationships decay more slowly (they're more resilient).
        """
        if state.last_interaction_timestamp == 0:
            return

        hours_elapsed = (now - state.last_interaction_timestamp) / 3600.0
        if hours_elapsed <= 0:
            return

        # Phase-based resilience multiplier
        # Higher phases decay more slowly
        resilience = {
            RelationshipPhase.STRANGER: 0.3,
            RelationshipPhase.ACQUAINTANCE: 0.5,
            RelationshipPhase.FAMILIAR: 0.7,
            RelationshipPhase.CLOSE: 0.85,
            RelationshipPhase.INTIMATE: 0.95,
            RelationshipPhase.DEEP_BOND: 1.0,
        }
        res_factor = resilience.get(state.phase, 0.5)

        # Apply decay with resilience
        trust_decay = self._config.trust_time_decay_rate * hours_elapsed * (1.0 - res_factor * 0.7)
        comfort_decay = self._config.comfort_time_decay_rate * hours_elapsed * (1.0 - res_factor * 0.6)
        familiarity_decay = self._config.familiarity_time_decay_rate * hours_elapsed * (1.0 - res_factor * 0.5)

        state.trust_level = max(
            self._config.regression_floor,
            state.trust_level - trust_decay,
        )
        state.comfort_level = max(
            self._config.regression_floor,
            state.comfort_level - comfort_decay,
        )
        state.familiarity_level = max(
            self._config.regression_floor,
            state.familiarity_level - familiarity_decay,
        )

        # Recompute phase after regression
        state.phase = self._compute_phase(state)

    def _compute_repair_gain(
        self,
        state: RelationshipEmotionState,
        base_gain: float,
    ) -> float:
        """
        Compute trust gain with attachment repair momentum.

        Consecutive positive interactions build momentum,
        making repair faster up to a limit.
        """
        streak = min(state.consecutive_positive_streak, self._config.repair_max_streak)
        momentum = 1.0 + (streak * self._config.repair_momentum_bonus)
        return base_gain * momentum

    def _compute_phase(
        self,
        state: RelationshipEmotionState,
    ) -> RelationshipPhase:
        """Compute the relationship phase from current metrics."""
        # Composite score from multiple dimensions
        composite = (
            state.trust_level * 0.35
            + state.comfort_level * 0.25
            + state.familiarity_level * 0.2
            + min(1.0, state.shared_experiences / 20) * 0.1
            + min(1.0, state.conversation_count / 50) * 0.1
        )

        # Find the highest phase that the composite score exceeds
        current_phase = RelationshipPhase.STRANGER
        for phase, threshold in _PHASE_THRESHOLDS.items():
            if composite >= threshold:
                current_phase = phase

        return current_phase

    # ----------------------------------------------------------
    # Trust decay (external API for engine)
    # ----------------------------------------------------------

    def apply_trust_decay(
        self,
        user_id: str,
        hours_elapsed: float,
        reason: str = "time",
    ) -> float:
        """
        Apply explicit trust decay.

        Args:
            user_id: The user.
            hours_elapsed: Hours since last interaction.
            reason: Why trust is decaying.

        Returns:
            The amount of trust lost.
        """
        state = self.get_state(user_id)
        old_trust = state.trust_level

        decay = self._config.trust_time_decay_rate * hours_elapsed
        state.trust_level = max(self._config.regression_floor, state.trust_level - decay)
        state.phase = self._compute_phase(state)

        trust_lost = old_trust - state.trust_level
        if trust_lost > 0.001:
            logger.debug(
                "Trust decay: user=%s lost=%.4f reason=%s",
                user_id, trust_lost, reason,
            )

        return trust_lost

    # ----------------------------------------------------------
    # Attachment repair
    # ----------------------------------------------------------

    def get_repair_status(self, user_id: str) -> Dict[str, float]:
        """
        Get the current attachment repair status.

        Returns:
            Dict with needs_repair, repair_progress, trust_level,
            consecutive_positive_streak.
        """
        state = self.get_state(user_id)
        return {
            "needs_repair": float(state.needs_repair),
            "repair_progress": state.repair_progress,
            "trust_level": state.trust_level,
            "consecutive_positive_streak": state.consecutive_positive_streak,
            "repair_threshold": self._config.repair_threshold,
        }

    def force_repair_start(self, user_id: str) -> None:
        """Force start of attachment repair (for testing/override)."""
        state = self.get_state(user_id)
        state.needs_repair = True
        state.repair_progress = 0.0

    def force_repair_complete(self, user_id: str) -> None:
        """Force complete attachment repair (for testing/override)."""
        state = self.get_state(user_id)
        state.needs_repair = False
        state.repair_progress = 0.0

    # ----------------------------------------------------------
    # Emotional bias
    # ----------------------------------------------------------

    def get_emotion_bias(
        self,
        user_id: str,
    ) -> EmotionVector:
        """
        Get the emotional bias from relationship state.

        Returns an offset to add to the base emotion vector.
        Higher trust/comfort → more positive valence.
        Higher familiarity → more stable arousal.
        """
        state = self.get_state(user_id)

        # Trust → positive valence bias
        valence_bias = (state.trust_level - 0.3) * 0.3

        # Comfort → lower arousal (calming effect)
        arousal_bias = -(state.comfort_level * 0.2)

        # Familiarity → moderate dominance (confidence in interaction)
        dominance_bias = (state.familiarity_level - 0.3) * 0.2

        # Repair penalty: if needs repair, reduce positive bias
        if state.needs_repair:
            repair_penalty = 1.0 - state.repair_progress
            valence_bias *= (1.0 - repair_penalty * 0.5)

        return EmotionVector(
            valence=valence_bias,
            arousal=arousal_bias,
            dominance=dominance_bias,
        )

    def get_intimacy_modifiers(
        self,
        user_id: str,
    ) -> Dict[str, float]:
        """
        Get intimacy-related modifiers for other systems.

        Returns a dict of modifier names to values.
        """
        state = self.get_state(user_id)
        return {
            "trust": state.trust_level,
            "comfort": state.comfort_level,
            "familiarity": state.familiarity_level,
            "phase": state.phase.value,
            "positive_ratio": (
                state.positive_interactions
                / max(1, state.positive_interactions + state.negative_interactions)
            ),
            "needs_repair": float(state.needs_repair),
            "repair_progress": state.repair_progress,
        }

    def get_intimacy_level(self, user_id: str) -> int:
        """
        Get a numeric intimacy level (0-10) for brain pipeline compatibility.

        Maps relationship phases to the intimacy_level field.
        """
        state = self.get_state(user_id)
        phase_map = {
            RelationshipPhase.STRANGER: 1,
            RelationshipPhase.ACQUAINTANCE: 3,
            RelationshipPhase.FAMILIAR: 5,
            RelationshipPhase.CLOSE: 7,
            RelationshipPhase.INTIMATE: 9,
            RelationshipPhase.DEEP_BOND: 10,
        }
        return phase_map.get(state.phase, 1)

    def get_relationship_days(
        self,
        user_id: str,
    ) -> int:
        """Estimate relationship duration in days from first interaction."""
        state = self.get_state(user_id)
        if state.last_interaction_timestamp == 0:
            return 0
        # Use conversation count as a rough proxy
        return max(1, state.conversation_count // 3)

    def to_dict(self, user_id: str) -> Dict:
        """Serialize relationship state."""
        return self.get_state(user_id).to_dict()

    def from_dict(self, user_id: str, data: Dict) -> RelationshipEmotionState:
        """Deserialize relationship state."""
        state = RelationshipEmotionState.from_dict(data)
        self._states[user_id] = state
        return state

    def has_state(self, user_id: str) -> bool:
        """Check if a user has an existing relationship state."""
        return user_id in self._states
