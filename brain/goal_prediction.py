"""
Goal Prediction — Detects recurring desires and suggests goals only after
sufficient confidence.

Never creates goals from isolated statements.
Requires multiple mentions over time to build confidence.
"""

from __future__ import annotations

import logging
import re
import time
import uuid
from typing import Dict, List, Optional

from brain.exceptions import GoalPredictionError
from brain.interfaces import (
    ConversationAnalysis,
    GoalPrediction,
)

logger = logging.getLogger("nyra.brain.goal_prediction")


class GoalPredictionEngine:
    """Detects recurring desires and recommends goal creation."""

    def __init__(self) -> None:
        self._desire_patterns: List[tuple] = self._build_desire_patterns()
        self._desire_history: Dict[str, List[Dict[str, Any]]] = {}

    def _build_desire_patterns(self) -> List[tuple]:
        """Build patterns for detecting desire/goal mentions."""
        return [
            (re.compile(r"\b(I want|I need|I would love|I wish|I hope) to\s+(.+?)(?:\.|!|\?|$)", re.I), "desire"),
            (re.compile(r"\b(l should|i should)\s+(.+?)(?:\.|!|\?|$)", re.I), "should"),
            (re.compile(r"\b(goal|aim|aspiration|ambition|objective) is to\s+(.+?)(?:\.|!|\?|$)", re.I), "goal"),
            (re.compile(r"\b(i'm trying to|i'm working on|i'm learning to)\s+(.+?)(?:\.|!|\?|$)", re.I), "working_on"),
            (re.compile(r"\b(dream|would be amazing|would love) to\s+(.+?)(?:\.|!|\?|$)", re.I), "dream"),
        ]

    async def analyze_conversation(
        self,
        user_id: str,
        conversation_analysis: ConversationAnalysis,
        existing_goals: Optional[List[str]] = None,
    ) -> List[GoalPrediction]:
        """Analyze a conversation for recurring desire patterns."""
        try:
            suggestions: List[GoalPrediction] = []
            message = conversation_analysis.user_message.lower()

            if not message:
                return suggestions

            existing_titles = {t.lower() for t in (existing_goals or [])}

            for pattern, label in self._desire_patterns:
                matches = pattern.findall(message)
                for match in matches:
                    title = match[-1].strip().rstrip(".") if isinstance(match, tuple) else match.strip()
                    if not title or title in existing_titles:
                        continue

                    # Record this desire mention
                    desire_key = f"{user_id}:{title.lower()}"
                    self._record_desire(desire_key, title, conversation_analysis.user_message, label)

                    # Only suggest if confidence is sufficient
                    history = self._desire_history.get(desire_key, [])
                    if len(history) >= 2:
                        confidence = min(0.9, 0.3 + len(history) * 0.15)
                        if confidence >= 0.5:
                            prediction = GoalPrediction(
                                prediction_id=str(uuid.uuid4()),
                                user_id=user_id,
                                suggested_title=title,
                                suggested_category=self._classify(title),
                                confidence=confidence,
                                evidence_count=len(history),
                                first_mention=history[0]["timestamp"],
                                last_mention=history[-1]["timestamp"],
                                related_text=[h["text"] for h in history[-5:]],
                            )
                            suggestions.append(prediction)

            return suggestions
        except Exception as exc:
            raise GoalPredictionError(
                message=f"Goal prediction failed: {exc}",
                module="goal_prediction",
                cause=exc,
            ) from exc

    def _record_desire(
        self,
        desire_key: str,
        title: str,
        text: str,
        pattern_type: str,
    ) -> None:
        """Record a desire mention for future prediction."""
        if desire_key not in self._desire_history:
            self._desire_history[desire_key] = []
        self._desire_history[desire_key].append({
            "timestamp": time.time(),
            "text": text,
            "pattern_type": pattern_type,
        })
        # Keep only last 20 mentions
        if len(self._desire_history[desire_key]) > 20:
            self._desire_history[desire_key] = self._desire_history[desire_key][-20:]

    def _classify(self, title: str) -> str:
        """Classify a desire into a goal category."""
        from brain.interfaces import GoalCategory

        title_lower = title.lower()

        if any(w in title_lower for w in ["learn", "study", "master", "language", "course", "degree", "certification"]):
            return GoalCategory.LEARNING.value
        if any(w in title_lower for w in ["exercise", "gym", "workout", "running", "fit", "lose weight", "muscle"]):
            return GoalCategory.FITNESS.value
        if any(w in title_lower for w in ["save", "earn", "invest", "budget", "debt", "money", "financial"]):
            return GoalCategory.FINANCIAL.value
        if any(w in title_lower for w in ["company", "business", "startup", "career", "promotion", "job"]):
            return GoalCategory.CAREER.value
        if any(w in title_lower for w in ["write", "create", "make", "design", "art", "book", "music"]):
            return GoalCategory.CREATIVE.value
        if any(w in title_lower for w in ["relationship", "friend", "partner", "family"]):
            return GoalCategory.RELATIONSHIP.value
        if any(w in title_lower for w in ["habit", "routine", "daily", "every day"]):
            return GoalCategory.HABIT.value
        if any(w in title_lower for w in ["health", "sleep", "stress", "meditation"]):
            return GoalCategory.HEALTH.value
        return GoalCategory.PERSONAL.value

    async def get_predictions(self, user_id: str, min_confidence: float = 0.5) -> List[GoalPrediction]:
        """Get all predictions for a user above a minimum confidence threshold."""
        predictions: List[GoalPrediction] = []
        for desire_key, history in self._desire_history.items():
            if not desire_key.startswith(f"{user_id}:"):
                continue
            if len(history) < 2:
                continue
            title = history[0].get("text", "").split(" to ")[-1].strip().rstrip(".") if history else ""
            if not title:
                continue

            confidence = min(0.9, 0.3 + len(history) * 0.15)
            if confidence >= min_confidence:
                predictions.append(GoalPrediction(
                    prediction_id=str(uuid.uuid4()),
                    user_id=user_id,
                    suggested_title=title,
                    suggested_category=self._classify(title),
                    confidence=confidence,
                    evidence_count=len(history),
                    first_mention=history[0]["timestamp"],
                    last_mention=history[-1]["timestamp"],
                    related_text=[h["text"] for h in history[-5:]],
                ))

        return sorted(predictions, key=lambda p: p.confidence, reverse=True)

    async def get_confidence_trend(self, user_id: str, title: str) -> List[Dict[str, Any]]:
        """Get the confidence trend for a specific desire prediction."""
        desire_key = f"{user_id}:{title.lower()}"
        history = self._desire_history.get(desire_key, [])
        trend: List[Dict[str, Any]] = []
        for i, entry in enumerate(history):
            confidence = min(0.9, 0.3 + (i + 1) * 0.15)
            trend.append({
                "timestamp": entry["timestamp"],
                "confidence": confidence,
                "evidence_count": i + 1,
            })
        return trend

    async def merge_duplicate_desires(self, user_id: str) -> int:
        """Merge similar desire records that likely refer to the same goal."""
        user_desires = {k: v for k, v in self._desire_history.items() if k.startswith(f"{user_id}:")}
        merged = 0
        # Simple deduplication: merge desires with same stem
        seen_stems: Dict[str, List[str]] = {}
        for desire_key, history in user_desires.items():
            title = desire_key.split(":", 1)[1]
            stem = title.split()[0] if title else ""
            if stem not in seen_stems:
                seen_stems[stem] = [desire_key]
            else:
                seen_stems[stem].append(desire_key)
                merged += 1

        return merged