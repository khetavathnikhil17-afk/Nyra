"""
Prediction Evaluator — Self-evaluation of prediction performance.

Tracks accuracy, false positives/negatives, calibration, and provides
metrics for improving prediction quality over time.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from brain.confidence_model import ConfidenceModel
from brain.exceptions import PredictionEvaluationError
from brain.interfaces import (
    ConfidenceCalibration,
    Prediction,
    PredictionMetrics,
    PredictionStatus,
)

logger = logging.getLogger("nyra.brain.prediction_evaluator")


@dataclass
class EvaluationWindow:
    """A time window for evaluation."""

    start_time: float = 0.0
    end_time: float = 0.0
    predictions: List[Prediction] = field(default_factory=list)
    confirmed: int = 0
    refuted: int = 0
    expired: int = 0


class PredictionEvaluator:
    """
    Self-evaluation of prediction performance.

    Tracks accuracy, false positives/negatives, calibration, and provides
    metrics for improving prediction quality over time.
    """

    def __init__(
        self,
        confidence_model: Optional[ConfidenceModel] = None,
        evaluation_window_hours: float = 168.0,  # 7 days
        min_predictions_for_evaluation: int = 10,
    ) -> None:
        """
        Initialize the PredictionEvaluator.

        Args:
            confidence_model: ConfidenceModel for calibration data
            evaluation_window_hours: Time window for evaluation
            min_predictions_for_evaluation: Minimum predictions needed for evaluation
        """
        self._confidence_model = confidence_model or ConfidenceModel()
        self._evaluation_window_hours = evaluation_window_hours
        self._min_predictions_for_evaluation = min_predictions_for_evaluation

        self._evaluation_history: Dict[str, List[EvaluationWindow]] = {}
        self._metrics_cache: Dict[str, PredictionMetrics] = {}

        logger.info(
            "PredictionEvaluator initialized (window=%.1fh, min_predictions=%d)",
            evaluation_window_hours,
            min_predictions_for_evaluation,
        )

    async def evaluate_predictions(
        self,
        user_id: str,
        predictions: Optional[List[Prediction]] = None,
    ) -> PredictionMetrics:
        """
        Evaluate predictions for a user.

        Args:
            user_id: The user identifier
            predictions: Predictions to evaluate (uses all if None)

        Returns:
            PredictionMetrics with evaluation results
        """
        try:
            if predictions is None:
                # Would need to get all predictions from PredictionEngine
                # For now, use empty list
                predictions = []

            # Filter to evaluation window
            cutoff = time.time() - (self._evaluation_window_hours * 3600)
            window_predictions = [
                p for p in predictions
                if p.created_at >= cutoff
            ]

            if len(window_predictions) < self._min_predictions_for_evaluation:
                logger.info(
                    "Not enough predictions for evaluation (%d < %d)",
                    len(window_predictions),
                    self._min_predictions_for_evaluation,
                )
                return PredictionMetrics(user_id=user_id)

            # Calculate metrics
            metrics = self._calculate_metrics(user_id, window_predictions)

            # Update calibration data
            self._update_calibration(window_predictions)

            # Cache metrics
            self._metrics_cache[user_id] = metrics

            # Store evaluation window
            if user_id not in self._evaluation_history:
                self._evaluation_history[user_id] = []

            window = EvaluationWindow(
                start_time=cutoff,
                end_time=time.time(),
                predictions=window_predictions,
                confirmed=metrics.confirmed_predictions,
                refuted=metrics.refuted_predictions,
                expired=metrics.expired_predictions,
            )
            self._evaluation_history[user_id].append(window)

            # Trim history
            if len(self._evaluation_history[user_id]) > 10:
                self._evaluation_history[user_id] = self._evaluation_history[user_id][-10:]

            logger.info(
                "Evaluated %d predictions for user %s: accuracy=%.2f, calibration_error=%.3f",
                len(window_predictions),
                user_id,
                metrics.average_accuracy,
                metrics.calibration_error,
            )

            return metrics

        except Exception as e:
            logger.error("Prediction evaluation failed: %s", e)
            raise PredictionEvaluationError(
                f"Prediction evaluation failed: {e}",
                module="prediction_evaluator",
                cause=e,
            )

    def _calculate_metrics(
        self,
        user_id: str,
        predictions: List[Prediction],
    ) -> PredictionMetrics:
        """Calculate evaluation metrics."""
        total = len(predictions)
        confirmed = sum(
            1 for p in predictions
            if p.status == PredictionStatus.CONFIRMED.value
        )
        refuted = sum(
            1 for p in predictions
            if p.status == PredictionStatus.REFUTED.value
        )
        expired = sum(
            1 for p in predictions
            if p.status == PredictionStatus.EXPIRED.value
        )

        # Average confidence
        avg_confidence = (
            sum(p.confidence for p in predictions) / total
            if total > 0
            else 0.0
        )

        # Average accuracy (confirmed / (confirmed + refuted))
        evaluated = confirmed + refuted
        avg_accuracy = confirmed / evaluated if evaluated > 0 else 0.0

        # Calibration error
        calibration_error = self._calculate_calibration_error(predictions)

        # False positive/negative rates
        false_positive_rate = refuted / total if total > 0 else 0.0
        false_negative_rate = 0.0  # Would need negative predictions

        return PredictionMetrics(
            user_id=user_id,
            total_predictions=total,
            confirmed_predictions=confirmed,
            refuted_predictions=refuted,
            expired_predictions=expired,
            average_confidence=avg_confidence,
            average_accuracy=avg_accuracy,
            calibration_error=calibration_error,
            false_positive_rate=false_positive_rate,
            false_negative_rate=false_negative_rate,
            last_evaluated=time.time(),
        )

    def _calculate_calibration_error(
        self,
        predictions: List[Prediction],
    ) -> float:
        """Calculate calibration error (ECE - Expected Calibration Error)."""
        if not predictions:
            return 0.0

        # Create confidence buckets
        buckets: Dict[str, List[Prediction]] = {}
        for p in predictions:
            bucket = self._get_bucket(p.confidence)
            if bucket not in buckets:
                buckets[bucket] = []
            buckets[bucket].append(p)

        # Calculate ECE
        total_error = 0.0
        total_predictions = len(predictions)

        for bucket_key, bucket_preds in buckets.items():
            if not bucket_preds:
                continue

            # Calculate bucket accuracy
            confirmed = sum(
                1 for p in bucket_preds
                if p.status == PredictionStatus.CONFIRMED.value
            )
            accuracy = confirmed / len(bucket_preds)

            # Calculate bucket confidence (average)
            avg_confidence = sum(p.confidence for p in bucket_preds) / len(bucket_preds)

            # Weighted absolute error
            weight = len(bucket_preds) / total_predictions
            error = abs(accuracy - avg_confidence) * weight
            total_error += error

        return total_error

    def _get_bucket(self, confidence: float) -> str:
        """Get confidence bucket for a confidence score."""
        bucket_index = int(confidence * 10)
        bucket_index = min(9, max(0, bucket_index))
        return f"{bucket_index * 10}-{(bucket_index + 1) * 10}"

    def _update_calibration(self, predictions: List[Prediction]) -> None:
        """Update calibration data with prediction outcomes."""
        for prediction in predictions:
            if prediction.status in [
                PredictionStatus.CONFIRMED.value,
                PredictionStatus.REFUTED.value,
            ]:
                was_correct = prediction.status == PredictionStatus.CONFIRMED.value
                self._confidence_model.update_calibration(
                    prediction.confidence, was_correct
                )

    async def get_metrics(self, user_id: str) -> PredictionMetrics:
        """Get cached metrics for a user."""
        if user_id in self._metrics_cache:
            return self._metrics_cache[user_id]
        return PredictionMetrics(user_id=user_id)

    async def recalibrate(self, user_id: Optional[str] = None) -> ConfidenceCalibration:
        """
        Recalibrate confidence model based on historical data.

        Returns:
            ConfidenceCalibration with recalibration results
        """
        # Get calibration data
        calibration_data = self._confidence_model.get_calibration_data()

        # Calculate overall calibration error
        overall_error = self._confidence_model.get_overall_calibration_error()

        # Create calibration result
        if calibration_data:
            # Use the bucket with most predictions
            best_bucket = max(
                calibration_data,
                key=lambda c: c.total_predictions,
            )
            return best_bucket

        return ConfidenceCalibration(
            bucket="overall",
            total_predictions=0,
            correct_predictions=0,
            average_confidence=0.0,
            actual_accuracy=0.0,
            calibration_error=overall_error,
        )

    async def get_evaluation_history(
        self,
        user_id: str,
        limit: int = 10,
    ) -> List[EvaluationWindow]:
        """Get evaluation history for a user."""
        history = self._evaluation_history.get(user_id, [])
        return history[-limit:]

    async def get_accuracy_trend(
        self,
        user_id: str,
        window_count: int = 5,
    ) -> List[Dict[str, Any]]:
        """Get accuracy trend over recent evaluation windows."""
        history = self._evaluation_history.get(user_id, [])
        recent = history[-window_count:]

        trend = []
        for window in recent:
            total = window.confirmed + window.refuted
            accuracy = window.confirmed / total if total > 0 else 0.0
            trend.append({
                "start_time": window.start_time,
                "end_time": window.end_time,
                "total_predictions": len(window.predictions),
                "accuracy": accuracy,
                "confirmed": window.confirmed,
                "refuted": window.refuted,
            })

        return trend

    async def get_confidence_distribution(
        self,
        user_id: str,
    ) -> Dict[str, int]:
        """Get distribution of confidence scores."""
        # Would need access to all predictions
        # For now, return empty
        return {}

    async def identify_improvement_areas(
        self,
        user_id: str,
    ) -> List[Dict[str, Any]]:
        """Identify areas for improvement."""
        metrics = await self.get_metrics(user_id)
        areas = []

        # Check calibration
        if metrics.calibration_error > 0.1:
            areas.append({
                "area": "calibration",
                "issue": "High calibration error",
                "suggestion": "Recalibrate confidence thresholds",
                "severity": "medium",
            })

        # Check accuracy
        if metrics.average_accuracy < 0.6:
            areas.append({
                "area": "accuracy",
                "issue": "Low prediction accuracy",
                "suggestion": "Review prediction patterns and adjust",
                "severity": "high",
            })

        # Check false positive rate
        if metrics.false_positive_rate > 0.3:
            areas.append({
                "area": "false_positives",
                "issue": "High false positive rate",
                "suggestion": "Increase confidence thresholds",
                "severity": "medium",
            })

        return areas

    def get_stats(self) -> Dict[str, Any]:
        """Get evaluator statistics."""
        return {
            "users_evaluated": len(self._evaluation_history),
            "total_windows": sum(
                len(h) for h in self._evaluation_history.values()
            ),
            "cached_metrics": len(self._metrics_cache),
        }