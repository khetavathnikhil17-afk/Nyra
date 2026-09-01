"""
Prediction Engine — Core prediction creation, tracking, and resolution.

Manages the lifecycle of predictions, from creation through evidence gathering
to final resolution. Works with the ConfidenceModel for scoring.
"""

from __future__ import annotations

import logging
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from brain.confidence_model import ConfidenceModel
from brain.exceptions import PredictionError
from brain.interfaces import (
    Prediction,
    PredictionEvidence,
    PredictionStatus,
    PredictionType,
)

logger = logging.getLogger("nyra.brain.prediction_engine")


@dataclass
class PredictionTemplate:
    """Template for creating predictions."""

    prediction_type: str = ""
    title_template: str = ""
    description_template: str = ""
    default_confidence: float = 0.5
    default_ttl_hours: float = 168.0  # 7 days
    metadata: Dict[str, Any] = field(default_factory=dict)


class PredictionEngine:
    """
    Core prediction creation, tracking, and resolution engine.

    Manages the lifecycle of predictions, from creation through evidence gathering
    to final resolution. Works with the ConfidenceModel for scoring.
    """

    def __init__(
        self,
        confidence_model: Optional[ConfidenceModel] = None,
        default_ttl_hours: float = 168.0,
        max_predictions_per_user: int = 100,
    ) -> None:
        """
        Initialize the PredictionEngine.

        Args:
            confidence_model: ConfidenceModel instance for scoring
            default_ttl_hours: Default time-to-live for predictions in hours
            max_predictions_per_user: Maximum active predictions per user
        """
        self._confidence_model = confidence_model or ConfidenceModel()
        self._default_ttl_hours = default_ttl_hours
        self._max_predictions_per_user = max_predictions_per_user
        self._predictions: Dict[str, Prediction] = {}
        self._user_predictions: Dict[str, List[str]] = {}
        self._templates: Dict[str, PredictionTemplate] = {}

        self._initialize_templates()
        logger.info(
            "PredictionEngine initialized (max_per_user=%d, ttl=%.1fh)",
            max_predictions_per_user,
            default_ttl_hours,
        )

    def _initialize_templates(self) -> None:
        """Initialize default prediction templates."""
        self._templates = {
            PredictionType.EMOTION_FORECAST.value: PredictionTemplate(
                prediction_type=PredictionType.EMOTION_FORECAST.value,
                title_template="Emotion forecast: {mood}",
                description_template="Predicted mood: {mood} with intensity {intensity}",
                default_confidence=0.6,
                default_ttl_hours=24.0,
            ),
            PredictionType.GOAL_OUTCOME.value: PredictionTemplate(
                prediction_type=PredictionType.GOAL_OUTCOME.value,
                title_template="Goal outcome: {goal_title}",
                description_template="Predicted outcome for goal: {goal_title}",
                default_confidence=0.5,
                default_ttl_hours=168.0,
            ),
            PredictionType.TOPIC_PREDICTION.value: PredictionTemplate(
                prediction_type=PredictionType.TOPIC_PREDICTION.value,
                title_template="Topic prediction: {topic}",
                description_template="User will likely discuss: {topic}",
                default_confidence=0.5,
                default_ttl_hours=72.0,
            ),
            PredictionType.BEHAVIOR_PREDICTION.value: PredictionTemplate(
                prediction_type=PredictionType.BEHAVIOR_PREDICTION.value,
                title_template="Behavior prediction: {behavior}",
                description_template="Predicted behavior: {behavior}",
                default_confidence=0.4,
                default_ttl_hours=48.0,
            ),
            PredictionType.NEED_PREDICTION.value: PredictionTemplate(
                prediction_type=PredictionType.NEED_PREDICTION.value,
                title_template="Need prediction: {need}",
                description_template="Predicted need: {need}",
                default_confidence=0.5,
                default_ttl_hours=24.0,
            ),
            PredictionType.TIMING_PREDICTION.value: PredictionTemplate(
                prediction_type=PredictionType.TIMING_PREDICTION.value,
                title_template="Timing prediction: {event}",
                description_template="Predicted timing for: {event}",
                default_confidence=0.4,
                default_ttl_hours=48.0,
            ),
            PredictionType.MOOD_PREDICTION.value: PredictionTemplate(
                prediction_type=PredictionType.MOOD_PREDICTION.value,
                title_template="Mood prediction: {mood}",
                description_template="Predicted mood state: {mood}",
                default_confidence=0.5,
                default_ttl_hours=24.0,
            ),
        }

    async def create_prediction(
        self,
        user_id: str,
        prediction_type: PredictionType,
        title: str,
        description: str,
        confidence: Optional[float] = None,
        ttl_hours: Optional[float] = None,
        evidence: Optional[List[PredictionEvidence]] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Prediction:
        """
        Create a new prediction.

        Args:
            user_id: The user identifier
            prediction_type: Type of prediction
            title: Prediction title
            description: Prediction description
            confidence: Initial confidence score (uses template default if None)
            ttl_hours: Time-to-live in hours (uses default if None)
            evidence: Initial evidence pieces
            metadata: Additional metadata

        Returns:
            Created Prediction object
        """
        try:
            # Check prediction limit
            user_preds = self._user_predictions.get(user_id, [])
            active_count = sum(
                1 for pid in user_preds
                if self._predictions.get(pid, Prediction()).status == PredictionStatus.ACTIVE.value
            )

            if active_count >= self._max_predictions_per_user:
                logger.warning(
                    "User %s has reached max predictions (%d), pruning oldest",
                    user_id,
                    self._max_predictions_per_user,
                )
                await self._prune_oldest_predictions(user_id)

            # Get template defaults
            template = self._templates.get(prediction_type.value)
            if confidence is None:
                confidence = template.default_confidence if template else 0.5
            if ttl_hours is None:
                ttl_hours = template.default_ttl_hours if template else self._default_ttl_hours

            current_time = time.time()
            prediction = Prediction(
                prediction_id=f"pred_{user_id}_{uuid.uuid4().hex[:12]}",
                user_id=user_id,
                prediction_type=prediction_type.value,
                title=title,
                description=description,
                confidence=confidence,
                probability=confidence,
                status=PredictionStatus.ACTIVE.value,
                evidence=evidence or [],
                created_at=current_time,
                expires_at=current_time + (ttl_hours * 3600),
                metadata=metadata or {},
            )

            # Track evidence
            for ev in (evidence or []):
                self._confidence_model.track_evidence(prediction.prediction_id, ev)

            # Store prediction
            self._predictions[prediction.prediction_id] = prediction
            if user_id not in self._user_predictions:
                self._user_predictions[user_id] = []
            self._user_predictions[user_id].append(prediction.prediction_id)

            logger.info(
                "Created prediction %s for user %s (type=%s, confidence=%.2f)",
                prediction.prediction_id,
                user_id,
                prediction_type.value,
                confidence,
            )

            return prediction

        except Exception as e:
            logger.error("Failed to create prediction: %s", e)
            raise PredictionError(
                f"Failed to create prediction: {e}",
                module="prediction_engine",
                cause=e,
            )

    async def get_prediction(self, prediction_id: str) -> Optional[Prediction]:
        """Get a prediction by ID."""
        return self._predictions.get(prediction_id)

    async def get_active_predictions(self, user_id: str) -> List[Prediction]:
        """Get all active predictions for a user."""
        user_pred_ids = self._user_predictions.get(user_id, [])
        active = []

        for pred_id in user_pred_ids:
            pred = self._predictions.get(pred_id)
            if pred and pred.status == PredictionStatus.ACTIVE.value:
                # Check expiration
                if self._confidence_model.check_expiration(
                    pred_id, pred.created_at, pred.expires_at
                ):
                    pred.status = PredictionStatus.EXPIRED.value
                else:
                    active.append(pred)

        return sorted(active, key=lambda p: p.confidence, reverse=True)

    async def add_evidence(
        self,
        prediction_id: str,
        evidence: PredictionEvidence,
    ) -> Optional[Prediction]:
        """Add evidence to a prediction and recalculate confidence."""
        prediction = self._predictions.get(prediction_id)
        if not prediction:
            return None

        if prediction.status != PredictionStatus.ACTIVE.value:
            logger.warning(
                "Cannot add evidence to non-active prediction %s", prediction_id
            )
            return prediction

        # Add evidence
        prediction.evidence.append(evidence)
        self._confidence_model.track_evidence(prediction_id, evidence)

        # Recalculate confidence
        new_confidence = self._confidence_model.calculate_composite_confidence(
            prediction.evidence, prediction.confidence
        )
        prediction.confidence = new_confidence
        prediction.probability = new_confidence

        logger.info(
            "Added evidence to prediction %s, new confidence: %.2f",
            prediction_id,
            new_confidence,
        )

        return prediction

    async def resolve_prediction(
        self,
        prediction_id: str,
        was_correct: bool,
        actual_outcome: Optional[str] = None,
    ) -> Optional[Prediction]:
        """
        Resolve a prediction with its outcome.

        Args:
            prediction_id: The prediction to resolve
            was_correct: Whether the prediction was correct
            actual_outcome: Optional description of actual outcome

        Returns:
            Updated Prediction or None
        """
        prediction = self._predictions.get(prediction_id)
        if not prediction:
            return None

        # Update status
        prediction.status = PredictionStatus.CONFIRMED.value if was_correct else PredictionStatus.REFUTED.value
        prediction.resolved_at = time.time()
        prediction.was_correct = was_correct

        if actual_outcome:
            prediction.metadata["actual_outcome"] = actual_outcome

        # Update calibration
        self._confidence_model.update_calibration(
            prediction.confidence, was_correct
        )

        # Update user metrics
        self._confidence_model.update_user_metrics(
            prediction.user_id, was_correct, prediction.confidence
        )

        logger.info(
            "Resolved prediction %s: %s (confidence was %.2f)",
            prediction_id,
            "correct" if was_correct else "incorrect",
            prediction.confidence,
        )

        return prediction

    async def get_expired_predictions(self, user_id: str) -> List[Prediction]:
        """Get all expired predictions for a user."""
        user_pred_ids = self._user_predictions.get(user_id, [])
        expired = []

        for pred_id in user_pred_ids:
            pred = self._predictions.get(pred_id)
            if pred and pred.status == PredictionStatus.ACTIVE.value:
                if self._confidence_model.check_expiration(
                    pred_id, pred.created_at, pred.expires_at
                ):
                    pred.status = PredictionStatus.EXPIRED.value
                    expired.append(pred)

        return expired

    async def get_predictions_by_type(
        self,
        user_id: str,
        prediction_type: PredictionType,
    ) -> List[Prediction]:
        """Get predictions filtered by type."""
        user_pred_ids = self._user_predictions.get(user_id, [])
        filtered = []

        for pred_id in user_pred_ids:
            pred = self._predictions.get(pred_id)
            if pred and pred.prediction_type == prediction_type.value:
                filtered.append(pred)

        return filtered

    async def get_high_confidence_predictions(
        self,
        user_id: str,
        min_confidence: float = 0.7,
    ) -> List[Prediction]:
        """Get predictions with confidence above threshold."""
        active = await self.get_active_predictions(user_id)
        return [p for p in active if p.confidence >= min_confidence]

    async def update_prediction_metadata(
        self,
        prediction_id: str,
        metadata: Dict[str, Any],
    ) -> Optional[Prediction]:
        """Update prediction metadata."""
        prediction = self._predictions.get(prediction_id)
        if not prediction:
            return None

        prediction.metadata.update(metadata)
        return prediction

    async def _prune_oldest_predictions(
        self,
        user_id: str,
        count: int = 10,
    ) -> int:
        """Prune oldest predictions for a user."""
        user_pred_ids = self._user_predictions.get(user_id, [])
        predictions = []

        for pred_id in user_pred_ids:
            pred = self._predictions.get(pred_id)
            if pred:
                predictions.append(pred)

        # Sort by creation time (oldest first)
        predictions.sort(key=lambda p: p.created_at)

        pruned = 0
        for pred in predictions[:count]:
            if pred.status == PredictionStatus.ACTIVE.value:
                pred.status = PredictionStatus.ARCHIVED.value
                pruned += 1

        return pruned

    async def cleanup_expired(self) -> int:
        """Cleanup all expired predictions across all users."""
        cleaned = 0
        for pred_id, pred in list(self._predictions.items()):
            if pred.status == PredictionStatus.ACTIVE.value:
                if self._confidence_model.check_expiration(
                    pred_id, pred.created_at, pred.expires_at
                ):
                    pred.status = PredictionStatus.EXPIRED.value
                    cleaned += 1

        return cleaned

    async def get_user_prediction_stats(self, user_id: str) -> Dict[str, Any]:
        """Get prediction statistics for a user."""
        user_pred_ids = self._user_predictions.get(user_id, [])
        predictions = [
            self._predictions[pid]
            for pid in user_pred_ids
            if pid in self._predictions
        ]

        active = [p for p in predictions if p.status == PredictionStatus.ACTIVE.value]
        confirmed = [p for p in predictions if p.status == PredictionStatus.CONFIRMED.value]
        refuted = [p for p in predictions if p.status == PredictionStatus.REFUTED.value]
        expired = [p for p in predictions if p.status == PredictionStatus.EXPIRED.value]

        return {
            "user_id": user_id,
            "total_predictions": len(predictions),
            "active": len(active),
            "confirmed": len(confirmed),
            "refuted": len(refuted),
            "expired": len(expired),
            "average_confidence": (
                sum(p.confidence for p in predictions) / len(predictions)
                if predictions
                else 0.0
            ),
            "accuracy": (
                len(confirmed) / (len(confirmed) + len(refuted))
                if (len(confirmed) + len(refuted)) > 0
                else 0.0
            ),
        }

    def get_stats(self) -> Dict[str, Any]:
        """Get global prediction engine statistics."""
        return {
            "total_predictions": len(self._predictions),
            "users_tracked": len(self._user_predictions),
            "templates": len(self._templates),
            "max_per_user": self._max_predictions_per_user,
            "default_ttl_hours": self._default_ttl_hours,
        }