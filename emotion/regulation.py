"""
Affective Intelligence Engine — Emotional Regulation.

Prevents emotional oscillation, implements recovery mechanisms,
and avoids contradictory emotional responses.

Enhanced with:
  - Adaptive regulation (learns optimal intervention levels)
  - Conversation influence (context-aware regulation)
  - Emotion recovery (proactive recovery from extremes)
"""

from __future__ import annotations

import logging
from collections import deque
from typing import Deque, Dict, List, Optional

from emotion.interfaces import (
    AffectiveConfig,
    AdaptationMode,
    ConversationContext,
    EmotionCategory,
    EmotionSnapshot,
    EmotionVector,
    RegulationAction,
    RegulationStrategy,
)

logger = logging.getLogger("nyra.emotion.regulation")


class EmotionRegulator:
    """
    Regulates emotional responses to prevent instability.

    Monitors emotional history for oscillation patterns and
    applies corrective actions to maintain coherent emotional states.

    Enhanced with adaptive regulation that learns optimal intervention
    levels based on conversation context and emotional history.
    """

    def __init__(self, config: Optional[AffectiveConfig] = None) -> None:
        self._config = config or AffectiveConfig()
        self._history: Dict[str, Deque[EmotionVector]] = {}
        self._action_log: Dict[str, Deque[RegulationAction]] = {}
        self._adaptation_scores: Dict[str, Deque[float]] = {}
        self._adaptation_mode: Dict[str, AdaptationMode] = {}
        self._conversation_context: Dict[str, ConversationContext] = {}

    def _get_history(self, user_id: str) -> Deque[EmotionVector]:
        """Get or create the emotion history for a user."""
        if user_id not in self._history:
            self._history[user_id] = deque(
                maxlen=self._config.oscillation_window,
            )
        return self._history[user_id]

    def _get_action_log(self, user_id: str) -> Deque[RegulationAction]:
        """Get or create the action log for a user."""
        if user_id not in self._action_log:
            self._action_log[user_id] = deque(maxlen=20)
        return self._action_log[user_id]

    def _get_adaptation_scores(self, user_id: str) -> Deque[float]:
        """Get or create adaptation scores for a user."""
        if user_id not in self._adaptation_scores:
            self._adaptation_scores[user_id] = deque(
                maxlen=self._config.adaptation_window,
            )
        return self._adaptation_scores[user_id]

    # ----------------------------------------------------------
    # Conversation context
    # ----------------------------------------------------------

    def update_conversation_context(
        self,
        user_id: str,
        context: ConversationContext,
    ) -> None:
        """Update the conversation context for adaptive regulation."""
        self._conversation_context[user_id] = context

    def get_conversation_context(
        self,
        user_id: str,
    ) -> Optional[ConversationContext]:
        """Get the current conversation context."""
        return self._conversation_context.get(user_id)

    # ----------------------------------------------------------
    # Core evaluation
    # ----------------------------------------------------------

    def evaluate(
        self,
        user_id: str,
        proposed_state: EmotionSnapshot,
        conversation_context: Optional[ConversationContext] = None,
    ) -> List[RegulationAction]:
        """
        Evaluate a proposed emotional state and return any
        regulation actions that should be applied.

        Args:
            user_id: The user.
            proposed_state: The proposed new emotional state.
            conversation_context: Optional conversation context.

        Returns:
            List of regulation actions to apply.
        """
        actions: List[RegulationAction] = []

        # Update conversation context if provided
        if conversation_context is not None:
            self.update_conversation_context(user_id, conversation_context)

        # Get adaptation mode
        mode = self._get_adaptation_mode(user_id)

        # Check for oscillation
        osc_action = self._check_oscillation(user_id, proposed_state.emotion_vector)
        if osc_action is not None:
            osc_action = self._adapt_action(osc_action, mode)
            actions.append(osc_action)

        # Check for extreme intensity
        intensity_action = self._check_intensity(proposed_state)
        if intensity_action is not None:
            intensity_action = self._adapt_action(intensity_action, mode)
            actions.append(intensity_action)

        # Check for contradictory states
        contradiction_action = self._check_contradictions(proposed_state)
        if contradiction_action is not None:
            contradiction_action = self._adapt_action(contradiction_action, mode)
            actions.append(contradiction_action)

        # Check for recovery needs
        recovery_action = self._check_recovery(user_id, proposed_state)
        if recovery_action is not None:
            recovery_action = self._adapt_action(recovery_action, mode)
            actions.append(recovery_action)

        # Check conversation-specific regulation needs
        conv_action = self._check_conversation_regulation(
            user_id, proposed_state,
        )
        if conv_action is not None:
            conv_action = self._adapt_action(conv_action, mode)
            actions.append(conv_action)

        # Log actions
        log = self._get_action_log(user_id)
        for action in actions:
            log.append(action)
            logger.debug(
                "Regulation: user=%s strategy=%s reason=%s magnitude=%.3f",
                user_id, action.strategy.value, action.reason, action.magnitude,
            )

        return actions

    def apply_actions(
        self,
        state: EmotionSnapshot,
        actions: List[RegulationAction],
    ) -> EmotionSnapshot:
        """
        Apply regulation actions to an emotional state.

        Args:
            state: The current emotional state.
            actions: Actions to apply.

        Returns:
            Modified emotional state.
        """
        for action in actions:
            if action.strategy == RegulationStrategy.DAMPEN:
                state = self._apply_dampen(state, action)
            elif action.strategy == RegulationStrategy.AMPLIFY:
                state = self._apply_amplify(state, action)
            elif action.strategy == RegulationStrategy.STABILIZE:
                state = self._apply_stabilize(state, action)
            elif action.strategy == RegulationStrategy.REDIRECT:
                state = self._apply_redirect(state, action)
            elif action.strategy == RegulationStrategy.RECOVER:
                state = self._apply_recover(state, action)
            elif action.strategy == RegulationStrategy.ADAPTIVE:
                state = self._apply_adaptive(state, action)

        return state

    def record_state(self, user_id: str, state: EmotionSnapshot) -> None:
        """Record a state in the history for oscillation detection."""
        history = self._get_history(user_id)
        history.append(EmotionVector(
            valence=state.emotion_vector.valence,
            arousal=state.emotion_vector.arousal,
            dominance=state.emotion_vector.dominance,
        ))

        # Record adaptation score (how "normal" the state is)
        score = self._compute_normalcy_score(state)
        scores = self._get_adaptation_scores(user_id)
        scores.append(score)

    # ----------------------------------------------------------
    # Adaptation
    # ----------------------------------------------------------

    def _get_adaptation_mode(self, user_id: str) -> AdaptationMode:
        """Determine the current adaptation mode for a user."""
        if user_id in self._adaptation_mode:
            return self._adaptation_mode[user_id]

        # Compute from recent scores
        scores = self._get_adaptation_scores(user_id)
        if len(scores) < self._config.adaptation_window:
            return AdaptationMode.BALANCED

        avg_score = sum(scores) / len(scores)

        if avg_score > 0.8:
            mode = AdaptationMode.CONSERVATIVE
        elif avg_score > 0.5:
            mode = AdaptationMode.BALANCED
        elif avg_score > 0.3:
            mode = AdaptationMode.RECOVERY_FOCUSED
        else:
            mode = AdaptationMode.AGGRESSIVE

        self._adaptation_mode[user_id] = mode
        return mode

    def _adapt_action(
        self,
        action: RegulationAction,
        mode: AdaptationMode,
    ) -> RegulationAction:
        """Adapt a regulation action based on the current mode."""
        multiplier_map = {
            AdaptationMode.CONSERVATIVE: 0.5,
            AdaptationMode.BALANCED: 1.0,
            AdaptationMode.AGGRESSIVE: 1.5,
            AdaptationMode.RECOVERY_FOCUSED: 1.2,
        }
        multiplier = multiplier_map.get(mode, 1.0)
        action.magnitude *= multiplier
        return action

    def _compute_normalcy_score(self, state: EmotionSnapshot) -> float:
        """Compute how "normal" an emotional state is (0.0-1.0)."""
        # Distance from baseline
        v_dist = abs(state.emotion_vector.valence - self._config.baseline_valence)
        a_dist = abs(state.emotion_vector.arousal - self._config.baseline_arousal)

        # Normalcy = 1.0 - normalized distance
        v_normalcy = max(0.0, 1.0 - v_dist)
        a_normalcy = max(0.0, 1.0 - a_dist)

        return (v_normalcy + a_normalcy) / 2.0

    # ----------------------------------------------------------
    # Conversation-specific regulation
    # ----------------------------------------------------------

    def _check_conversation_regulation(
        self,
        user_id: str,
        state: EmotionSnapshot,
    ) -> Optional[RegulationAction]:
        """Check if conversation context requires regulation."""
        ctx = self._conversation_context.get(user_id)
        if ctx is None:
            return None

        # High turn count with negative trajectory → recovery
        if ctx.turn_count > 20 and len(ctx.topic_sentiment_trajectory) >= 5:
            recent = ctx.topic_sentiment_trajectory[-5:]
            if all(s < -0.3 for s in recent):
                return RegulationAction(
                    strategy=RegulationStrategy.RECOVER,
                    reason=f"Prolonged negative conversation: {ctx.turn_count} turns",
                    magnitude=self._config.recovery_rate * 1.5,
                )

        # High vulnerability → stabilize
        if ctx.vulnerability_expressed and state.emotion_vector.arousal > 0.7:
            return RegulationAction(
                strategy=RegulationStrategy.STABILIZE,
                reason="Vulnerability expressed with high arousal",
                magnitude=0.3,
            )

        # Repair opportunities → amplify positive
        if ctx.repair_opportunities > 0 and state.emotion_vector.valence > 0:
            return RegulationAction(
                strategy=RegulationStrategy.AMPLIFY,
                reason=f"Repair opportunity: {ctx.repair_opportunities}",
                magnitude=0.2,
            )

        return None

    # ----------------------------------------------------------
    # Checks
    # ----------------------------------------------------------

    def _check_oscillation(
        self,
        user_id: str,
        proposed: EmotionVector,
    ) -> Optional[RegulationAction]:
        """Check if the proposed state would cause oscillation."""
        history = self._get_history(user_id)
        if len(history) < 3:
            return None

        # Count direction changes in recent history
        direction_changes = 0
        recent = list(history)

        for i in range(1, len(recent)):
            prev_delta = recent[i].valence - recent[i - 1].valence
            curr_delta = proposed.valence - recent[i].valence
            if prev_delta * curr_delta < 0 and abs(prev_delta) > 0.1:
                direction_changes += 1

        if direction_changes >= max(2, self._config.oscillation_window // 2):
            return RegulationAction(
                strategy=RegulationStrategy.STABILIZE,
                reason=f"Oscillation detected: {direction_changes} direction changes",
                magnitude=float(direction_changes) / self._config.oscillation_window,
            )

        return None

    def _check_intensity(
        self,
        state: EmotionSnapshot,
    ) -> Optional[RegulationAction]:
        """Check if intensity is too extreme."""
        if state.intensity > 0.9:
            return RegulationAction(
                strategy=RegulationStrategy.DAMPEN,
                reason=f"Intensity too high: {state.intensity:.2f}",
                magnitude=state.intensity - 0.7,
            )
        if state.intensity < 0.05 and state.mood.mood_type.value != "neutral":
            return RegulationAction(
                strategy=RegulationStrategy.AMPLIFY,
                reason=f"Intensity too low for active mood: {state.intensity:.2f}",
                magnitude=0.2,
            )
        return None

    def _check_contradictions(
        self,
        state: EmotionSnapshot,
    ) -> Optional[RegulationAction]:
        """Check for contradictory emotional indicators."""
        ev = state.emotion_vector

        # High arousal + low energy = contradiction
        if ev.arousal > 0.7 and state.energy_level < 0.2:
            return RegulationAction(
                strategy=RegulationStrategy.STABILIZE,
                reason="High arousal contradicts low energy",
                magnitude=0.3,
            )

        # High valence + low confidence = possible contradiction
        if ev.valence > 0.5 and state.confidence < 0.2:
            return RegulationAction(
                strategy=RegulationStrategy.DAMPEN,
                reason="High positivity contradicts low confidence",
                magnitude=0.2,
            )

        return None

    def _check_recovery(
        self,
        user_id: str,
        state: EmotionSnapshot,
    ) -> Optional[RegulationAction]:
        """Check if the system needs to recover toward baseline."""
        history = self._get_history(user_id)
        if len(history) < 2:
            return None

        # Check if we've been in extreme state for too long
        extreme_count = 0
        for vec in history:
            if abs(vec.valence) > 0.6 or vec.arousal > 0.8:
                extreme_count += 1

        if extreme_count >= len(history) * 0.8:
            return RegulationAction(
                strategy=RegulationStrategy.RECOVER,
                reason=f"Prolonged extreme state: {extreme_count}/{len(history)}",
                magnitude=self._config.recovery_rate,
            )

        return None

    # ----------------------------------------------------------
    # Strategy implementations
    # ----------------------------------------------------------

    def _apply_dampen(
        self,
        state: EmotionSnapshot,
        action: RegulationAction,
    ) -> EmotionSnapshot:
        """Dampen emotional extremes."""
        factor = 1.0 - action.magnitude
        state.emotion_vector.valence *= factor
        state.emotion_vector.arousal *= factor
        state.intensity *= factor
        state.stability = min(1.0, state.stability + action.magnitude * 0.3)
        return state

    def _apply_amplify(
        self,
        state: EmotionSnapshot,
        action: RegulationAction,
    ) -> EmotionSnapshot:
        """Amplify suppressed emotions."""
        factor = 1.0 + action.magnitude
        state.emotion_vector.valence *= factor
        state.emotion_vector.arousal *= factor
        state.intensity = min(1.0, state.intensity + action.magnitude)
        return state

    def _apply_stabilize(
        self,
        state: EmotionSnapshot,
        action: RegulationAction,
    ) -> EmotionSnapshot:
        """Stabilize oscillating emotions."""
        state.emotion_vector.valence *= (1.0 - action.magnitude * 0.5)
        state.emotion_vector.arousal *= (1.0 - action.magnitude * 0.3)
        state.stability = min(1.0, state.stability + action.magnitude * 0.5)
        state.intensity = max(
            self._config.stability_floor,
            state.intensity * (1.0 - action.magnitude * 0.3),
        )
        return state

    def _apply_redirect(
        self,
        state: EmotionSnapshot,
        action: RegulationAction,
    ) -> EmotionSnapshot:
        """Redirect emotional energy."""
        if action.target_valence is not None:
            state.emotion_vector.valence = action.target_valence
        if action.target_arousal is not None:
            state.emotion_vector.arousal = action.target_arousal
        state.current_emotion = state.emotion_vector.category
        return state

    def _apply_recover(
        self,
        state: EmotionSnapshot,
        action: RegulationAction,
    ) -> EmotionSnapshot:
        """Recover toward emotional baseline."""
        recovery = action.magnitude
        state.emotion_vector.valence *= (1.0 - recovery)
        state.emotion_vector.arousal = (
            state.emotion_vector.arousal * (1.0 - recovery)
            + self._config.baseline_arousal * recovery
        )
        state.intensity = max(
            self._config.stability_floor,
            state.intensity * (1.0 - recovery),
        )
        state.energy_level = min(
            0.5,
            state.energy_level + recovery * 0.5,
        )
        return state

    def _apply_adaptive(
        self,
        state: EmotionSnapshot,
        action: RegulationAction,
    ) -> EmotionSnapshot:
        """Apply adaptive regulation based on context."""
        # Adaptive uses dampen or recover based on the state
        if abs(state.emotion_vector.valence) > 0.5:
            return self._apply_recover(state, action)
        return self._apply_stabilize(state, action)

    # ----------------------------------------------------------
    # History and stats
    # ----------------------------------------------------------

    def get_recent_actions(
        self,
        user_id: str,
        limit: int = 5,
    ) -> List[RegulationAction]:
        """Get recent regulation actions for a user."""
        log = self._get_action_log(user_id)
        return list(log)[-limit:]

    def get_adaptation_mode(self, user_id: str) -> AdaptationMode:
        """Get the current adaptation mode for a user."""
        return self._get_adaptation_mode(user_id)

    def get_regulation_stats(self, user_id: str) -> Dict[str, float]:
        """Get regulation statistics for a user."""
        history = self._get_history(user_id)
        scores = self._get_adaptation_scores(user_id)

        if not history:
            return {
                "history_length": 0,
                "avg_valence": 0.0,
                "avg_arousal": 0.0,
                "valence_stability": 0.0,
                "avg_normalcy": 0.0,
            }

        avg_v = sum(v.valence for v in history) / len(history)
        avg_a = sum(v.arousal for v in history) / len(history)

        # Valence stability (low variance = stable)
        v_variance = sum((v.valence - avg_v) ** 2 for v in history) / len(history)
        v_stability = max(0.0, 1.0 - v_variance * 10)

        avg_score = sum(scores) / len(scores) if scores else 0.5

        return {
            "history_length": len(history),
            "avg_valence": avg_v,
            "avg_arousal": avg_a,
            "valence_stability": v_stability,
            "avg_normalcy": avg_score,
            "adaptation_mode": self._get_adaptation_mode(user_id).value,
        }
