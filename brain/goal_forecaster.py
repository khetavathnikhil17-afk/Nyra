"""
Goal Forecaster — Predicts goal completion, burnout risk, and abandonment risk.

Analyzes goal progress, motivation state, and historical patterns to forecast
outcomes and provide early warnings.
"""

from __future__ import annotations

import logging
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from brain.exceptions import GoalForecastError
from brain.interfaces import (
    Goal,
    GoalForecast,
    GoalStatus,
    MotivationState,
)

logger = logging.getLogger("nyra.brain.goal_forecaster")


@dataclass
class GoalProgressHistory:
    """Historical progress data for a goal."""

    goal_id: str = ""
    progress_snapshots: List[Dict[str, Any]] = field(default_factory=list)
    last_significant_progress: float = 0.0
    progress_velocity: float = 0.0
    momentum_score: float = 0.0


class GoalForecaster:
    """
    Predicts goal completion, burnout risk, and abandonment risk.

    Analyzes goal progress, motivation state, and historical patterns to forecast
    outcomes and provide early warnings.
    """

    def __init__(
        self,
        max_history_per_goal: int = 50,
        velocity_window_days: int = 14,
    ) -> None:
        """
        Initialize the GoalForecaster.

        Args:
            max_history_per_goal: Maximum progress history to maintain per goal
            velocity_window_days: Days to consider for velocity calculation
        """
        self._max_history_per_goal = max_history_per_goal
        self._velocity_window_days = velocity_window_days

        self._progress_history: Dict[str, GoalProgressHistory] = {}
        self._forecasts: Dict[str, GoalForecast] = {}

        logger.info(
            "GoalForecaster initialized (max_history=%d, velocity_window=%dd)",
            max_history_per_goal,
            velocity_window_days,
        )

    async def forecast_goal(
        self,
        goal: Goal,
        motivation_state: Optional[MotivationState] = None,
        historical_goals: Optional[List[Goal]] = None,
    ) -> GoalForecast:
        """
        Forecast outcome for a goal.

        Args:
            goal: The goal to forecast
            motivation_state: Current motivation state
            historical_goals: Historical completed/abandoned goals for comparison

        Returns:
            GoalForecast with completion probability and risks
        """
        try:
            # Update progress history
            await self._update_progress_history(goal)

            # Get progress history
            history = self._progress_history.get(
                goal.goal_id,
                GoalProgressHistory(goal_id=goal.goal_id),
            )

            # Calculate completion probability
            completion_prob = self._calculate_completion_probability(
                goal, motivation_state, history, historical_goals
            )

            # Calculate estimated completion days
            estimated_days = self._estimate_completion_days(
                goal, history
            )

            # Calculate burnout risk
            burnout_risk = self._calculate_burnout_risk(
                goal, motivation_state, history
            )

            # Calculate abandonment risk
            abandonment_risk = self._calculate_abandonment_risk(
                goal, motivation_state, history, historical_goals
            )

            # Identify influencing factors
            influencing_factors = self._identify_factors(
                goal, motivation_state, history
            )

            # Calculate confidence
            confidence = self._calculate_forecast_confidence(
                goal, history, motivation_state
            )

            current_time = time.time()
            forecast = GoalForecast(
                forecast_id=f"goal_fc_{goal.goal_id}_{uuid.uuid4().hex[:8]}",
                user_id=goal.user_id,
                goal_id=goal.goal_id,
                completion_probability=completion_prob,
                estimated_completion_days=estimated_days,
                burnout_risk=burnout_risk,
                abandonment_risk=abandonment_risk,
                confidence=confidence,
                influencing_factors=influencing_factors,
                created_at=current_time,
                metadata={
                    "current_progress": goal.progress_percentage,
                    "days_since_creation": (current_time - goal.created_at) / 86400 if goal.created_at else 0,
                },
            )

            self._forecasts[forecast.forecast_id] = forecast

            logger.info(
                "Forecasted goal %s: completion=%.2f, burnout=%.2f, abandonment=%.2f",
                goal.goal_id,
                completion_prob,
                burnout_risk,
                abandonment_risk,
            )

            return forecast

        except Exception as e:
            logger.error("Goal forecast failed for %s: %s", goal.goal_id, e)
            raise GoalForecastError(
                f"Goal forecast failed: {e}",
                module="goal_forecaster",
                cause=e,
            )

    async def _update_progress_history(self, goal: Goal) -> None:
        """Update progress history for a goal."""
        if goal.goal_id not in self._progress_history:
            self._progress_history[goal.goal_id] = GoalProgressHistory(
                goal_id=goal.goal_id
            )

        history = self._progress_history[goal.goal_id]
        current_time = time.time()

        # Add current progress snapshot
        snapshot = {
            "progress": goal.progress_percentage,
            "timestamp": current_time,
            "status": goal.status,
        }
        history.progress_snapshots.append(snapshot)

        # Trim history if too long
        if len(history.progress_snapshots) > self._max_history_per_goal:
            history.progress_snapshots = history.progress_snapshots[-self._max_history_per_goal:]

        # Update last significant progress (>= 5% increase)
        if len(history.progress_snapshots) >= 2:
            prev_progress = history.progress_snapshots[-2]["progress"]
            if goal.progress_percentage - prev_progress >= 5:
                history.last_significant_progress = current_time

        # Calculate velocity
        history.progress_velocity = self._calculate_velocity(history)
        history.momentum_score = self._calculate_momentum(history)

    def _calculate_velocity(self, history: GoalProgressHistory) -> float:
        """Calculate progress velocity (progress per day)."""
        snapshots = history.progress_snapshots
        if len(snapshots) < 2:
            return 0.0

        # Get snapshots within velocity window
        cutoff = time.time() - (self._velocity_window_days * 86400)
        recent = [s for s in snapshots if s["timestamp"] >= cutoff]

        if len(recent) < 2:
            return 0.0

        # Calculate velocity
        time_span = (recent[-1]["timestamp"] - recent[0]["timestamp"]) / 86400
        if time_span <= 0:
            return 0.0

        progress_change = recent[-1]["progress"] - recent[0]["progress"]
        return progress_change / time_span

    def _calculate_momentum(self, history: GoalProgressHistory) -> float:
        """Calculate momentum score (0.0 to 1.0)."""
        velocity = history.progress_velocity
        # Normalize velocity to 0-1 range (assuming max 10% per day is strong)
        momentum = min(1.0, max(0.0, velocity / 10.0))
        return momentum

    def _calculate_completion_probability(
        self,
        goal: Goal,
        motivation: Optional[MotivationState],
        history: GoalProgressHistory,
        historical_goals: Optional[List[Goal]],
    ) -> float:
        """Calculate probability of goal completion."""
        score = 0.0

        # Progress factor (0.0 to 0.3)
        score += (goal.progress_percentage / 100.0) * 0.3

        # Velocity factor (0.0 to 0.25)
        velocity_score = min(1.0, history.progress_velocity / 5.0)
        score += velocity_score * 0.25

        # Motivation factor (0.0 to 0.2)
        if motivation:
            motivation_score = (
                motivation.motivation * 0.5 +
                motivation.confidence * 0.3 +
                (1.0 - motivation.burnout_risk) * 0.2
            )
            score += motivation_score * 0.2

        # Deadline factor (0.0 to 0.15)
        if goal.deadline:
            try:
                deadline_ts = float(goal.deadline)
                days_until = (deadline_ts - time.time()) / 86400
                if days_until > 0:
                    # More time = higher score, but diminishing returns
                    time_score = min(1.0, days_until / 30.0)
                    score += time_score * 0.15
                else:
                    # Past deadline
                    score *= 0.5
            except (ValueError, TypeError):
                pass

        # Historical completion rate factor (0.0 to 0.1)
        if historical_goals:
            completed = sum(
                1 for g in historical_goals
                if g.status == GoalStatus.COMPLETED.value
            )
            completion_rate = completed / len(historical_goals)
            score += completion_rate * 0.1

        # Momentum factor (0.0 to 0.1)
        score += history.momentum_score * 0.1

        return min(1.0, max(0.0, score))

    def _estimate_completion_days(
        self,
        goal: Goal,
        history: GoalProgressHistory,
    ) -> Optional[float]:
        """Estimate days until completion."""
        if goal.progress_percentage >= 100:
            return 0.0

        velocity = history.progress_velocity
        if velocity <= 0:
            return None

        remaining = 100.0 - goal.progress_percentage
        estimated_days = remaining / velocity

        return max(0.0, estimated_days)

    def _calculate_burnout_risk(
        self,
        goal: Goal,
        motivation: Optional[MotivationState],
        history: GoalProgressHistory,
    ) -> float:
        """Calculate burnout risk (0.0 to 1.0)."""
        risk = 0.0

        # Motivation-based risk
        if motivation:
            risk += motivation.burnout_risk * 0.4
            risk += (1.0 - motivation.motivation) * 0.2

        # Velocity decline risk
        if len(history.progress_snapshots) >= 3:
            recent_velocities = []
            for i in range(2, len(history.progress_snapshots)):
                window = history.progress_snapshots[i-2:i+1]
                if len(window) >= 2:
                    time_span = (window[-1]["timestamp"] - window[0]["timestamp"]) / 86400
                    if time_span > 0:
                        vel = (window[-1]["progress"] - window[0]["progress"]) / time_span
                        recent_velocities.append(vel)

            if len(recent_velocities) >= 2:
                # Check for declining velocity
                if recent_velocities[-1] < recent_velocities[0] * 0.5:
                    risk += 0.2

        # Stagnation risk (no significant progress in 14 days)
        days_since_progress = (time.time() - history.last_significant_progress) / 86400
        if days_since_progress > 14:
            risk += min(0.2, (days_since_progress - 14) / 30 * 0.2)

        return min(1.0, max(0.0, risk))

    def _calculate_abandonment_risk(
        self,
        goal: Goal,
        motivation: Optional[MotivationState],
        history: GoalProgressHistory,
        historical_goals: Optional[List[Goal]],
    ) -> float:
        """Calculate abandonment risk (0.0 to 1.0)."""
        risk = 0.0

        # Motivation-based risk
        if motivation:
            risk += (1.0 - motivation.motivation) * 0.3
            risk += motivation.frustration * 0.2

        # Historical abandonment rate
        if historical_goals:
            abandoned = sum(
                1 for g in historical_goals
                if g.status == GoalStatus.ABANDONED.value
            )
            abandonment_rate = abandoned / len(historical_goals)
            risk += abandonment_rate * 0.2

        # Stagnation risk
        days_since_progress = (time.time() - history.last_significant_progress) / 86400
        if days_since_progress > 21:
            risk += min(0.2, (days_since_progress - 21) / 30 * 0.2)

        # Low progress risk
        if goal.progress_percentage < 20 and goal.created_at:
            days_old = (time.time() - goal.created_at) / 86400
            if days_old > 30:
                risk += 0.1

        return min(1.0, max(0.0, risk))

    def _identify_factors(
        self,
        goal: Goal,
        motivation: Optional[MotivationState],
        history: GoalProgressHistory,
    ) -> List[str]:
        """Identify factors influencing the forecast."""
        factors: List[str] = []

        # Progress factors
        if goal.progress_percentage >= 80:
            factors.append("Near completion")
        elif goal.progress_percentage < 20:
            factors.append("Early stage")

        # Velocity factors
        if history.progress_velocity > 5:
            factors.append("Strong progress velocity")
        elif history.progress_velocity < 1:
            factors.append("Slow progress velocity")

        # Motivation factors
        if motivation:
            if motivation.motivation > 0.7:
                factors.append("High motivation")
            elif motivation.motivation < 0.3:
                factors.append("Low motivation")
            if motivation.burnout_risk > 0.6:
                factors.append("High burnout risk")
            if motivation.momentum > 0.5:
                factors.append("Strong momentum")

        # Stagnation factors
        days_since_progress = (time.time() - history.last_significant_progress) / 86400
        if days_since_progress > 14:
            factors.append(f"No significant progress in {days_since_progress:.0f} days")

        # Deadline factors
        if goal.deadline:
            try:
                deadline_ts = float(goal.deadline)
                days_until = (deadline_ts - time.time()) / 86400
                if days_until < 7:
                    factors.append("Deadline approaching soon")
                elif days_until > 60:
                    factors.append("Ample time until deadline")
            except (ValueError, TypeError):
                pass

        return factors

    def _calculate_forecast_confidence(
        self,
        goal: Goal,
        history: GoalProgressHistory,
        motivation: Optional[MotivationState],
    ) -> float:
        """Calculate confidence for the forecast."""
        confidence = 0.0

        # History length factor
        history_length = len(history.progress_snapshots)
        confidence += min(0.3, history_length * 0.03)

        # Velocity consistency factor
        if history.progress_velocity > 0:
            confidence += 0.2

        # Motivation data factor
        if motivation:
            confidence += 0.2

        # Goal age factor (older goals = more data)
        if goal.created_at:
            days_old = (time.time() - goal.created_at) / 86400
            confidence += min(0.3, days_old / 30 * 0.3)

        return min(1.0, confidence)

    async def get_forecasts(
        self,
        user_id: str,
        goal_id: Optional[str] = None,
    ) -> List[GoalForecast]:
        """Get forecasts for a user, optionally filtered by goal."""
        forecasts = [
            f for f in self._forecasts.values()
            if f.user_id == user_id
        ]

        if goal_id:
            forecasts = [f for f in forecasts if f.goal_id == goal_id]

        return sorted(forecasts, key=lambda f: f.created_at, reverse=True)

    async def evaluate_forecast(
        self,
        forecast_id: str,
        actual_outcome: str,
    ) -> float:
        """
        Evaluate a forecast against actual outcome.

        Returns:
            Accuracy score (0.0 to 1.0)
        """
        forecast = self._forecasts.get(forecast_id)
        if not forecast:
            return 0.0

        # Simple accuracy based on outcome
        accuracy = 0.0
        if actual_outcome == "completed":
            accuracy = forecast.completion_probability
        elif actual_outcome == "abandoned":
            accuracy = forecast.abandonment_risk
        elif actual_outcome == "burnout":
            accuracy = forecast.burnout_risk

        # Store evaluation
        forecast.metadata["evaluated"] = True
        forecast.metadata["actual_outcome"] = actual_outcome
        forecast.metadata["accuracy"] = accuracy

        logger.info(
            "Evaluated goal forecast %s: accuracy=%.2f (outcome=%s)",
            forecast_id,
            accuracy,
            actual_outcome,
        )

        return accuracy

    async def get_progress_history(
        self,
        goal_id: str,
    ) -> Optional[GoalProgressHistory]:
        """Get progress history for a goal."""
        return self._progress_history.get(goal_id)

    def get_stats(self) -> Dict[str, Any]:
        """Get goal forecaster statistics."""
        return {
            "total_forecasts": len(self._forecasts),
            "goals_tracked": len(self._progress_history),
            "forecasts_by_type": {
                "completion": sum(
                    1 for f in self._forecasts.values()
                    if f.completion_probability > 0.5
                ),
                "at_risk": sum(
                    1 for f in self._forecasts.values()
                    if f.burnout_risk > 0.5 or f.abandonment_risk > 0.5
                ),
            },
        }