"""
Learning Module — False Memory Prevention.

Prevents hallucinated or unreliable information from being stored as facts.
Detection strategies:
  1. Source credibility check (low-credibility sources flagged)
  2. Hallucination pattern detection (vague, unverifiable claims)
  3. User confirmation gating (facts require confirmation before activation)
  4. Corroboration requirements (single-source facts treated as provisional)
  5. Temporal consistency check (conflicting timelines flagged)
  6. Specificity check (overly vague facts penalized)
"""

from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Tuple

from learning.interfaces import (
    Confidence,
    KnowledgeNode,
    KnowledgeType,
    LearningSource,
    LearnedFact,
)

logger = logging.getLogger("nyra.learning.false_memory_prevention")


# ============================================================
# Risk levels
# ============================================================


class RiskLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


# ============================================================
# Detection result
# ============================================================


@dataclass
class FalseMemoryCheck:
    """Result of a false memory check."""
    fact_id: str
    user_id: str
    risk_level: RiskLevel
    risk_score: float  # 0.0 (safe) to 1.0 (high risk)
    flags: List[str] = field(default_factory=list)
    recommendations: List[str] = field(default_factory=list)
    should_block: bool = False
    requires_confirmation: bool = False
    metadata: Dict[str, Any] = field(default_factory=dict)


# ============================================================
# Vague / hallucination patterns
# ============================================================

_VAGUE_PATTERNS: List[Tuple[str, str]] = [
    (r"\b(everyone|nobody|always|never|all|none)\s+(knows?|believes?|thinks?)\b",
     "sweeping generalization"),
    (r"\b(studies? (show|prove|suggest))\b",
     "unverifiable citation"),
    (r"\b(science (says|proves|shows))\b",
     "vague scientific claim"),
    (r"\b(it's (well )?known|obviously|clearly|undoubtedly)\b",
     "assertion without evidence"),
    (r"\b(literally|basically|essentially|fundamentally)\b",
     "vague intensifier"),
    (r"\b(many (people|experts|scientists))\b",
     "anonymous authority"),
    (r"\b(I (heard|read|saw)|someone (told|said))\b",
     "unverifiable source"),
    (r"\b(always|never|every single|not a single)\b",
     "absolute claim"),
]

_SPECIFICITY_PATTERNS: List[Tuple[str, str, float]] = [
    (r"\b\d{4}-\d{2}-\d{2}\b", "has_date", 0.2),
    (r"\b\d+(\.\d+)?\s*(%|percent|degrees?|km|miles?|kg|lbs?)\b", "has_measurement", 0.15),
    (r"\b(January|February|March|April|May|June|July|August|September|October|November|December)\b",
     "has_month", 0.1),
    (r"\b(Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)\b",
     "has_day_of_week", 0.1),
    (r"\b\d{1,2}:\d{2}\b", "has_time", 0.1),
]


# ============================================================
# False Memory Prevention
# ============================================================


class FalseMemoryPrevention:
    """
    Prevents false memories from being stored in the knowledge graph.

    Implements multiple detection strategies to identify and block
    unreliable, hallucinated, or unverifiable information.
    """

    # Tuning parameters
    RISK_THRESHOLD_BLOCK: float = 0.8
    RISK_THRESHOLD_CONFIRM: float = 0.5
    MIN_SPECIFICITY_SCORE: float = 0.2

    def __init__(self, knowledge_graph: Any = None) -> None:
        self._kg = knowledge_graph
        self._blocked_facts: Dict[str, FalseMemoryCheck] = {}
        self._pending_confirmation: Dict[str, FalseMemoryCheck] = {}

    # ----------------------------------------------------------
    # Main check method
    # ----------------------------------------------------------

    def check_fact(
        self,
        fact: LearnedFact,
        existing_nodes: Optional[List[KnowledgeNode]] = None,
    ) -> FalseMemoryCheck:
        """
        Check a fact for false memory indicators.

        Returns a FalseMemoryCheck with risk level and flags.
        """
        flags: List[str] = []
        recommendations: List[str] = []
        risk_score = 0.0

        # Strategy 1: Source credibility
        source_risk = self._check_source_credibility(fact)
        risk_score += source_risk
        if source_risk > 0.3:
            flags.append(f"low_source_credibility:{fact.source.value}")
            recommendations.append("Verify through explicit user confirmation")

        # Strategy 2: Hallucination patterns
        hallucination_risk, hallucination_flags = self._check_hallucination_patterns(fact.fact)
        risk_score += hallucination_risk
        flags.extend(hallucination_flags)
        if hallucination_risk > 0.3:
            recommendations.append("Fact contains vague or unverifiable claims")

        # Strategy 3: Specificity check
        specificity_risk, specificity_flags = self._check_specificity(fact.fact)
        risk_score += specificity_risk
        flags.extend(specificity_flags)
        if specificity_risk > 0.2:
            recommendations.append("Fact lacks specific details; consider gathering more information")

        # Strategy 4: Single-source check
        if fact.source in (LearningSource.IMPLICIT_OBSERVATION, LearningSource.CONVERSATION_ANALYSIS):
            risk_score += 0.15
            flags.append("single_source_implicit")
            recommendations.append("Implicit observations should be confirmed before treating as fact")

        # Strategy 5: Temporal consistency
        if existing_nodes:
            temporal_risk = self._check_temporal_consistency(fact, existing_nodes)
            risk_score += temporal_risk
            if temporal_risk > 0.2:
                flags.append("temporal_inconsistency")
                recommendations.append("Fact conflicts with existing temporal information")

        # Strategy 6: Contradiction with high-confidence facts
        if existing_nodes:
            contradiction_risk = self._check_contradiction_risk(fact, existing_nodes)
            risk_score += contradiction_risk
            if contradiction_risk > 0.3:
                flags.append("contradicts_high_confidence")
                recommendations.append("Fact contradicts high-confidence existing knowledge")

        # Normalize risk score
        risk_score = min(1.0, risk_score)

        # Determine risk level
        risk_level = self._score_to_risk_level(risk_score)

        # Determine actions
        should_block = risk_score >= self.RISK_THRESHOLD_BLOCK
        requires_confirmation = (
            risk_score >= self.RISK_THRESHOLD_CONFIRM
            or fact.source == LearningSource.CONVERSATION_ANALYSIS
        )

        check = FalseMemoryCheck(
            fact_id=fact.id,
            user_id=fact.user_id,
            risk_level=risk_level,
            risk_score=risk_score,
            flags=flags,
            recommendations=recommendations,
            should_block=should_block,
            requires_confirmation=requires_confirmation,
        )

        if should_block:
            self._blocked_facts[fact.id] = check
            logger.warning(
                "Blocked fact %s (risk=%.2f, flags=%s)",
                fact.id, risk_score, flags,
            )
        elif requires_confirmation:
            self._pending_confirmation[fact.id] = check

        return check

    def check_batch(
        self,
        facts: List[LearnedFact],
        existing_nodes: Optional[List[KnowledgeNode]] = None,
    ) -> List[FalseMemoryCheck]:
        """Check multiple facts at once."""
        return [self.check_fact(f, existing_nodes) for f in facts]

    # ----------------------------------------------------------
    # Confirmation workflow
    # ----------------------------------------------------------

    def confirm_fact(self, fact_id: str) -> bool:
        """Confirm a fact (user verified it's correct)."""
        check = self._pending_confirmation.pop(fact_id, None)
        if check is not None:
            logger.info("Fact %s confirmed by user", fact_id)
            return True
        return False

    def reject_fact(self, fact_id: str) -> bool:
        """Reject a fact (user says it's incorrect)."""
        check = self._pending_confirmation.pop(fact_id, None)
        if check is None:
            check = self._blocked_facts.pop(fact_id, None)
        if check is not None:
            logger.info("Fact %s rejected by user", fact_id)
            return True
        return False

    def get_pending_confirmations(self) -> List[FalseMemoryCheck]:
        """Get all facts awaiting user confirmation."""
        return list(self._pending_confirmation.values())

    def get_blocked_facts(self) -> List[FalseMemoryCheck]:
        """Get all blocked facts."""
        return list(self._blocked_facts.values())

    # ----------------------------------------------------------
    # Strategy implementations
    # ----------------------------------------------------------

    def _check_source_credibility(self, fact: LearnedFact) -> float:
        """Check credibility of the fact source."""
        credibility_map = {
            LearningSource.EXPLICIT_FEEDBACK: 0.0,       # User said it — most credible
            LearningSource.TOOL_USAGE: 0.05,              # Tool output — very credible
            LearningSource.MEMORY_CONSOLIDATION: 0.1,     # Consolidated — fairly credible
            LearningSource.PATTERN_DETECTION: 0.15,       # Detected pattern — moderate
            LearningSource.IMPLICIT_OBSERVATION: 0.25,    # Implicit — lower credibility
            LearningSource.CONVERSATION_ANALYSIS: 0.3,    # Inferred — lowest credibility
        }
        return credibility_map.get(fact.source, 0.2)

    def _check_hallucination_patterns(self, text: str) -> Tuple[float, List[str]]:
        """Check for hallucination-indicative patterns."""
        flags = []
        risk = 0.0

        for pattern, desc in _VAGUE_PATTERNS:
            matches = re.findall(pattern, text.lower())
            if matches:
                flags.append(f"vague_pattern:{desc}")
                risk += 0.15

        return min(1.0, risk), flags

    def _check_specificity(self, text: str) -> Tuple[float, List[str]]:
        """Check if the fact is specific enough."""
        flags = []
        specificity_score = 0.0

        for pattern, desc, weight in _SPECIFICITY_PATTERNS:
            if re.search(pattern, text, re.IGNORECASE):
                specificity_score += weight
                flags.append(f"has_specificity:{desc}")

        # Check for proper nouns (capitalized words)
        proper_nouns = re.findall(r"\b[A-Z][a-z]+\b", text)
        if len(proper_nouns) >= 2:
            specificity_score += 0.1

        # Check for numbers
        numbers = re.findall(r"\b\d+\b", text)
        if numbers:
            specificity_score += 0.05

        # Low specificity = high risk
        risk = max(0.0, self.MIN_SPECIFICITY_SCORE - specificity_score)

        if risk > 0.1:
            flags.append("low_specificity")

        return risk, flags

    def _check_temporal_consistency(
        self, fact: LearnedFact, existing_nodes: List[KnowledgeNode],
    ) -> float:
        """Check for temporal consistency with existing knowledge."""
        risk = 0.0

        for node in existing_nodes:
            if not node.is_active:
                continue

            node_text = f"{node.subject} {node.predicate} {node.obj}".lower()
            fact_text = fact.fact.lower()

            # Check if they share significant words but differ on temporal markers
            fact_words = set(re.findall(r"[a-z]+", fact_text))
            node_words = set(re.findall(r"[a-z]+", node_text))
            overlap = fact_words & node_words

            if len(overlap) >= 3:
                # Check for temporal conflicts
                past_markers = {"was", "were", "used to", "before", "ago"}
                present_markers = {"is", "are", "currently", "now", "always"}

                fact_has_past = any(m in fact_text for m in past_markers)
                fact_has_present = any(m in fact_text for m in present_markers)
                node_has_past = any(m in node_text for m in past_markers)
                node_has_present = any(m in node_text for m in present_markers)

                if (fact_has_past and node_has_present) or (fact_has_present and node_has_past):
                    risk += 0.2

        return min(1.0, risk)

    def _check_contradiction_risk(
        self, fact: LearnedFact, existing_nodes: List[KnowledgeNode],
    ) -> float:
        """Check if fact contradicts high-confidence existing knowledge."""
        risk = 0.0

        for node in existing_nodes:
            if not node.is_active:
                continue
            if node.confidence not in (Confidence.HIGH, Confidence.VERY_HIGH):
                continue

            node_text = f"{node.subject} {node.predicate} {node.obj}".lower()
            fact_text = fact.fact.lower()

            # Simple contradiction check
            negation_pairs = [
                ("is", "is not"), ("has", "has no"), ("can", "cannot"),
                ("will", "will not"), ("was", "was not"),
                ("likes", "dislikes"), ("loves", "hates"),
            ]

            for pos, neg in negation_pairs:
                if (pos in fact_text and neg in node_text) or (neg in fact_text and pos in node_text):
                    risk += 0.3
                    break

        return min(1.0, risk)

    # ----------------------------------------------------------
    # Helpers
    # ----------------------------------------------------------

    def _score_to_risk_level(self, score: float) -> RiskLevel:
        """Convert risk score to RiskLevel."""
        if score >= 0.8:
            return RiskLevel.CRITICAL
        elif score >= 0.6:
            return RiskLevel.HIGH
        elif score >= 0.3:
            return RiskLevel.MEDIUM
        else:
            return RiskLevel.LOW
