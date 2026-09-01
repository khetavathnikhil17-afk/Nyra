"""
Prediction Orchestrator — Top-level coordinator for predictive intelligence.

Integrates all prediction subsystems (pattern detection, emotion forecasting,
goal forecasting, proactive assistance) and provides unified interface for
the brain pipeline.
"""

from __future__ import annotations

import logging
import time
from typing import Any, Dict, List, Optional

from brain.confidence_model import ConfidenceModel
from brain.emotion_forecaster import EmotionForecaster
from brain.exceptions import PredictionOrchestrationError
from brain.goal_forecaster import GoalForecaster
from brain.pattern_detector import PatternDetector
from brain.prediction_engine import PredictionEngine
from brain.prediction_evaluator import PredictionEvaluator
from brain.predictive_memory import PredictiveMemory
from brain.proactive_assistant import ProactiveAssistant
from brain.interfaces import (
    ConversationAnalysis,
    DetectedPattern,
    EmotionalState,
    EmotionForecast,
    Goal,
    GoalForecast,
    Prediction,
    PredictionContext,
    PredictionType,
    ProactiveAction,
)

logger = logging.getLogger("nyra.brain.prediction_orchestrator")


class PredictionOrchestrator:
    """
    Top-level coordinator for predictive intelligence.

    Integrates all prediction subsystems and provides unified interface
    for the brain pipeline.
    """

    def __init__(
        self,
        pattern_detector: Optional[PatternDetector] = None,
        prediction_engine: Optional[PredictionEngine] = None,
        emotion_forecaster: Optional[EmotionForecaster] = None,
        goal_forecaster: Optional[GoalForecaster] = None,
        proactive_assistant: Optional[ProactiveAssistant] = None,
        predictive_memory: Optional[PredictiveMemory] = None,
        prediction_evaluator: Optional[PredictionEvaluator] = None,
        confidence_model: Optional[ConfidenceModel] = None,
    ) -> None:
        """
        Initialize the PredictionOrchestrator.

        Args:
            pattern_detector: Pattern detection engine
            prediction_engine: Core prediction engine
            emotion_forecaster: Emotion forecasting engine
            goal_forecaster: Goal forecasting engine
            proactive_assistant: Proactive assistance engine
            predictive_memory: Predictive memory system
            prediction_evaluator: Prediction evaluation engine
            confidence_model: Confidence scoring model
        """
        self._confidence_model = confidence_model or ConfidenceModel()
        self._pattern_detector = pattern_detector or PatternDetector()
        self._prediction_engine = prediction_engine or PredictionEngine(
            confidence_model=self._confidence_model
        )
        self._emotion_forecaster = emotion_forecaster or EmotionForecaster()
        self._goal_forecaster = goal_forecaster or GoalForecaster()
        self._proactive_assistant = proactive_assistant or ProactiveAssistant()
        self._predictive_memory = predictive_memory or PredictiveMemory()
        self._prediction_evaluator = prediction_evaluator or PredictionEvaluator(
            confidence_model=self._confidence_model
        )

        self._user_contexts: Dict[str, PredictionContext] = {}

        logger.info("PredictionOrchestrator initialized")

    async def process_conversation(
        self,
        user_id: str,
        conversation_analysis: ConversationAnalysis,
        emotional_state: Optional[EmotionalState] = None,
        active_goals: Optional[List[Goal]] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> PredictionContext:
        """
        Process a conversation and generate prediction context.

        This is the main entry point for the brain pipeline integration.

        Args:
            user_id: The user identifier
            conversation_analysis: Current conversation analysis
            emotional_state: Current emotional state
            active_goals: Current active goals
            context: Additional context

        Returns:
            PredictionContext with all predictions and recommendations
        """
        try:
            current_time = time.time()

            # Detect patterns
            patterns = await self._pattern_detector.detect_patterns(
                user_id, conversation_analysis
            )

            # Generate emotion forecast if state available
            emotion_forecasts: List[EmotionForecast] = []
            if emotional_state:
                forecast = await self._emotion_forecaster.forecast_emotion(
                    user_id, emotional_state, conversation_analysis
                )
                emotion_forecasts.append(forecast)

                # Create prediction from forecast
                await self._prediction_engine.create_prediction(
                    user_id=user_id,
                    prediction_type=PredictionType.EMOTION_FORECAST,
                    title=f"Emotion forecast: {forecast.predicted_mood}",
                    description=f"Predicted mood: {forecast.predicted_mood} with intensity {forecast.predicted_intensity:.2f}",
                    confidence=forecast.confidence,
                    ttl_hours=24.0,
                    metadata={
                        "mood": forecast.predicted_mood,
                        "intensity": forecast.predicted_intensity,
                        "forecast_id": forecast.forecast_id,
                    },
                )

            # Generate goal forecasts if goals available
            goal_forecasts: List[GoalForecast] = []
            if active_goals:
                for goal in active_goals:
                    if goal.status in ["active", "in_progress"]:
                        goal_forecast = await self._goal_forecaster.forecast_goal(goal)
                        goal_forecasts.append(goal_forecast)

                        # Create prediction from goal forecast
                        if goal_forecast.abandonment_risk > 0.5:
                            await self._prediction_engine.create_prediction(
                                user_id=user_id,
                                prediction_type=PredictionType.GOAL_OUTCOME,
                                title=f"Goal at risk: {goal.title}",
                                description=f"Goal '{goal.title}' has high abandonment risk ({goal_forecast.abandonment_risk:.2f})",
                                confidence=goal_forecast.confidence,
                                ttl_hours=168.0,
                                metadata={
                                    "goal_id": goal.goal_id,
                                    "abandonment_risk": goal_forecast.abandonment_risk,
                                    "burnout_risk": goal_forecast.burnout_risk,
                                    "forecast_id": goal_forecast.forecast_id,
                                },
                            )

            # Generate proactive actions
            proactive_actions = await self._proactive_assistant.generate_proactive_actions(
                user_id,
                active_goals=active_goals,
                active_predictions=await self._prediction_engine.get_active_predictions(user_id),
                context=context,
            )

            # Get all active predictions
            active_predictions = await self._prediction_engine.get_active_predictions(user_id)

            # Prefetch memories based on predictions
            prefetched_memories = await self._predictive_memory.prefetch_for_predictions(
                user_id, active_predictions
            )

            # Build prediction context
            prediction_context = PredictionContext(
                user_id=user_id,
                active_predictions=active_predictions,
                detected_patterns=patterns,
                emotion_forecasts=emotion_forecasts,
                goal_forecasts=goal_forecasts,
                proactive_actions=proactive_actions,
                prediction_confidence_summary=self._build_confidence_summary(
                    active_predictions
                ),
                metadata={
                    "prefetched_memories": len(prefetched_memories),
                    "processing_time_ms": (time.time() - current_time) * 1000,
                },
            )

            # Cache context
            self._user_contexts[user_id] = prediction_context

            logger.info(
                "Processed conversation for user %s: %d predictions, %d patterns, %d forecasts, %d actions",
                user_id,
                len(active_predictions),
                len(patterns),
                len(emotion_forecasts) + len(goal_forecasts),
                len(proactive_actions),
            )

            return prediction_context

        except Exception as e:
            logger.error("Conversation processing failed: %s", e)
            raise PredictionOrchestrationError(
                f"Conversation processing failed: {e}",
                module="prediction_orchestrator",
                cause=e,
            )

    async def get_prediction_context(
        self,
        user_id: str,
    ) -> PredictionContext:
        """Get cached prediction context for a user."""
        if user_id in self._user_contexts:
            return self._user_contexts[user_id]
        return PredictionContext(user_id=user_id)

    async def run_background_tasks(
        self,
        user_id: str,
    ) -> Dict[str, Any]:
        """
        Run background prediction tasks.

        This should be called periodically to:
        - Clean up expired predictions
        - Evaluate old predictions
        - Update patterns
        - Recalibrate confidence

        Returns:
            Dictionary with task results
        """
        results: Dict[str, Any] = {}

        try:
            # Cleanup expired predictions
            expired_count = await self._prediction_engine.cleanup_expired()
            results["expired_cleaned"] = expired_count

            # Evaluate old predictions
            active_predictions = await self._prediction_engine.get_active_predictions(user_id)
            if len(active_predictions) >= 10:
                metrics = await self._prediction_evaluator.evaluate_predictions(
                    user_id, active_predictions
                )
                results["evaluation"] = {
                    "total": metrics.total_predictions,
                    "accuracy": metrics.average_accuracy,
                    "calibration_error": metrics.calibration_error,
                }

            # Prune old patterns
            pruned_patterns = await self._pattern_detector.prune_patterns(user_id)
            results["patterns_pruned"] = pruned_patterns

            # Clear old prefetch cache
            cleared_cache = await self._predictive_memory.clear_cache(user_id)
            results["cache_cleared"] = cleared_cache

            logger.info(
                "Background tasks completed for user %s: %s", user_id, results
            )

        except Exception as e:
            logger.error("Background tasks failed: %s", e)
            results["error"] = str(e)

        return results

    def _build_confidence_summary(
        self,
        predictions: List[Prediction],
    ) -> str:
        """Build a human-readable confidence summary."""
        if not predictions:
            return "No active predictions"

        total = len(predictions)
        high_conf = sum(1 for p in predictions if p.confidence >= 0.7)
        med_conf = sum(1 for p in predictions if 0.4 <= p.confidence < 0.7)
        low_conf = sum(1 for p in predictions if p.confidence < 0.4)

        parts = []
        if high_conf > 0:
            parts.append(f"{high_conf} high-confidence")
        if med_conf > 0:
            parts.append(f"{med_conf} medium-confidence")
        if low_conf > 0:
            parts.append(f"{low_conf} low-confidence")

        return f"{total} predictions ({', '.join(parts)})"

    # ============================================================
    # Convenience methods for accessing subsystems
    # ============================================================

    @property
    def pattern_detector(self) -> PatternDetector:
        """Access pattern detector."""
        return self._pattern_detector

    @property
    def prediction_engine(self) -> PredictionEngine:
        """Access prediction engine."""
        return self._prediction_engine

    @property
    def emotion_forecaster(self) -> EmotionForecaster:
        """Access emotion forecaster."""
        return self._emotion_forecaster

    @property
    def goal_forecaster(self) -> GoalForecaster:
        """Access goal forecaster."""
        return self._goal_forecaster

    @property
    def proactive_assistant(self) -> ProactiveAssistant:
        """Access proactive assistant."""
        return self._proactive_assistant

    @property
    def predictive_memory(self) -> PredictiveMemory:
        """Access predictive memory."""
        return self._predictive_memory

    @property
    def prediction_evaluator(self) -> PredictionEvaluator:
        """Access prediction evaluator."""
        return self._prediction_evaluator

    @property
    def confidence_model(self) -> ConfidenceModel:
        """Access confidence model."""
        return self._confidence_model

    def get_stats(self) -> Dict[str, Any]:
        """Get orchestrator statistics."""
        return {
            "pattern_detector": self._pattern_detector.get_stats(),
            "prediction_engine": self._prediction_engine.get_stats(),
            "emotion_forecaster": self._emotion_forecaster.get_stats(),
            "goal_forecaster": self._goal_forecaster.get_stats(),
            "proactive_assistant": self._proactive_assistant.get_stats(),
            "predictive_memory": self._predictive_memory.get_stats(),
            "prediction_evaluator": self._prediction_evaluator.get_stats(),
            "confidence_model": self._confidence_model.get_stats(),
            "cached_contexts": len(self._user_contexts),
        }