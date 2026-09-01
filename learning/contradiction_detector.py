"""
Learning Module — Contradiction Detector.

Semantic contradiction detection using token overlap, negation patterns,
and temporal analysis. Detects:
- Direct contradictions (negation pairs)
- Semantic contradictions (paraphrased opposites)
- Temporal contradictions (conflicting timelines)
- Preference contradictions (opposite preferences)
- Factual contradictions (conflicting attributes)

Uses embedding-based similarity when available, falls back to
enhanced keyword matching.
"""

from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set, Tuple

from learning.interfaces import (
    Confidence,
    ContradictionInfo,
    ContradictionResolution,
    KnowledgeNode,
    KnowledgeType,
    LearnedFact,
)

logger = logging.getLogger("nyra.learning.contradiction_detector")


# ============================================================
# Negation and opposition patterns
# ============================================================

_NEGATION_PAIRS: List[Tuple[str, str]] = [
    ("is", "is not"), ("is", "isn't"),
    ("has", "has no"), ("has", "hasn't"),
    ("can", "cannot"), ("can", "can't"),
    ("will", "will not"), ("will", "won't"),
    ("was", "was not"), ("was", "wasn't"),
    ("were", "were not"), ("were", "weren't"),
    ("do", "do not"), ("do", "don't"),
    ("does", "does not"), ("does", "doesn't"),
    ("did", "did not"), ("did", "didn't"),
    ("would", "would not"), ("would", "wouldn't"),
    ("could", "could not"), ("could", "couldn't"),
    ("should", "should not"), ("should", "shouldn't"),
    ("may", "may not"), ("might", "might not"),
    ("always", "never"),
    ("all", "none"),
    ("every", "no"),
    ("someone", "no one"),
    ("something", "nothing"),
    ("somewhere", "nowhere"),
]

_OPPOSITE_PAIRS: List[Tuple[str, str]] = [
    ("likes", "dislikes"), ("loves", "hates"),
    ("enjoys", "dislikes"), ("prefers", "dislikes"),
    ("loves", "despises"), ("enjoys", "hates"),
    ("likes", "hates"), ("loves", "dislikes"),
    ("prefers", "prefers not"), ("enjoys", "avoids"),
    ("happy", "sad"), ("excited", "bored"),
    ("love", "hate"), ("like", "dislike"),
    ("enjoy", "despise"), ("prefer", "avoid"),
    ("good", "bad"), ("great", "terrible"),
    ("amazing", "awful"), ("wonderful", "horrible"),
    ("excellent", "poor"), ("best", "worst"),
    ("tall", "short"), ("big", "small"),
    ("fast", "slow"), ("hot", "cold"),
    ("old", "new"), ("young", "old"),
    ("rich", "poor"), ("strong", "weak"),
    ("dark", "light"), ("hard", "soft"),
]

# Semantic opposite groups (words that convey opposite meaning)
_SEMANTIC_OPPOSITES: Dict[str, Set[str]] = {
    "vegetarian": {"meat", "beef", "pork", "chicken", "steak", "bacon"},
    "vegan": {"meat", "dairy", "cheese", "milk", "eggs", "honey"},
    "carnivore": {"vegetarian", "vegan", "plant-based"},
    "omnivore": set(),
    "introvert": {"extrovert", "outgoing", "social"},
    "extrovert": {"introvert", "shy", "reserved"},
    "optimist": {"pessimist", "cynic"},
    "pessimist": {"optimist"},
    "morning_person": {"night_owl", "late_sleeper"},
    "night_owl": {"morning_person", "early_bird"},
}


# ============================================================
# Contradiction Detection Result
# ============================================================


@dataclass
class ContradictionResult:
    """Result of contradiction detection."""
    is_contradictory: bool
    contradiction_type: str  # "direct", "semantic", "temporal", "preference", "factual"
    confidence: float  # 0.0-1.0, how confident we are in the contradiction
    evidence: List[str]  # Evidence for the contradiction
    existing_fact_id: str
    new_fact_id: str
    existing_fact: str
    new_fact: str
    suggested_resolution: ContradictionResolution
    metadata: Dict[str, Any] = field(default_factory=dict)


# ============================================================
# Contradiction Detector
# ============================================================


class ContradictionDetector:
    """
    Semantic contradiction detection for knowledge facts.

    Uses multiple detection strategies:
    1. Direct negation pattern matching
    2. Semantic opposition detection
    3. Temporal contradiction detection
    4. Attribute conflict detection
    5. Embedding-based semantic similarity (when available)
    """

    # Similarity threshold for semantic contradiction
    SEMANTIC_SIMILARITY_THRESHOLD: float = 0.7
    # Minimum confidence for a contradiction
    MIN_CONTRADICTION_CONFIDENCE: float = 0.5

    def __init__(self, embedding_service: Optional[Any] = None) -> None:
        self._embedding_service = embedding_service

    async def detect_contradictions(
        self,
        existing_nodes: List[KnowledgeNode],
        new_fact: LearnedFact,
    ) -> List[ContradictionResult]:
        """
        Detect contradictions between a new fact and existing knowledge.

        Args:
            existing_nodes: Existing knowledge nodes to check against.
            new_fact: The new fact being added.

        Returns:
            List of contradiction results.
        """
        if not new_fact.fact or not new_fact.user_id:
            return []

        contradictions: List[ContradictionResult] = []
        new_text = new_fact.fact.lower().strip()

        for node in existing_nodes:
            if not node.is_active:
                continue

            node_text = f"{node.subject} {node.predicate} {node.obj}".lower().strip()
            if not node_text:
                continue

            # Only check same knowledge type
            if node.knowledge_type != new_fact.knowledge_type:
                continue

            # Check for contradictions
            result = await self._check_contradiction(
                new_text, node_text, new_fact, node,
            )
            if result and result.is_contradictory:
                contradictions.append(result)

        return contradictions

    async def _check_contradiction(
        self,
        text1: str,
        text2: str,
        fact1: LearnedFact,
        node1: KnowledgeNode,
    ) -> Optional[ContradictionResult]:
        """Check if two texts contradict each other."""
        # Strategy 1: Direct negation
        result = self._check_direct_negation(text1, text2, fact1, node1)
        if result and result.is_contradictory:
            return result

        # Strategy 2: Semantic opposition
        result = self._check_semantic_opposition(text1, text2, fact1, node1)
        if result and result.is_contradictory:
            return result

        # Strategy 3: Attribute conflict
        result = self._check_attribute_conflict(text1, text2, fact1, node1)
        if result and result.is_contradictory:
            return result

        # Strategy 4: Temporal contradiction
        result = self._check_temporal_contradiction(text1, text2, fact1, node1)
        if result and result.is_contradictory:
            return result

        # Strategy 5: Embedding-based semantic contradiction
        if self._embedding_service is not None:
            result = await self._check_semantic_contradiction(
                text1, text2, fact1, node1,
            )
            if result and result.is_contradictory:
                return result

        return None

    # ----------------------------------------------------------
    # Strategy 1: Direct negation
    # ----------------------------------------------------------

    def _check_direct_negation(
        self,
        text1: str,
        text2: str,
        fact1: LearnedFact,
        node1: KnowledgeNode,
    ) -> Optional[ContradictionResult]:
        """Check for direct negation patterns."""
        for pos, neg in _NEGATION_PAIRS:
            # Check both directions
            if self._has_negation_pattern(text1, text2, pos, neg):
                return ContradictionResult(
                    is_contradictory=True,
                    contradiction_type="direct",
                    confidence=0.9,
                    evidence=[f"Negation pattern: '{pos}' vs '{neg}'"],
                    existing_fact_id=node1.id,
                    new_fact_id=fact1.id,
                    existing_fact=text2,
                    new_fact=text1,
                    suggested_resolution=self._suggest_resolution(fact1, node1),
                )

        return None

    def _has_negation_pattern(self, text1: str, text2: str, pos: str, neg: str) -> bool:
        """Check if texts have a negation pattern."""
        # Normalize contractions
        t1 = text1.replace("'", "'").replace("n't", " not")
        t2 = text2.replace("'", "'").replace("n't", " not")

        has_pos_1 = pos in t1
        has_neg_1 = neg in t1
        has_pos_2 = pos in t2
        has_neg_2 = neg in t2

        # One has positive, other has negative
        return (has_pos_1 and has_neg_2) or (has_neg_1 and has_pos_2)

    # ----------------------------------------------------------
    # Strategy 2: Semantic opposition
    # ----------------------------------------------------------

    def _check_semantic_opposition(
        self,
        text1: str,
        text2: str,
        fact1: LearnedFact,
        node1: KnowledgeNode,
    ) -> Optional[ContradictionResult]:
        """Check for semantic opposition (opposite meanings)."""
        for pos, opp in _OPPOSITE_PAIRS:
            if self._has_opposition_pattern(text1, text2, pos, opp):
                return ContradictionResult(
                    is_contradictory=True,
                    contradiction_type="semantic",
                    confidence=0.8,
                    evidence=[f"Semantic opposition: '{pos}' vs '{opp}'"],
                    existing_fact_id=node1.id,
                    new_fact_id=fact1.id,
                    existing_fact=text2,
                    new_fact=text1,
                    suggested_resolution=self._suggest_resolution(fact1, node1),
                )

        # Check semantic opposite groups (both directions)
        for word, opposites in _SEMANTIC_OPPOSITES.items():
            # Direction 1: word in text1, opposite in text2
            if word in text1:
                for opp in opposites:
                    if opp in text2:
                        return ContradictionResult(
                            is_contradictory=True,
                            contradiction_type="semantic",
                            confidence=0.75,
                            evidence=[f"Semantic group opposition: '{word}' vs '{opp}'"],
                            existing_fact_id=node1.id,
                            new_fact_id=fact1.id,
                            existing_fact=text2,
                            new_fact=text1,
                            suggested_resolution=self._suggest_resolution(fact1, node1),
                        )
            # Direction 2: word in text2, opposite in text1
            if word in text2:
                for opp in opposites:
                    if opp in text1:
                        return ContradictionResult(
                            is_contradictory=True,
                            contradiction_type="semantic",
                            confidence=0.75,
                            evidence=[f"Semantic group opposition: '{opp}' vs '{word}'"],
                            existing_fact_id=node1.id,
                            new_fact_id=fact1.id,
                            existing_fact=text2,
                            new_fact=text1,
                            suggested_resolution=self._suggest_resolution(fact1, node1),
                        )

        return None

    def _has_opposition_pattern(self, text1: str, text2: str, pos: str, opp: str) -> bool:
        """Check if texts have an opposition pattern."""
        has_pos_1 = pos in text1
        has_opp_1 = opp in text1
        has_pos_2 = pos in text2
        has_opp_2 = opp in text2

        return (has_pos_1 and has_opp_2) or (has_opp_1 and has_pos_2)

    # ----------------------------------------------------------
    # Strategy 3: Attribute conflict
    # ----------------------------------------------------------

    def _check_attribute_conflict(
        self,
        text1: str,
        text2: str,
        fact1: LearnedFact,
        node1: KnowledgeNode,
    ) -> Optional[ContradictionResult]:
        """Check for conflicting attributes (same subject, different values)."""
        # Extract subject (first noun-like word)
        words1 = set(re.findall(r"[a-z]+", text1))
        words2 = set(re.findall(r"[a-z]+", text2))

        # Find common words (potential subjects)
        common = words1 & words2
        # Remove stop words
        stop = {"i", "a", "an", "the", "is", "are", "was", "were", "be",
                "been", "being", "have", "has", "had", "do", "does", "did",
                "will", "would", "could", "should", "may", "might", "can",
                "shall", "to", "of", "in", "for", "on", "with", "at", "by",
                "from", "as", "into", "about", "it", "its", "this", "that",
                "and", "or", "but", "not", "no", "so", "if", "my", "your",
                "our", "their", "me", "him", "her", "us", "them", "you"}
        common -= stop

        if len(common) < 1:
            return None

        # Check if they have different predicates/values
        # Simple heuristic: if they share subject but differ on key words
        unique1 = words1 - words2 - stop
        unique2 = words2 - words1 - stop

        if unique1 and unique2:
            # Check if unique words are semantic opposites
            for u1 in unique1:
                for u2 in unique2:
                    for pos, opp in _OPPOSITE_PAIRS:
                        if (u1 == pos and u2 == opp) or (u1 == opp and u2 == pos):
                            return ContradictionResult(
                                is_contradictory=True,
                                contradiction_type="factual",
                                confidence=0.7,
                                evidence=[f"Attribute conflict: '{u1}' vs '{u2}'"],
                                existing_fact_id=node1.id,
                                new_fact_id=fact1.id,
                                existing_fact=text2,
                                new_fact=text1,
                                suggested_resolution=self._suggest_resolution(fact1, node1),
                            )

        return None

    # ----------------------------------------------------------
    # Strategy 4: Temporal contradiction
    # ----------------------------------------------------------

    def _check_temporal_contradiction(
        self,
        text1: str,
        text2: str,
        fact1: LearnedFact,
        node1: KnowledgeNode,
    ) -> Optional[ContradictionResult]:
        """Check for temporal contradictions (conflicting timelines)."""
        # Look for time-related words
        time_words_past = {"was", "were", "used to", "before", "ago", "yesterday", "last"}
        time_words_present = {"is", "are", "currently", "now", "today", "always"}
        time_words_future = {"will", "going to", "plan to", "tomorrow", "next"}

        has_past_1 = any(w in text1 for w in time_words_past)
        has_present_1 = any(w in text1 for w in time_words_present)
        has_future_1 = any(w in text1 for w in time_words_future)

        has_past_2 = any(w in text2 for w in time_words_past)
        has_present_2 = any(w in text2 for w in time_words_present)
        has_future_2 = any(w in text2 for w in time_words_future)

        # Check for temporal conflicts
        # Past vs Present conflict (e.g., "I was vegetarian" vs "I am vegetarian")
        if has_past_1 and has_present_2:
            # Check if they're about the same topic
            words1 = set(re.findall(r"[a-z]+", text1))
            words2 = set(re.findall(r"[a-z]+", text2))
            stop = {"i", "a", "an", "the", "is", "are", "was", "were", "be",
                    "have", "has", "had", "do", "does", "did", "will", "would",
                    "to", "of", "in", "for", "on", "with", "at", "by", "from",
                    "as", "it", "its", "this", "that", "and", "or", "but", "not"}
            common = (words1 & words2) - stop
            if len(common) >= 2:
                return ContradictionResult(
                    is_contradictory=True,
                    contradiction_type="temporal",
                    confidence=0.6,
                    evidence=[f"Temporal conflict: past vs present statement"],
                    existing_fact_id=node1.id,
                    new_fact_id=fact1.id,
                    existing_fact=text2,
                    new_fact=text1,
                    suggested_resolution=ContradictionResolution.NEWEST_WINS,
                    metadata={"temporal": "past_vs_present"},
                )

        return None

    # ----------------------------------------------------------
    # Strategy 5: Embedding-based semantic contradiction
    # ----------------------------------------------------------

    async def _check_semantic_contradiction(
        self,
        text1: str,
        text2: str,
        fact1: LearnedFact,
        node1: KnowledgeNode,
    ) -> Optional[ContradictionResult]:
        """Check for semantic contradiction using embeddings."""
        if self._embedding_service is None:
            return None

        try:
            # Get embeddings
            emb1 = self._embedding_service.embed(text1)
            emb2 = self._embedding_service.embed(text2)

            # Compute cosine similarity
            import numpy as np
            v1 = np.array(emb1, dtype=np.float32)
            v2 = np.array(emb2, dtype=np.float32)

            norm1 = np.linalg.norm(v1)
            norm2 = np.linalg.norm(v2)
            if norm1 == 0 or norm2 == 0:
                return None

            similarity = float(np.dot(v1, v2) / (norm1 * norm2))

            # High similarity but different polarity suggests contradiction
            # Check if one has negation
            has_negation_1 = any(neg in text1 for _, neg in _NEGATION_PAIRS)
            has_negation_2 = any(neg in text2 for _, neg in _NEGATION_PAIRS)

            if similarity > self.SEMANTIC_SIMILARITY_THRESHOLD:
                if has_negation_1 != has_negation_2:
                    return ContradictionResult(
                        is_contradictory=True,
                        contradiction_type="semantic",
                        confidence=min(0.9, similarity),
                        evidence=[f"Semantic similarity {similarity:.2f} with negation difference"],
                        existing_fact_id=node1.id,
                        new_fact_id=fact1.id,
                        existing_fact=text2,
                        new_fact=text1,
                        suggested_resolution=self._suggest_resolution(fact1, node1),
                    )

        except Exception as exc:
            logger.debug("Embedding-based contradiction check failed: %s", exc)

        return None

    # ----------------------------------------------------------
    # Resolution suggestion
    # ----------------------------------------------------------

    def _suggest_resolution(
        self, fact: LearnedFact, node: KnowledgeNode,
    ) -> ContradictionResolution:
        """Suggest a resolution strategy based on the facts."""
        # Prefer user corrections
        source_val = fact.source.value if hasattr(fact.source, 'value') else str(fact.source)
        if source_val == "explicit_feedback":
            return ContradictionResolution.NEWEST_WINS

        # Compare confidence
        confidence_order = {
            Confidence.LOW: 0, Confidence.MEDIUM: 1,
            Confidence.HIGH: 2, Confidence.VERY_HIGH: 3,
        }
        fact_conf = confidence_order.get(fact.confidence, 1)
        node_conf = confidence_order.get(node.confidence, 1)

        if fact_conf > node_conf:
            return ContradictionResolution.NEWEST_WINS
        elif node_conf > fact_conf:
            return ContradictionResolution.HIGHER_CONFIDENCE
        else:
            # Same confidence, prefer newer
            return ContradictionResolution.NEWEST_WINS

    # ----------------------------------------------------------
    # Utility methods
    # ----------------------------------------------------------

    def compute_contradiction_score(
        self, text1: str, text2: str,
    ) -> float:
        """
        Compute a contradiction score between two texts.

        Returns 0.0 (no contradiction) to 1.0 (strong contradiction).
        """
        score = 0.0

        # Check negation patterns
        for pos, neg in _NEGATION_PAIRS:
            if self._has_negation_pattern(text1, text2, pos, neg):
                score += 0.4
                break

        # Check opposition patterns
        for pos, opp in _OPPOSITE_PAIRS:
            if self._has_opposition_pattern(text1, text2, pos, opp):
                score += 0.3
                break

        # Check semantic groups
        for word, opposites in _SEMANTIC_OPPOSITES.items():
            if word in text1:
                for opp in opposites:
                    if opp in text2:
                        score += 0.25
                        break

        return min(1.0, score)
