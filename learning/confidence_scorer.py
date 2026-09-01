"""
Learning Module — Confidence Scorer.

Multi-factor confidence scoring for knowledge facts.
Factors:
  1. Source reliability (explicit feedback > implicit > inferred)
  2. Corroboration count (multiple confirmations increase confidence)
  3. Temporal decay (older facts lose confidence without reinforcement)
  4. Contradiction penalty (contradicted facts lose confidence)
  5. Consistency with existing knowledge (consistency boosts confidence)
  6. User confirmation boost (user-confirmed facts gain confidence)
"""

from __future__ import annotations

import logging
import math
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from learning.interfaces import (
    Confidence,
    KnowledgeNode,
    KnowledgeType,
    LearningSource,
    LearnedFact,
)

logger = logging.getLogger("nyra.learning.confidence_scorer")


# ============================================================
# Source reliability weights
# ============================================================

_SOURCE_RELIABILITY: Dict[LearningSource, float] = {
    LearningSource.EXPLICIT_FEEDBACK: 1.0,
    LearningSource.IMPLICIT_OBSERVATION: 0.7,
    LearningSource.MEMORY_CONSOLIDATION: 0.5,
    LearningSource.PATTERN_DETECTION: 0.6,
    LearningSource.TOOL_USAGE: 0.8,
    LearningSource.CONVERSATION_ANALYSIS: 0.6,
}


@dataclass
class ConfidenceFactors:
    """Detailed breakdown of confidence scoring factors."""
    source_reliability: float = 0.0
    corroboration_count: int = 0
    corroboration_bonus: float = 0.0
    temporal_decay: float = 1.0
    contradiction_penalty: float = 0.0
    consistency_bonus: float = 0.0
    confirmation_boost: float = 0.0
    final_score: float = 0.0
    final_level: Confidence = Confidence.MEDIUM


@dataclass
class ConfidenceScore:
    """Result of confidence scoring."""
    fact_id: str
    user_id: str
    score: float  # 0.0 - 1.0
    level: Confidence
    factors: ConfidenceFactors
    recommendations: List[str] = field(default_factory=list)


class ConfidenceScorer:
    """
    Multi-factor confidence scorer for knowledge facts.

    Computes confidence based on source reliability, corroboration,
    temporal decay, contradictions, consistency, and user confirmations.
    """

    # Tuning parameters
    HALF_LIFE_DAYS: float = 90.0
    CORROBORATION_BONUS_PER_CONFIRM: float = 0.05
    MAX_CORROBORATION_BONUS: float = 0.25
    CONTRADICTION_PENALTY: float = 0.2
    CONSISTENCY_BONUS: float = 0.1
    CONFIRMATION_BOOST: float = 0.15

    # Thresholds for Confidence levels
    VERY_HIGH_THRESHOLD: float = 0.85
    HIGH_THRESHOLD: float = 0.65
    MEDIUM_THRESHOLD: float = 0.4
    LOW_THRESHOLD: float = 0.2

    def __init__(self, embedding_service: Optional[Any] = None) -> None:
        self._embedding_service = embedding_service

    def score_fact(
        self,
        fact: LearnedFact,
        existing_nodes: Optional[List[KnowledgeNode]] = None,
        corroboration_count: int = 0,
        contradiction_count: int = 0,
        user_confirmed: bool = False,
    ) -> ConfidenceScore:
        """
        Score confidence for a fact.

        Args:
            fact: The fact to score.
            existing_nodes: Existing knowledge to check consistency.
            corroboration_count: Number of corroborating sources.
            contradiction_count: Number of contradicting facts.
            user_confirmed: Whether the user explicitly confirmed this fact.

        Returns:
            ConfidenceScore with detailed factors.
        """
        factors = ConfidenceFactors()

        # Factor 1: Source reliability
        factors.source_reliability = _SOURCE_RELIABILITY.get(fact.source, 0.5)

        # Factor 2: Corroboration
        factors.corroboration_count = corroboration_count
        factors.corroboration_bonus = min(
            self.MAX_CORROBORATION_BONUS,
            corroboration_count * self.CORROBORATION_BONUS_PER_CONFIRM,
        )

        # Factor 3: Temporal decay
        factors.temporal_decay = self._compute_temporal_decay(fact.created_at)

        # Factor 4: Contradiction penalty
        factors.contradiction_penalty = min(
            1.0, contradiction_count * self.CONTRADICTION_PENALTY,
        )

        # Factor 5: Consistency with existing knowledge
        if existing_nodes:
            factors.consistency_bonus = self._compute_consistency_bonus(fact, existing_nodes)
        else:
            factors.consistency_bonus = 0.0

        # Factor 6: User confirmation
        factors.confirmation_boost = self.CONFIRMATION_BOOST if user_confirmed else 0.0

        # Compute final score
        base_score = factors.source_reliability * factors.temporal_decay
        adjusted_score = (
            base_score
            + factors.corroboration_bonus
            + factors.consistency_bonus
            + factors.confirmation_boost
            - factors.contradiction_penalty
        )
        factors.final_score = max(0.0, min(1.0, adjusted_score))

        # Determine level
        factors.final_level = self._score_to_level(factors.final_score)

        # Generate recommendations
        recommendations = self._generate_recommendations(factors, contradiction_count)

        return ConfidenceScore(
            fact_id=fact.id,
            user_id=fact.user_id,
            score=factors.final_score,
            level=factors.final_level,
            factors=factors,
            recommendations=recommendations,
        )

    def score_node(
        self,
        node: KnowledgeNode,
        corroboration_count: int = 0,
        contradiction_count: int = 0,
        user_confirmed: bool = False,
        existing_nodes: Optional[List[KnowledgeNode]] = None,
    ) -> ConfidenceScore:
        """
        Score confidence for an existing knowledge node.
        Updates the node's confidence in-place.
        """
        # Build a pseudo-fact for scoring
        pseudo_fact = LearnedFact(
            id=node.id,
            user_id=node.user_id,
            fact=f"{node.subject} {node.predicate} {node.obj}",
            knowledge_type=node.knowledge_type,
            confidence=node.confidence,
            source=node.source,
            validated=node.access_count > 0,
            created_at=node.created_at,
        )

        score = self.score_fact(
            pseudo_fact,
            existing_nodes=existing_nodes,
            corroboration_count=corroboration_count,
            contradiction_count=contradiction_count,
            user_confirmed=user_confirmed,
        )

        # Update node confidence
        node.confidence = score.level

        return score

    def score_batch(
        self,
        facts: List[LearnedFact],
        existing_nodes: Optional[List[KnowledgeNode]] = None,
        corroboration_counts: Optional[Dict[str, int]] = None,
        contradiction_counts: Optional[Dict[str, int]] = None,
        confirmed_ids: Optional[set] = None,
    ) -> List[ConfidenceScore]:
        """Score multiple facts at once."""
        corroboration_counts = corroboration_counts or {}
        contradiction_counts = contradiction_counts or {}
        confirmed_ids = confirmed_ids or set()

        return [
            self.score_fact(
                fact,
                existing_nodes=existing_nodes,
                corroboration_count=corroboration_counts.get(fact.id, 0),
                contradiction_count=contradiction_counts.get(fact.id, 0),
                user_confirmed=fact.id in confirmed_ids,
            )
            for fact in facts
        ]

    # ----------------------------------------------------------
    # Internal methods
    # ----------------------------------------------------------

    def _compute_temporal_decay(self, created_at: datetime) -> float:
        """Compute temporal decay factor using exponential decay."""
        now = datetime.now(timezone.utc)
        age_days = (now - created_at).total_seconds() / 86400.0
        # Exponential decay with configurable half-life
        return math.exp(-0.693 * age_days / self.HALF_LIFE_DAYS)

    def _compute_consistency_bonus(
        self, fact: LearnedFact, existing_nodes: List[KnowledgeNode],
    ) -> float:
        """Compute bonus for consistency with existing knowledge."""
        if not existing_nodes:
            return 0.0

        consistent_count = 0
        total_related = 0

        fact_words = set(fact.fact.lower().split())

        for node in existing_nodes:
            if not node.is_active:
                continue
            node_text = f"{node.subject} {node.predicate} {node.obj}".lower()
            node_words = set(node_text.split())

            # Check if they share meaningful words
            overlap = fact_words & node_words
            if len(overlap) >= 2:
                total_related += 1
                # Check if they're consistent (not contradicting)
                if not self._are_contradictory(fact.fact.lower(), node_text):
                    consistent_count += 1

        if total_related == 0:
            return 0.0

        consistency_ratio = consistent_count / total_related
        return consistency_ratio * self.CONSISTENCY_BONUS

    def _are_contradictory(self, text1: str, text2: str) -> bool:
        """Quick check if two texts are contradictory."""
        negation_pairs = [
            ("is", "is not"), ("has", "has no"), ("can", "cannot"),
            ("will", "will not"), ("was", "was not"),
        ]
        for pos, neg in negation_pairs:
            if (pos in text1 and neg in text2) or (neg in text1 and pos in text2):
                return True
        return False

    def _score_to_level(self, score: float) -> Confidence:
        """Convert a numeric score to a Confidence level."""
        if score >= self.VERY_HIGH_THRESHOLD:
            return Confidence.VERY_HIGH
        elif score >= self.HIGH_THRESHOLD:
            return Confidence.HIGH
        elif score >= self.MEDIUM_THRESHOLD:
            return Confidence.MEDIUM
        else:
            return Confidence.LOW

    def _generate_recommendations(
        self, factors: ConfidenceFactors, contradiction_count: int,
    ) -> List[str]:
        """Generate actionable recommendations based on scoring factors."""
        recs = []

        if factors.source_reliability < 0.6:
            recs.append("Source reliability is low; consider verifying through explicit confirmation.")

        if factors.corroboration_count == 0:
            recs.append("No corroborating sources; seek additional confirmation.")

        if factors.temporal_decay < 0.5:
            recs.append("Fact is aging; re-confirm with user to maintain confidence.")

        if contradiction_count > 0:
            recs.append(f"{contradiction_count} contradiction(s) found; resolve before using.")

        if factors.confirmation_boost == 0:
            recs.append("User has not confirmed this fact; ask for confirmation.")

        if factors.final_score < self.MEDIUM_THRESHOLD:
            recs.append("Overall confidence is low; consider treating as provisional.")

        return recs
