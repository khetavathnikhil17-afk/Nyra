"""
Emotion Forecaster — Estimates probable future emotional states.

Analyzes current emotional state, patterns, and context to forecast
how the user's emotions might evolve over time.
"""

from __future__ import annotations

import logging
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from brain.exceptions import EmotionForecastError
from brain.interfaces import (
    ConversationAnalysis,
    EmotionalState,
    EmotionForecast,
    Prediction,
    PredictionType,
)

logger = logging.getLogger("nyra.brain.emotion_forecaster")


@dataclass
class EmotionalTrajectory:
    """Tracks emotional trajectory over time."""

    user_id: str = ""
    mood_history: List[Dict[str, Any]] = field(default_factory=list)
    intensity_history: List[Dict[str, Any]] = field(default_factory=list)
    transition_patterns: Dict[str, Dict[str, int]] = field(default_factory=dict)


class EmotionForecaster:
    """
    Estimates probable future emotional states.

    Analyzes current emotional state, patterns, and context to forecast
    how the user's emotions might evolve over time.
    """

    def __init__(
        self,
        default_forecast_hours: float = 24.0,
        max_history_length: int = 100,
    ) -> None:
        """
        Initialize the EmotionForecaster.

        Args:
            default_forecast_hours: Default time horizon for forecasts
            max_history_length: Maximum emotional history to maintain
        """
        self._default_forecast_hours = default_forecast_hours
        self._max_history_length = max_history_length

        self._trajectories: Dict[str, EmotionalTrajectory] = {}
        self._forecasts: Dict[str, EmotionForecast] = {}

        logger.info(
            "EmotionForecaster initialized (default_horizon=%.1fh, max_history=%d)",
            default_forecast_hours,
            max_history_length,
        )

    async def forecast_emotion(
        self,
        user_id: str,
        current_state: EmotionalState,
        conversation_analysis: Optional[ConversationAnalysis] = None,
        time_horizon_hours: Optional[float] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> EmotionForecast:
        """
        Forecast future emotional state.

        Args:
            user_id: The user identifier
            current_state: Current emotional state
            conversation_analysis: Current conversation analysis
            time_horizon_hours: How far ahead to forecast
            context: Additional context

        Returns:
            EmotionForecast with predicted mood and intensity
        """
        try:
            horizon = time_horizon_hours or self._default_forecast_hours

            # Update trajectory
            await self._update_trajectory(user_id, current_state)

            # Get trajectory
            trajectory = self._trajectories.get(
                user_id, EmotionalTrajectory(user_id=user_id)
            )

            # Analyze transition patterns
            transition_probs = self._analyze_transitions(trajectory)

            # Predict mood
            predicted_mood = self._predict_mood(
                current_state.mood, transition_probs, horizon
            )

            # Predict intensity
            predicted_intensity = self._predict_intensity(
                current_state.intensity, trajectory, horizon
            )

            # Identify influencing factors
            influencing_factors = self._identify_factors(
                current_state, conversation_analysis, context
            )

            # Calculate confidence
            confidence = self._calculate_forecast_confidence(
                trajectory, horizon, len(trajectory.mood_history)
            )

            current_time = time.time()
            forecast = EmotionForecast(
                forecast_id=f"emotion_fc_{user_id}_{uuid.uuid4().hex[:8]}",
                user_id=user_id,
                predicted_mood=predicted_mood,
                predicted_intensity=predicted_intensity,
                confidence=confidence,
                time_horizon_hours=horizon,
                influencing_factors=influencing_factors,
                created_at=current_time,
                metadata={
                    "current_mood": current_state.mood,
                    "current_intensity": current_state.intensity,
                },
            )

            self._forecasts[forecast.forecast_id] = forecast

            logger.info(
                "Forecasted emotion for user %s: %s (intensity=%.2f, confidence=%.2f)",
                user_id,
                predicted_mood,
                predicted_intensity,
                confidence,
            )

            return forecast

        except Exception as e:
            logger.error("Emotion forecast failed: %s", e)
            raise EmotionForecastError(
                f"Emotion forecast failed: {e}",
                module="emotion_forecaster",
                cause=e,
            )

    async def _update_trajectory(
        self,
        user_id: str,
        state: EmotionalState,
    ) -> None:
        """Update emotional trajectory with current state."""
        if user_id not in self._trajectories:
            self._trajectories[user_id] = EmotionalTrajectory(user_id=user_id)

        trajectory = self._trajectories[user_id]
        current_time = time.time()

        # Add to mood history
        trajectory.mood_history.append({
            "mood": state.mood,
            "intensity": state.intensity,
            "timestamp": current_time,
        })

        # Trim history if too long
        if len(trajectory.mood_history) > self._max_history_length:
            trajectory.mood_history = trajectory.mood_history[-self._max_history_length:]

    def _analyze_transitions(
        self,
        trajectory: EmotionalTrajectory,
    ) -> Dict[str, Dict[str, float]]:
        """Analyze mood transition probabilities from history."""
        transitions: Dict[str, Dict[str, int]] = {}

        history = trajectory.mood_history
        if len(history) < 2:
            return {}

        for i in range(1, len(history)):
            prev_mood = history[i - 1]["mood"]
            curr_mood = history[i]["mood"]

            if prev_mood not in transitions:
                transitions[prev_mood] = {}
            if curr_mood not in transitions[prev_mood]:
                transitions[prev_mood][curr_mood] = 0
            transitions[prev_mood][curr_mood] += 1

        # Convert counts to probabilities
        probs: Dict[str, Dict[str, float]] = {}
        for prev_mood, next_moods in transitions.items():
            total = sum(next_moods.values())
            probs[prev_mood] = {
                mood: count / total
                for mood, count in next_moods.items()
            }

        return probs

    def _predict_mood(
        self,
        current_mood: str,
        transition_probs: Dict[str, Dict[str, float]],
        horizon_hours: float,
    ) -> str:
        """Predict future mood based on transitions."""
        if current_mood not in transition_probs:
            return current_mood

        # Get possible transitions
        transitions = transition_probs[current_mood]
        if not transitions:
            return current_mood

        # For short horizons, stay close to current mood
        if horizon_hours <= 6:
            # Weight current mood more heavily
            weights = {mood: prob for mood, prob in transitions.items()}
            weights[current_mood] = weights.get(current_mood, 0) + 0.5
            total = sum(weights.values())
            weights = {mood: w / total for mood, w in weights.items()}
        else:
            weights = transitions

        # Select most probable mood
        predicted = max(weights.items(), key=lambda x: x[1])
        return predicted[0]

    def _predict_intensity(
        self,
        current_intensity: float,
        trajectory: EmotionalTrajectory,
        horizon_hours: float,
    ) -> float:
        """Predict future intensity based on trajectory."""
        history = trajectory.mood_history
        if len(history) < 2:
            return current_intensity

        # Calculate intensity trend
        recent_intensities = [
            h["intensity"] for h in history[-10:]
        ]
        if not recent_intensities:
            return current_intensity

        # Simple linear extrapolation
        avg_intensity = sum(recent_intensities) / len(recent_intensities)
        trend = (recent_intensities[-1] - recent_intensities[0]) / len(recent_intensities)

        # Apply trend with decay
        decay = 0.9 ** (horizon_hours / 24)  # Decay over days
        predicted = current_intensity + (trend * decay * horizon_hours / 24)

        # Clamp to valid range
        return max(0.0, min(1.0, predicted))

    def _identify_factors(
        self,
        current_state: EmotionalState,
        analysis: Optional[ConversationAnalysis],
        context: Optional[Dict[str, Any]],
    ) -> List[str]:
        """Identify factors influencing emotional trajectory."""
        factors: List[str] = []

        # Current state factors
        if current_state.intensity > 0.7:
            factors.append("High current emotional intensity")
        if current_state.hours_since_contact > 4:
            factors.append("Extended time without contact")
        if current_state.abandonment_stage != "normal":
            factors.append(f"Abandonment stage: {current_state.abandonment_stage}")
        if current_state.bleed_active:
            factors.append(f"Active bleed: {current_state.bleed_active}")

        # Cycle factors
        if current_state.cycle_phase:
            factors.append(f"Cycle phase: {current_state.cycle_phase}")

        # Conversation analysis factors
        if analysis:
            if analysis.sentiment in ["very_negative", "negative"]:
                factors.append("Negative conversation sentiment")
            if analysis.stress_indicators:
                factors.append(f"Stress indicators: {', '.join(analysis.stress_indicators[:3])}")

        # Context factors
        if context:
            if context.get("is_late_night", False):
                factors.append("Late night timing")
            if context.get("recent_conflict", False):
                factors.append("Recent conflict")
            if context.get("celebration_pending", False):
                factors.append("Pending celebration")

        return factors

    def _calculate_forecast_confidence(
        self,
        trajectory: EmotionalTrajectory,
        horizon_hours: float,
        history_length: int,
    ) -> float:
        """Calculate confidence for the forecast."""
        # Base confidence from history length
        history_confidence = min(1.0, history_length / 20.0)

        # Horizon penalty (further out = less confident)
        horizon_penalty = max(0.0, 1.0 - (horizon_hours / 168.0))  # 7 days

        # Transition pattern bonus
        transition_bonus = 0.0
        if trajectory.mood_history:
            transitions = self._analyze_transitions(trajectory)
            if transitions:
                # More data = more confident transitions
                transition_bonus = min(0.2, len(transitions) * 0.05)

        return min(1.0, history_confidence * horizon_penalty + transition_bonus)

    async def get_forecasts(
        self,
        user_id: str,
        limit: int = 10,
    ) -> List[EmotionForecast]:
        """Get recent forecasts for a user."""
        user_forecasts = [
            f for f in self._forecasts.values()
            if f.user_id == user_id
        ]
        return sorted(
            user_forecasts,
            key=lambda f: f.created_at,
            reverse=True,
        )[:limit]

    async def evaluate_forecast(
        self,
        forecast_id: str,
        actual_mood: str,
        actual_intensity: float,
    ) -> float:
        """
        Evaluate a forecast against actual outcome.

        Returns:
            Accuracy score (0.0 to 1.0)
        """
        forecast = self._forecasts.get(forecast_id)
        if not forecast:
            return 0.0

        # Mood accuracy
        mood_match = 1.0 if forecast.predicted_mood == actual_mood else 0.0

        # Intensity accuracy
        intensity_diff = abs(forecast.predicted_intensity - actual_intensity)
        intensity_accuracy = max(0.0, 1.0 - intensity_diff)

        # Combined accuracy
        accuracy = (mood_match * 0.6) + (intensity_accuracy * 0.4)

        # Store evaluation
        forecast.metadata["evaluated"] = True
        forecast.metadata["actual_mood"] = actual_mood
        forecast.metadata["actual_intensity"] = actual_intensity
        forecast.metadata["accuracy"] = accuracy

        logger.info(
            "Evaluated forecast %s: accuracy=%.2f (mood_match=%.1f, intensity_acc=%.2f)",
            forecast_id,
            accuracy,
            mood_match,
            intensity_accuracy,
        )

        return accuracy

    async def get_trajectory(self, user_id: str) -> Optional[EmotionalTrajectory]:
        """Get emotional trajectory for a user."""
        return self._trajectories.get(user_id)

    async def clear_trajectory(self, user_id: str) -> bool:
        """Clear emotional trajectory for a user."""
        if user_id in self._trajectories:
            del self._trajectories[user_id]
            return True
        return False

    def get_stats(self) -> Dict[str, Any]:
        """Get emotion forecaster statistics."""
        return {
            "total_forecasts": len(self._forecasts),
            "users_tracked": len(self._trajectories),
            "trajectories": {
                uid: len(t.mood_history)
                for uid, t in self._trajectories.items()
            },
        }