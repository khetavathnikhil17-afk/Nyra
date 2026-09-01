"""
Affective Intelligence Engine — Emotional Realism Evaluation.

Provides metrics for evaluating emotional realism:
  - Consistency: emotions don't contradict each other
  - Transition smoothness: no abrupt jarring changes
  - Recovery rate: ability to return from extremes
  - Relationship coherence: trust/comfort track interactions
  - Mood stability: mood doesn't oscillate wildly
  - Emotional range: system expresses diverse emotions
  - Response appropriateness: emotions match context
  - Memory integration: memories influence emotions appropriately
"""

from __future__ import annotations

import logging
import statistics
from collections import deque
from typing import Any, Dict, List, Optional

from emotion.interfaces import (
    EmotionCategory,
    EmotionalRealismMetrics,
    EmotionSnapshot,
    EmotionVector,
    RelationshipEmotionState,
)

logger = logging.getLogger("nyra.emotion.evaluation")


class EmotionalRealismEvaluator:
    """
    Evaluates emotional realism across multiple dimensions.

    Tracks emotional history and computes metrics for:
    - Consistency
    - Transition smoothness
    - Recovery rate
    - Relationship coherence
    - Mood stability
    - Emotional range
    - Response appropriateness
    - Memory integration
    """

    def __init__(self) -> None:
        self._snapshots: Dict[str, deque] = {}
        self._mood_history: Dict[str, deque] = {}
        self._category_history: Dict[str, deque] = {}
        self._valence_history: Dict[str, deque] = {}
        self._arousal_history: Dict[str, deque] = {}

    def _ensure_history(self, user_id: str) -> None:
        """Ensure history deques exist for a user."""
        max_len = 50
        if user_id not in self._snapshots:
            self._snapshots[user_id] = deque(maxlen=max_len)
        if user_id not in self._mood_history:
            self._mood_history[user_id] = deque(maxlen=max_len)
        if user_id not in self._category_history:
            self._category_history[user_id] = deque(maxlen=max_len)
        if user_id not in self._valence_history:
            self._valence_history[user_id] = deque(maxlen=max_len)
        if user_id not in self._arousal_history:
            self._arousal_history[user_id] = deque(maxlen=max_len)

    def record_snapshot(self, user_id: str, snapshot: EmotionSnapshot) -> None:
        """Record an emotional snapshot for evaluation."""
        self._ensure_history(user_id)
        self._snapshots[user_id].append(snapshot)
        self._mood_history[user_id].append(snapshot.mood.mood_type.value)
        self._category_history[user_id].append(snapshot.current_emotion.value)
        self._valence_history[user_id].append(snapshot.emotion_vector.valence)
        self._arousal_history[user_id].append(snapshot.emotion_vector.arousal)

    # ----------------------------------------------------------
    # Metric computation
    # ----------------------------------------------------------

    def compute_metrics(
        self,
        user_id: str,
        relationship_state: Optional[RelationshipEmotionState] = None,
    ) -> EmotionalRealismMetrics:
        """
        Compute all emotional realism metrics for a user.

        Args:
            user_id: The user to evaluate.
            relationship_state: Optional relationship state for coherence check.

        Returns:
            EmotionalRealismMetrics with all scores.
        """
        consistency = self._compute_consistency(user_id)
        smoothness = self._compute_transition_smoothness(user_id)
        recovery = self._compute_recovery_rate(user_id)
        coherence = self._compute_relationship_coherence(
            user_id, relationship_state,
        )
        mood_stab = self._compute_mood_stability(user_id)
        emot_range = self._compute_emotional_range(user_id)
        appropriateness = self._compute_response_appropriateness(user_id)
        memory_int = self._compute_memory_integration(user_id)

        # Weighted average
        weights = {
            "consistency": 0.2,
            "smoothness": 0.15,
            "recovery": 0.15,
            "coherence": 0.15,
            "mood_stability": 0.1,
            "emotional_range": 0.1,
            "appropriateness": 0.1,
            "memory_integration": 0.05,
        }

        overall = (
            consistency * weights["consistency"]
            + smoothness * weights["smoothness"]
            + recovery * weights["recovery"]
            + coherence * weights["coherence"]
            + mood_stab * weights["mood_stability"]
            + emot_range * weights["emotional_range"]
            + appropriateness * weights["appropriateness"]
            + memory_int * weights["memory_integration"]
        )

        return EmotionalRealismMetrics(
            consistency_score=consistency,
            transition_smoothness=smoothness,
            recovery_rate=recovery,
            relationship_coherence=coherence,
            mood_stability=mood_stab,
            emotional_range=emot_range,
            response_appropriateness=appropriateness,
            memory_integration=memory_int,
            overall_score=overall,
            details={
                "snapshots_recorded": len(self._snapshots.get(user_id, [])),
                "unique_emotions": len(set(self._category_history.get(user_id, []))),
                "valence_range": self._compute_valence_range(user_id),
                "arousal_range": self._compute_arousal_range(user_id),
            },
        )

    # ----------------------------------------------------------
    # Individual metrics
    # ----------------------------------------------------------

    def _compute_consistency(self, user_id: str) -> float:
        """
        Compute emotional consistency.

        High consistency = emotions don't contradict each other.
        Measured by checking if consecutive emotions are compatible.
        """
        history = list(self._category_history.get(user_id, []))
        if len(history) < 2:
            return 0.5  # Neutral default

        compatible_pairs = {
            (EmotionCategory.JOY.value, EmotionCategory.TRUST.value),
            (EmotionCategory.TRUST.value, EmotionCategory.JOY.value),
            (EmotionCategory.JOY.value, EmotionCategory.ANTICIPATION.value),
            (EmotionCategory.ANTICIPATION.value, EmotionCategory.JOY.value),
            (EmotionCategory.SADNESS.value, EmotionCategory.FEAR.value),
            (EmotionCategory.FEAR.value, EmotionCategory.SADNESS.value),
            (EmotionCategory.ANGER.value, EmotionCategory.DISGUST.value),
            (EmotionCategory.DISGUST.value, EmotionCategory.ANGER.value),
            (EmotionCategory.NEUTRAL.value, EmotionCategory.NEUTRAL.value),
        }

        compatible_count = 0
        total_transitions = 0

        for i in range(1, len(history)):
            prev, curr = history[i - 1], history[i]
            total_transitions += 1
            if prev == curr or (prev, curr) in compatible_pairs:
                compatible_count += 1

        return compatible_count / total_transitions if total_transitions > 0 else 0.5

    def _compute_transition_smoothness(self, user_id: str) -> float:
        """
        Compute how smooth emotional transitions are.

        Smooth = small valence changes between consecutive states.
        """
        valences = list(self._valence_history.get(user_id, []))
        if len(valences) < 2:
            return 0.5

        deltas = [abs(valences[i] - valences[i - 1]) for i in range(1, len(valences))]
        avg_delta = sum(deltas) / len(deltas)

        # Smoothness = 1.0 - normalized average delta
        # deltas > 0.5 are very jarring
        smoothness = max(0.0, 1.0 - avg_delta * 2.0)
        return smoothness

    def _compute_recovery_rate(self, user_id: str) -> float:
        """
        Compute how fast the system recovers from extreme states.

        Recovery = returning toward baseline after an extreme.
        """
        valences = list(self._valence_history.get(user_id, []))
        if len(valences) < 5:
            return 0.5

        # Find extreme peaks and measure recovery
        recovery_events = 0
        recovery_possible = 0

        for i in range(2, len(valences)):
            if abs(valences[i - 2]) > 0.5:  # Extreme state
                recovery_possible += 1
                # Check if recovering (moving toward 0)
                if abs(valences[i]) < abs(valences[i - 2]):
                    recovery_events += 1

        if recovery_possible == 0:
            return 0.5

        return recovery_events / recovery_possible

    def _compute_relationship_coherence(
        self,
        user_id: str,
        rel_state: Optional[RelationshipEmotionState],
    ) -> float:
        """
        Compute how well relationship metrics track interactions.

        Coherence = relationship metrics are consistent with
        the emotional trajectory.
        """
        if rel_state is None:
            return 0.5

        valences = list(self._valence_history.get(user_id, []))
        if not valences:
            return 0.5

        # Positive valence history should correlate with higher trust
        avg_valence = sum(valences) / len(valences)

        # Trust should roughly track average valence
        trust_normalized = rel_state.trust_level
        valence_normalized = (avg_valence + 1.0) / 2.0  # Map -1..1 to 0..1

        # Coherence = 1.0 - |trust - valence_normalized|
        coherence = 1.0 - abs(trust_normalized - valence_normalized)

        # Comfort should track stability
        if len(valences) > 1:
            v_variance = statistics.variance(valences) if len(valences) > 1 else 0.0
            comfort_expected = max(0.0, 1.0 - v_variance * 5)
            comfort_coherence = 1.0 - abs(rel_state.comfort_level - comfort_expected)
            coherence = (coherence + comfort_coherence) / 2.0

        return max(0.0, min(1.0, coherence))

    def _compute_mood_stability(self, user_id: str) -> float:
        """
        Compute how stable the mood is.

        Stable = mood doesn't change rapidly.
        """
        moods = list(self._mood_history.get(user_id, []))
        if len(moods) < 2:
            return 0.5

        # Count mood changes
        changes = sum(1 for i in range(1, len(moods)) if moods[i] != moods[i - 1])
        change_rate = changes / (len(moods) - 1)

        # Stability = 1.0 - change_rate
        return max(0.0, 1.0 - change_rate)

    def _compute_emotional_range(self, user_id: str) -> float:
        """
        Compute the range of emotions expressed.

        High range = system expresses diverse emotions.
        """
        categories = set(self._category_history.get(user_id, []))
        # Remove NEUTRAL from range calculation
        categories.discard(EmotionCategory.NEUTRAL.value)

        # Range = unique emotions / total possible emotions
        total_possible = len(EmotionCategory) - 1  # Excluding NEUTRAL
        return len(categories) / total_possible if total_possible > 0 else 0.0

    def _compute_response_appropriateness(self, user_id: str) -> float:
        """
        Compute how appropriate emotional responses are.

        Appropriate = valence matches the trajectory.
        """
        valences = list(self._valence_history.get(user_id, []))
        if len(valences) < 3:
            return 0.5

        # Check if the system generally moves in the right direction
        appropriate = 0
        total = 0

        for i in range(2, len(valences)):
            # If previous was negative, should be recovering (moving toward 0)
            if valences[i - 2] < -0.3:
                total += 1
                if valences[i] > valences[i - 2]:
                    appropriate += 1
            # If previous was positive, should be maintaining or recovering
            elif valences[i - 2] > 0.3:
                total += 1
                if valences[i] < valences[i - 2] * 1.5:  # Not overshooting
                    appropriate += 1

        return appropriate / total if total > 0 else 0.5

    def _compute_memory_integration(self, user_id: str) -> float:
        """
        Compute how well memories influence emotions.

        Integration = emotional memory tags influence state appropriately.
        """
        # This is a placeholder - in production, it would check
        # if retrieved memories actually influenced the emotional state
        # For now, return a default based on consistency
        return self._compute_consistency(user_id)

    def _compute_valence_range(self, user_id: str) -> float:
        """Compute the range of valence values observed."""
        valences = list(self._valence_history.get(user_id, []))
        if not valences:
            return 0.0
        return max(valences) - min(valences)

    def _compute_arousal_range(self, user_id: str) -> float:
        """Compute the range of arousal values observed."""
        arousals = list(self._arousal_history.get(user_id, []))
        if not arousals:
            return 0.0
        return max(arousals) - min(arousals)

    # ----------------------------------------------------------
    # Utility
    # ----------------------------------------------------------

    def get_snapshot_count(self, user_id: str) -> int:
        """Get the number of snapshots recorded for a user."""
        return len(self._snapshots.get(user_id, []))

    def clear_history(self, user_id: str) -> None:
        """Clear all history for a user."""
        for d in [self._snapshots, self._mood_history, self._category_history,
                  self._valence_history, self._arousal_history]:
            d.pop(user_id, None)

    def to_dict(self, user_id: str) -> Dict[str, Any]:
        """Serialize evaluation data for a user."""
        return {
            "snapshot_count": self.get_snapshot_count(user_id),
            "valence_history": list(self._valence_history.get(user_id, [])),
            "arousal_history": list(self._arousal_history.get(user_id, [])),
            "category_history": list(self._category_history.get(user_id, [])),
            "mood_history": list(self._mood_history.get(user_id, [])),
        }
