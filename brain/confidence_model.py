"""
Confidence Model — Scoring, calibration, and evidence tracking for predictions.

Manages confidence scores, tracks evidence strength, handles expiration,
and provides calibration data for improving prediction accuracy.
"""

from __future__ import annotations

import logging
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from brain.exceptions import ConfidenceCalibrationError
from brain.interfaces import (
    ConfidenceCalibration,
    PredictionEvidence,
    PredictionMetrics,
)

logger = logging.getLogger("nyra.brain.confidence_model")


@dataclass
class ConfidenceBucket:
    """A bucket for calibration tracking."""

    bucket_id: str = ""
    min_confidence: float = 0.0
    max_confidence: float = 0.0
    total_predictions: int = 0
    correct_predictions: int = 0

    @property
    def accuracy(self) -> float:
        if self.total_predictions == 0:
            return 0.0
        return self.correct_predictions / self.total_predictions

    @property
    def calibration_error(self) -> float:
        if self.total_predictions == 0:
            return 0.0
        expected = (self.min_confidence + self.max_confidence) / 2.0
        return abs(expected - self.accuracy)


@dataclass
class EvidenceTracker:
    """Tracks evidence for a single prediction."""

    prediction_id: str = ""
    evidence_list: List[PredictionEvidence] = field(default_factory=list)
    cumulative_strength: float = 0.0
    evidence_count: int = 0
    last_updated: float = 0.0

    def add_evidence(self, evidence: PredictionEvidence) -> None:
        self.evidence_list.append(evidence)
        self.evidence_count = len(self.evidence_list)
        self.cumulative_strength += evidence.strength
        self.last_updated = time.time()

    def get_average_strength(self) -> float:
        if self.evidence_count == 0:
            return 0.0
        return self.cumulative_strength / self.evidence_count

    def get_recent_evidence(self, max_age_hours: float = 24.0) -> List[PredictionEvidence]:
        cutoff = time.time() - (max_age_hours * 3600)
        return [e for e in self.evidence_list if e.timestamp >= cutoff]


class ConfidenceModel:
    """
    Manages confidence scoring, calibration, and evidence tracking.

    Provides functions to:
    - Calculate composite confidence scores from evidence
    - Track calibration accuracy across prediction buckets
    - Handle prediction expiration
    - Provide metrics for prediction evaluation
    """

    def __init__(self, calibration_window_hours: float = 168.0) -> None:
        """
        Initialize the ConfidenceModel.

        Args:
            calibration_window_hours: Hours to keep calibration data (default: 7 days)
        """
        self._calibration_window_hours = calibration_window_hours
        self._evidence_trackers: Dict[str, EvidenceTracker] = {}
        self._calibration_buckets: Dict[str, ConfidenceBucket] = {}
        self._user_metrics: Dict[str, PredictionMetrics] = {}

        self._initialize_calibration_buckets()
        logger.info("ConfidenceModel initialized")

    def _initialize_calibration_buckets(self) -> None:
        """Initialize standard calibration buckets (0-10%, 10-20%, etc.)."""
        for i in range(10):
            bucket_id = f"bucket_{i * 10}_{(i + 1) * 10}"
            self._calibration_buckets[bucket_id] = ConfidenceBucket(
                bucket_id=bucket_id,
                min_confidence=i * 0.1,
                max_confidence=(i + 1) * 0.1,
            )

    def calculate_composite_confidence(
        self,
        evidence_list: List[PredictionEvidence],
        base_confidence: float = 0.0,
        decay_factor: float = 0.95,
    ) -> float:
        """
        Calculate composite confidence score from multiple evidence pieces.

        Uses a weighted combination of:
        - Base confidence (if provided)
        - Evidence strength average
        - Evidence count bonus
        - Temporal decay for older evidence

        Returns:
            Float between 0.0 and 1.0 representing composite confidence
        """
        if not evidence_list:
            return base_confidence

        # Calculate average evidence strength
        avg_strength = sum(e.strength for e in evidence_list) / len(evidence_list)

        # Apply temporal decay to evidence
        current_time = time.time()
        decayed_strengths = []
        for evidence in evidence_list:
            age_hours = (current_time - evidence.timestamp) / 3600 if evidence.timestamp > 0 else 0
            decay = decay_factor ** age_hours
            decayed_strengths.append(evidence.strength * decay)

        avg_decayed = sum(decayed_strengths) / len(decayed_strengths) if decayed_strengths else 0.0

        # Evidence count bonus (logarithmic scaling)
        import math
        count_bonus = min(0.1, math.log1p(len(evidence_list)) * 0.02)

        # Composite score
        composite = (base_confidence * 0.3) + (avg_decayed * 0.6) + count_bonus
        return min(1.0, max(0.0, composite))

    def track_evidence(self, prediction_id: str, evidence: PredictionEvidence) -> None:
        """Track a new piece of evidence for a prediction."""
        if prediction_id not in self._evidence_trackers:
            self._evidence_trackers[prediction_id] = EvidenceTracker(
                prediction_id=prediction_id
            )
        self._evidence_trackers[prediction_id].add_evidence(evidence)

    def get_evidence_tracker(self, prediction_id: str) -> Optional[EvidenceTracker]:
        """Get the evidence tracker for a prediction."""
        return self._evidence_trackers.get(prediction_id)

    def calculate_confidence_from_tracker(
        self, prediction_id: str, base_confidence: float = 0.0
    ) -> float:
        """Calculate confidence score based on tracked evidence."""
        tracker = self._evidence_trackers.get(prediction_id)
        if not tracker:
            return base_confidence
        return self.calculate_composite_confidence(
            tracker.evidence_list, base_confidence
        )

    def update_calibration(
        self,
        confidence: float,
        was_correct: bool,
    ) -> None:
        """
        Update calibration data with a new prediction outcome.

        Args:
            confidence: The confidence score of the prediction
            was_correct: Whether the prediction was correct
        """
        bucket = self._get_calibration_bucket(confidence)
        if bucket:
            bucket.total_predictions += 1
            if was_correct:
                bucket.correct_predictions += 1

    def _get_calibration_bucket(self, confidence: float) -> Optional[ConfidenceBucket]:
        """Get the calibration bucket for a confidence score."""
        for bucket in self._calibration_buckets.values():
            if bucket.min_confidence <= confidence < bucket.max_confidence:
                return bucket
        # Handle edge case for confidence = 1.0
        if confidence >= 1.0:
            return list(self._calibration_buckets.values())[-1]
        return None

    def get_calibration_data(self) -> List[ConfidenceCalibration]:
        """Get calibration data for all buckets."""
        result = []
        for bucket in self._calibration_buckets.values():
            if bucket.total_predictions > 0:
                result.append(
                    ConfidenceCalibration(
                        bucket=bucket.bucket_id,
                        total_predictions=bucket.total_predictions,
                        correct_predictions=bucket.correct_predictions,
                        average_confidence=(bucket.min_confidence + bucket.max_confidence) / 2,
                        actual_accuracy=bucket.accuracy,
                        calibration_error=bucket.calibration_error,
                    )
                )
        return result

    def get_overall_calibration_error(self) -> float:
        """Calculate overall calibration error across all buckets."""
        total_predictions = 0
        total_error = 0.0

        for bucket in self._calibration_buckets.values():
            if bucket.total_predictions > 0:
                total_predictions += bucket.total_predictions
                total_error += bucket.calibration_error * bucket.total_predictions

        if total_predictions == 0:
            return 0.0
        return total_error / total_predictions

    def check_expiration(
        self,
        prediction_id: str,
        created_at: float,
        expires_at: float,
    ) -> bool:
        """
        Check if a prediction has expired.

        Returns:
            True if expired, False otherwise
        """
        current_time = time.time()
        if expires_at > 0:
            return current_time > expires_at
        # Default expiration: 7 days from creation
        default_expiration = created_at + (7 * 24 * 3600)
        return current_time > default_expiration

    def get_user_metrics(self, user_id: str) -> PredictionMetrics:
        """Get prediction metrics for a user."""
        if user_id not in self._user_metrics:
            self._user_metrics[user_id] = PredictionMetrics(user_id=user_id)
        return self._user_metrics[user_id]

    def update_user_metrics(
        self,
        user_id: str,
        was_correct: bool,
        confidence: float,
    ) -> PredictionMetrics:
        """Update user prediction metrics."""
        metrics = self.get_user_metrics(user_id)
        metrics.total_predictions += 1
        if was_correct:
            metrics.confirmed_predictions += 1
        else:
            metrics.refuted_predictions += 1

        # Update running averages
        total = metrics.total_predictions
        metrics.average_confidence = (
            (metrics.average_confidence * (total - 1) + confidence) / total
        )
        metrics.average_accuracy = metrics.confirmed_predictions / total
        metrics.last_evaluated = time.time()

        return metrics

    def calculate_false_positive_rate(self, user_id: str) -> float:
        """Calculate false positive rate for a user."""
        metrics = self.get_user_metrics(user_id)
        if metrics.total_predictions == 0:
            return 0.0
        # False positives: predicted positive but was wrong
        return metrics.refuted_predictions / metrics.total_predictions

    def calculate_false_negative_rate(self, user_id: str) -> float:
        """Calculate false negative rate for a user.

        Note: This requires tracking negative predictions, which we don't currently do.
        Returns 0.0 as placeholder.
        """
        return 0.0

    def get_confidence_trend(
        self,
        user_id: str,
        window_hours: float = 168.0,
    ) -> List[Dict[str, Any]]:
        """
        Get confidence score trend over time.

        Returns list of {timestamp, confidence, was_correct} dicts.
        """
        # Placeholder - would query prediction history in real implementation
        return []

    def reset_calibration(self, user_id: Optional[str] = None) -> None:
        """Reset calibration data."""
        if user_id:
            if user_id in self._user_metrics:
                del self._user_metrics[user_id]
        else:
            self._calibration_buckets.clear()
            self._initialize_calibration_buckets()
            self._user_metrics.clear()

    def cleanup_expired_trackers(self, max_age_hours: float = 720.0) -> int:
        """Remove evidence trackers older than max_age_hours."""
        cutoff = time.time() - (max_age_hours * 3600)
        to_remove = []
        for pred_id, tracker in self._evidence_trackers.items():
            if tracker.last_updated < cutoff:
                to_remove.append(pred_id)

        for pred_id in to_remove:
            del self._evidence_trackers[pred_id]

        return len(to_remove)

    def get_stats(self) -> Dict[str, Any]:
        """Get summary statistics."""
        return {
            "active_trackers": len(self._evidence_trackers),
            "calibration_buckets": len(self._calibration_buckets),
            "users_tracked": len(self._user_metrics),
            "overall_calibration_error": self.get_overall_calibration_error(),
        }