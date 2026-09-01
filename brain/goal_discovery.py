"""
Goal Discovery — Intelligently suggests creating goals from conversation aspirations.

When conversations reveal aspirations like:
  "I want to learn Japanese."
  "I'd love to build a company."
  "I need to exercise more."

Never interrupts naturally flowing conversations.
"""

from __future__ import annotations

import logging
import re
import time
import uuid
from typing import List, Optional

from brain.exceptions import GoalDiscoveryError
from brain.interfaces import (
    ConversationAnalysis,
    Goal,
    GoalCategory,
    GoalPrediction,
    GoalStatus,
)

logger = logging.getLogger("nyra.brain.goal_discovery")


class GoalDiscovery:
    """Discovers goal suggestions from conversation content."""

    def __init__(self) -> None:
        self._aspiration_patterns = self._build_patterns()
        self._predictions: dict = {}

    def _build_patterns(self) -> List[tuple]:
        """Build patterns for detecting aspiration/goal mentions."""
        return [
            (
                re.compile(r"\bI (want|need|would love|wish|hope) to\s+(.+)", re.I),
                "aspiration",
            ),
            (
                re.compile(r"\bI (want|need|would love|wish|hope) to (learn|study|master)\s+(.+)", re.I),
                "learning",
            ),
            (
                re.compile(r"\bI (want|need|would love|wish|hope) to (build|create|start|launch)\s+(.+)", re.I),
                "project",
            ),
            (
                re.compile(r"\bI (want|need|would love|wish|hope) to (lose|gain|improve)\s+(.+)", re.I),
                "health",
            ),
            (
                re.compile(r"\b(launch|build|start) (a|an|my)?\s*(company|business|startup|app)", re.I),
                "career",
            ),
            (
                re.compile(r"\b(exercise|workout|gym|running|jogging)\s*(more|regularly|daily|again)", re.I),
                "fitness",
            ),
            (
                re.compile(r"\b(save|earn|invest|budget|pay off|debt)\s*(money|more)", re.I),
                "financial",
            ),
            (
                re.compile(r"\b(want|need) to (read|write|create|make)\s+(.+)", re.I),
                "creative",
            ),
        ]

    async def discover_goals(
        self,
        user_id: str,
        conversation_analysis: ConversationAnalysis,
        existing_goals: Optional[List[Goal]] = None,
    ) -> List[GoalPrediction]:
        """Discover potential goal suggestions from a conversation."""
        try:
            suggestions: List[GoalPrediction] = []
            message = conversation_analysis.user_message.lower()

            if not message:
                return suggestions

            existing_titles = set()
            if existing_goals:
                existing_titles = {g.title.lower() for g in existing_goals}

            for pattern, label in self._aspiration_patterns:
                matches = pattern.findall(message)
                for match in matches:
                    title = match[-1] if isinstance(match, tuple) else match
                    title = title.strip().rstrip(".")

                    if not title or title in existing_titles:
                        continue

                    category = self._classify_category(title, label)
                    prediction = await self._record_prediction(
                        user_id, title, category, conversation_analysis.user_message
                    )
                    if prediction and prediction.confidence >= 0.5:
                        suggestions.append(prediction)

            return suggestions
        except Exception as exc:
            raise GoalDiscoveryError(
                message=f"Goal discovery failed: {exc}",
                module="goal_discovery",
                cause=exc,
            ) from exc

    def _classify_category(self, title: str, label: str) -> str:
        """Classify a goal into a category."""
        title_lower = title.lower()

        if label == "learning" or any(w in title_lower for w in ["learn", "study", "master", "language", "course"]):
            return GoalCategory.LEARNING.value
        if label == "fitness" or any(w in title_lower for w in ["exercise", "gym", "workout", "running", "lose weight"]):
            return GoalCategory.FITNESS.value
        if label == "health" or any(w in title_lower for w in ["health", "weight", "sleep", "stress"]):
            return GoalCategory.HEALTH.value
        if label == "financial" or any(w in title_lower for w in ["money", "save", "earn", "invest", "debt"]):
            return GoalCategory.FINANCIAL.value
        if label == "project" or label == "career" or any(w in title_lower for w in ["company", "business", "startup", "career", "promotion"]):
            return GoalCategory.CAREER.value
        if label == "creative" or any(w in title_lower for w in ["write", "create", "make", "design", "art"]):
            return GoalCategory.CREATIVE.value
        if any(w in title_lower for w in ["relationship", "friend", "partner", "date"]):
            return GoalCategory.RELATIONSHIP.value
        if any(w in title_lower for w in ["habit", "routine", "daily"]):
            return GoalCategory.HABIT.value
        return GoalCategory.PERSONAL.value

    async def _record_prediction(
        self,
        user_id: str,
        title: str,
        category: str,
        original_text: str,
    ) -> Optional[GoalPrediction]:
        """Record a goal prediction, incrementing confidence for repeated mentions."""
        prediction_key = f"{user_id}:{title.lower()}"
        existing = self._predictions.get(prediction_key)

        if existing:
            existing.evidence_count += 1
            existing.last_mention = time.time()
            existing.related_text.append(original_text)
            existing.confidence = min(1.0, existing.confidence + 0.15)
        else:
            existing = GoalPrediction(
                prediction_id=str(uuid.uuid4()),
                user_id=user_id,
                suggested_title=title,
                suggested_category=category,
                confidence=0.5,
                evidence_count=1,
                first_mention=time.time(),
                last_mention=time.time(),
                related_text=[original_text],
            )
            self._predictions[prediction_key] = existing

        if existing.evidence_count >= 1:
            return existing
        return None

    async def create_goal_from_prediction(self, prediction: GoalPrediction) -> Goal:
        """Create a concrete Goal from a prediction with sufficient confidence."""
        goal = Goal(
            goal_id=str(uuid.uuid4()),
            user_id=prediction.user_id,
            title=prediction.suggested_title,
            description=f"Suggested goal: {prediction.suggested_title}",
            category=prediction.suggested_category,
            priority=3,
            status=GoalStatus.ACTIVE.value,
            estimated_duration_days=30,
            difficulty=0.5,
            progress_percentage=0.0,
            confidence_score=prediction.confidence,
            last_interaction=time.time(),
            created_at=time.time(),
        )
        return goal

    async def get_suggestions(
        self, user_id: str, min_confidence: float = 0.5
    ) -> List[GoalPrediction]:
        """Get all goal suggestions for a user above a minimum confidence threshold."""
        user_predictions = [
            p for p in self._predictions.values()
            if p.user_id == user_id and p.confidence >= min_confidence
        ]
        return sorted(user_predictions, key=lambda p: p.confidence, reverse=True)

    async def clear_suggestions(self, user_id: str) -> None:
        """Clear all predictions for a user."""
        keys_to_remove = [k for k, v in self._predictions.items() if v.user_id == user_id]
        for k in keys_to_remove:
            del self._predictions[k]

    async def should_suggest_goal(
        self,
        user_id: str,
        conversation_analysis: ConversationAnalysis,
        existing_goals: Optional[List[Goal]] = None,
    ) -> bool:
        """Determine if now is an appropriate time to suggest a goal."""
        message = conversation_analysis.user_message.lower() if conversation_analysis.user_message else ""

        negative_emotions = ["sad", "angry", "frustrated", "upset", "crying", "stressed", "overwhelmed"]
        if any(emotion in message for emotion in negative_emotions):
            return False

        if conversation_analysis.sentiment in ("very_negative", "negative"):
            return False

        if conversation_analysis.stress_indicators:
            return False

        if conversation_analysis.intent in ("seek_comfort", "emotional_vent"):
            return False

        if existing_goals:
            active_count = sum(
                1 for g in existing_goals
                if g.status in ("active", "in_progress")
            )
            if active_count >= 10:
                return False

        suggestions = await self.get_suggestions(user_id, min_confidence=0.5)
        if len(suggestions) >= 5:
            return False

        return True

    async def get_discovery_summary(self, user_id: str) -> Dict[str, Any]:
        """Get a summary of all discovery activity for a user."""
        user_predictions = [
            p for p in self._predictions.values()
            if p.user_id == user_id
        ]
        return {
            "total_predictions": len(user_predictions),
            "high_confidence": sum(1 for p in user_predictions if p.confidence >= 0.7),
            "medium_confidence": sum(1 for p in user_predictions if 0.5 <= p.confidence < 0.7),
            "low_confidence": sum(1 for p in user_predictions if p.confidence < 0.5),
            "categories": list(set(p.suggested_category for p in user_predictions)),
        }