"""
Memory Intelligence Layer — Importance Scorer.

Multi-factor scoring system that evaluates memory importance
on a 0–100 scale using weighted components:

    emotion, novelty, frequency, explicit request,
    future usefulness, relationship impact, achievements,
    failures, preferences, goals.
"""

from __future__ import annotations

import logging
import time
from typing import Any, Dict, List, Optional

from memory.interfaces import (
    ImportanceLevel,
    MemoryRecord,
    ScoringFactors,
    ScoringResult,
)

logger = logging.getLogger("nyra.memory.scorer")


# ============================================================
# Weight configuration
# ============================================================

DEFAULT_WEIGHTS: Dict[str, float] = {
    "emotion": 0.15,
    "novelty": 0.12,
    "frequency": 0.10,
    "explicit_request": 0.18,
    "future_usefulness": 0.15,
    "relationship_impact": 0.12,
    "achievement": 0.08,
    "failure": 0.05,
    "preference_signal": 0.03,
    "goal_relevance": 0.02,
}

# Keyword signals for each factor
_EMOTION_WORDS = {
    "love", "hate", "happy", "sad", "angry", "excited", "scared",
    "grateful", "proud", "ashamed", "amazing", "terrible", "wonderful",
    "awful", "perfect", "miss", "cry", "laugh", "feel", "feeling",
    "emotion", "heart", "soul", "passion", "joy", "grief",
}

_ACHIEVEMENT_WORDS = {
    "achieved", "accomplished", "completed", "finished", "won",
    "succeeded", "graduated", "promoted", "hired", "launched",
    "broke through", "milestone", "first time", "finally",
}

_FAILURE_WORDS = {
    "failed", "lost", "missed", "broke", "rejected", "fired",
    "mistake", "regret", "sorry", "apologize", "ruined",
    "couldn't", "gave up", "gave up on",
}

_GOAL_WORDS = {
    "goal", "plan", "want to", "need to", "trying to",
    "working on", "aspiring", "dream", "target", "objective",
    "hoping to", "aiming to",
}

_EXPLICIT_PHRASES = {
    "remember this", "don't forget", "important", "note this",
    "save this", "keep this in mind", "mark this",
    "this matters", "write this down",
}

_PREFERENCE_SIGNALS = {
    "i love", "i hate", "i prefer", "i like", "i enjoy",
    "my favorite", "i can't stand", "i'm into", "i'm a fan",
    "always", "never", "i always", "i never",
}


class MemoryScorer:
    """
    Multi-factor importance scorer for memories.

    Each factor is scored 0.0–1.0, then combined using configurable
    weights into a final 0–100 importance score.
    """

    def __init__(self, weights: Optional[Dict[str, float]] = None) -> None:
        self._weights = weights or DEFAULT_WEIGHTS.copy()
        self._normalize_weights()

    def _normalize_weights(self) -> None:
        """Ensure weights sum to 1.0."""
        total = sum(self._weights.values())
        if total > 0:
            self._weights = {k: v / total for k, v in self._weights.items()}

    @property
    def weights(self) -> Dict[str, float]:
        return self._weights.copy()

    async def score(
        self,
        content: str,
        context: Optional[Dict[str, Any]] = None,
    ) -> ScoringResult:
        """
        Score a memory's importance.

        Args:
            content: The memory content text.
            context: Optional context dict with keys like:
                - sentiment (str): positive/negative/neutral
                - intent (str): user intent
                - existing_memories (int): count of existing memories
                - conversation_length (int): messages in conversation
                - user_emotional_intensity (float): 0.0–1.0
                - is_question (bool)
                - is_command (bool)
                - entities (list[str]): named entities
                - relationship_trust (float): 0.0–1.0
                - relationship_intimacy (float): 0.0–1.0
        """
        ctx = context or {}
        lower = content.lower()

        factors = ScoringFactors(
            emotion=self._score_emotion(ctx),
            novelty=self._score_novelty(content, ctx),
            frequency=self._score_frequency(ctx),
            explicit_request=self._score_explicit(lower),
            future_usefulness=self._score_future_usefulness(lower, ctx),
            relationship_impact=self._score_relationship(ctx),
            achievement=self._score_achievement(lower),
            failure=self._score_failure(lower),
            preference_signal=self._score_preference(lower),
            goal_relevance=self._score_goals(lower),
        )

        raw_score = sum(
            getattr(factors, factor) * weight
            for factor, weight in self._weights.items()
        )
        final_score = max(0.0, min(100.0, raw_score * 100))
        level = self._score_to_level(final_score)
        reasoning = self._build_reasoning(factors, final_score)

        return ScoringResult(
            score=final_score,
            factors=factors,
            level=level,
            reasoning=reasoning,
        )

    # ----------------------------------------------------------
    # Individual factor scorers
    # ----------------------------------------------------------

    def _score_emotion(self, ctx: Dict[str, Any]) -> float:
        """Score based on emotional content."""
        intensity = ctx.get("user_emotional_intensity", 0.0)
        sentiment = ctx.get("sentiment", "neutral")

        base = 0.0
        if sentiment in ("very_negative", "very_positive"):
            base = 0.8
        elif sentiment in ("negative", "positive"):
            base = 0.5

        return min(1.0, base * 0.5 + intensity * 0.5)

    def _score_novelty(self, content: str, ctx: Dict[str, Any]) -> float:
        """Score how novel/unique this information is."""
        existing = ctx.get("existing_memories", 0)
        if existing == 0:
            return 1.0
        if existing < 5:
            return 0.7
        if existing < 20:
            return 0.4
        return 0.2

    def _score_frequency(self, ctx: Dict[str, Any]) -> float:
        """Score based on how frequently this topic comes up."""
        conv_length = ctx.get("conversation_length", 1)
        if conv_length > 20:
            return 0.8
        if conv_length > 10:
            return 0.5
        return 0.3

    def _score_explicit(self, lower: str) -> float:
        """Score explicit requests to remember."""
        for phrase in _EXPLICIT_PHRASES:
            if phrase in lower:
                return 1.0
        return 0.0

    def _score_future_usefulness(
        self, lower: str, ctx: Dict[str, Any]
    ) -> float:
        """Score potential future usefulness."""
        score = 0.3  # baseline

        if ctx.get("is_question"):
            score += 0.3
        if ctx.get("entities"):
            score += 0.2
        if any(kw in lower for kw in _GOAL_WORDS):
            score += 0.3
        if any(kw in lower for kw in _PREFERENCE_SIGNALS):
            score += 0.2

        return min(1.0, score)

    def _score_relationship(self, ctx: Dict[str, Any]) -> float:
        """Score relationship impact."""
        trust = ctx.get("relationship_trust", 0.0)
        intimacy = ctx.get("relationship_intimacy", 0.0)
        return min(1.0, trust * 0.5 + intimacy * 0.5)

    def _score_achievement(self, lower: str) -> float:
        """Score achievement-related content."""
        for word in _ACHIEVEMENT_WORDS:
            if word in lower:
                return 0.9
        return 0.0

    def _score_failure(self, lower: str) -> float:
        """Score failure-related content."""
        for word in _FAILURE_WORDS:
            if word in lower:
                return 0.8
        return 0.0

    def _score_preference(self, lower: str) -> float:
        """Score preference signals."""
        for phrase in _PREFERENCE_SIGNALS:
            if phrase in lower:
                return 0.9
        return 0.0

    def _score_goals(self, lower: str) -> float:
        """Score goal-related content."""
        for word in _GOAL_WORDS:
            if word in lower:
                return 0.8
        return 0.0

    # ----------------------------------------------------------
    # Helpers
    # ----------------------------------------------------------

    @staticmethod
    def _score_to_level(score: float) -> ImportanceLevel:
        if score >= 80:
            return ImportanceLevel.CRITICAL
        if score >= 60:
            return ImportanceLevel.HIGH
        if score >= 40:
            return ImportanceLevel.MODERATE
        if score >= 20:
            return ImportanceLevel.LOW
        return ImportanceLevel.TRIVIAL

    @staticmethod
    def _build_reasoning(factors: ScoringFactors, score: float) -> str:
        """Build human-readable scoring reasoning."""
        active = []
        for name, value in factors.to_dict().items():
            if value > 0.5:
                active.append(f"{name}={value:.2f}")
        if not active:
            return f"Low overall importance ({score:.1f}/100)"
        return f"Score {score:.1f}/100. High factors: {', '.join(active)}"
