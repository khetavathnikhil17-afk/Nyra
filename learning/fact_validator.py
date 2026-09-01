"""
Learning Module — Enhanced Fact Validator.

Rewritten to provide real semantic validation using:
  - ContradictionDetector (5 detection strategies)
  - ConfidenceScorer (6 scoring factors)
  - FalseMemoryPrevention (6 risk checks)
  - ProvenanceTracker (full audit trail)
  - ConflictResolver (4 resolution strategies + user confirmation)

Previous naive implementation (always-return-True, hardcoded word pairs)
has been replaced with this comprehensive validation pipeline.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from learning.confidence_scorer import ConfidenceScorer, ConfidenceScore
from learning.conflict_resolver import ConflictResolver, ResolutionResult
from learning.contradiction_detector import ContradictionDetector, ContradictionResult
from learning.false_memory_prevention import FalseMemoryCheck, FalseMemoryPrevention, RiskLevel
from learning.provenance import ProvenanceTracker
from .interfaces import (
    Confidence,
    ContradictionInfo,
    ContradictionResolution,
    KnowledgeNode,
    KnowledgeType,
    LearnedFact,
    LearningSource,
)

logger = logging.getLogger("nyra.learning.fact_validator")


# ============================================================
# Validation result
# ============================================================


class FactValidationResult:
    """Comprehensive result of fact validation."""

    def __init__(
        self,
        fact: LearnedFact,
        is_valid: bool,
        risk_level: RiskLevel,
        risk_score: float,
        contradictions: List[ContradictionResult],
        confidence_score: ConfidenceScore,
        false_memory_check: FalseMemoryCheck,
        resolutions: List[ResolutionResult],
        flags: List[str],
        recommendations: List[str],
    ) -> None:
        self.fact = fact
        self.is_valid = is_valid
        self.risk_level = risk_level
        self.risk_score = risk_score
        self.contradictions = contradictions
        self.confidence_score = confidence_score
        self.false_memory_check = false_memory_check
        self.resolutions = resolutions
        self.flags = flags
        self.recommendations = recommendations

    def to_dict(self) -> Dict[str, Any]:
        return {
            "fact_id": self.fact.id,
            "is_valid": self.is_valid,
            "risk_level": self.risk_level.value,
            "risk_score": self.risk_score,
            "contradictions_found": len(self.contradictions),
            "confidence_score": self.confidence_score.score,
            "confidence_level": self.confidence_score.level.value,
            "flags": self.flags,
            "recommendations": self.recommendations,
            "resolutions": [
                {
                    "success": r.success,
                    "strategy": r.resolution.value,
                    "kept_fact_id": r.kept_fact_id,
                    "deprecated_fact_id": r.deprecated_fact_id,
                }
                for r in self.resolutions
            ],
        }


# ============================================================
# Enhanced Fact Validator
# ============================================================


class SimpleFactValidator:
    """
    Enhanced fact validator with semantic understanding.

    Integrates:
    - ContradictionDetector for contradiction detection
    - ConfidenceScorer for multi-factor confidence scoring
    - FalseMemoryPrevention for hallucination detection
    - ProvenanceTracker for full audit trail
    - ConflictResolver for contradiction resolution
    """

    def __init__(self, knowledge_graph: Any) -> None:
        self._kg = knowledge_graph
        self._contradiction_detector = ContradictionDetector()
        self._confidence_scorer = ConfidenceScorer()
        self._false_memory_prevention = FalseMemoryPrevention(knowledge_graph)
        self._provenance = ProvenanceTracker()
        self._conflict_resolver = ConflictResolver(knowledge_graph)

    # ----------------------------------------------------------
    # Main validation pipeline
    # ----------------------------------------------------------

    async def validate_fact(self, fact: LearnedFact) -> bool:
        """
        Validate a fact through the full pipeline.

        Returns True if the fact is valid and can be stored.
        """
        if not fact.fact or not fact.user_id:
            logger.warning("Invalid fact: empty fact or user_id")
            return False

        result = await self.validate_fact_detailed(fact)
        return result.is_valid

    async def validate_fact_detailed(self, fact: LearnedFact) -> FactValidationResult:
        """
        Validate a fact with full detail.

        Returns a FactValidationResult with all checks.
        """
        flags: List[str] = []
        recommendations: List[str] = []

        # Step 1: False memory prevention
        existing_nodes = await self._kg.query_nodes(user_id=fact.user_id, limit=500)
        false_memory_check = self._false_memory_prevention.check_fact(fact, existing_nodes)

        flags.extend(false_memory_check.flags)
        recommendations.extend(false_memory_check.recommendations)

        # Step 2: Contradiction detection
        contradictions = await self._contradiction_detector.detect_contradictions(
            existing_nodes, fact,
        )

        if contradictions:
            flags.append(f"contradictions_found:{len(contradictions)}")
            recommendations.append(
                f"Found {len(contradictions)} contradiction(s) with existing knowledge"
            )

        # Step 3: Conflict resolution
        resolutions: List[ResolutionResult] = []
        for contradiction in contradictions:
            info = ContradictionInfo(
                existing_fact_id=contradiction.existing_fact_id,
                new_fact_id=contradiction.new_fact_id,
                existing_fact=contradiction.existing_fact,
                new_fact=contradiction.new_fact,
                knowledge_type=fact.knowledge_type,
                resolution=contradiction.suggested_resolution,
            )
            resolution = await self._conflict_resolver.resolve(info)
            resolutions.append(resolution)

            if resolution.success:
                self._provenance.record_resolution(
                    fact_id=fact.id,
                    user_id=fact.user_id,
                    resolution=resolution.resolution.value,
                    kept=True,
                )

        # Step 4: Confidence scoring
        corroboration_count = sum(1 for r in resolutions if r.success and r.kept_fact_id == fact.id)
        contradiction_count = sum(1 for c in contradictions if c.confidence > 0.5)

        confidence_score = self._confidence_scorer.score_fact(
            fact,
            existing_nodes=existing_nodes,
            corroboration_count=corroboration_count,
            contradiction_count=contradiction_count,
            user_confirmed=fact.source == LearningSource.EXPLICIT_FEEDBACK,
        )

        if confidence_score.level == Confidence.LOW:
            flags.append("low_confidence")
            recommendations.append("Consider verifying this fact through user confirmation")

        # Step 5: Record provenance
        self._provenance.record_creation(
            fact_id=fact.id,
            user_id=fact.user_id,
            source=fact.source.value,
        )

        # Determine validity
        is_valid = (
            not false_memory_check.should_block
            and false_memory_check.risk_level != RiskLevel.CRITICAL
        )

        return FactValidationResult(
            fact=fact,
            is_valid=is_valid,
            risk_level=false_memory_check.risk_level,
            risk_score=false_memory_check.risk_score,
            contradictions=contradictions,
            confidence_score=confidence_score,
            false_memory_check=false_memory_check,
            resolutions=resolutions,
            flags=flags,
            recommendations=recommendations,
        )

    # ----------------------------------------------------------
    # Contradiction detection (backward-compatible)
    # ----------------------------------------------------------

    async def detect_contradictions(
        self, user_id: str, fact: LearnedFact,
    ) -> List[ContradictionInfo]:
        """
        Detect contradictions with existing facts.
        Returns ContradictionInfo list for backward compatibility.
        """
        existing_nodes = await self._kg.query_nodes(user_id=user_id, limit=500)
        contradictions = await self._contradiction_detector.detect_contradictions(
            existing_nodes, fact,
        )

        return [
            ContradictionInfo(
                existing_fact_id=c.existing_fact_id,
                new_fact_id=c.new_fact_id,
                existing_fact=c.existing_fact,
                new_fact=c.new_fact,
                knowledge_type=fact.knowledge_type,
                resolution=c.suggested_resolution,
            )
            for c in contradictions
        ]

    # ----------------------------------------------------------
    # Conflict resolution (backward-compatible)
    # ----------------------------------------------------------

    async def resolve_contradiction(
        self, contradiction: ContradictionInfo,
    ) -> bool:
        """Resolve a contradiction. Returns True if resolved."""
        result = await self._conflict_resolver.resolve(
            contradiction, strategy=contradiction.resolution,
        )
        # Set backward-compatible fields on ContradictionInfo
        if result.success:
            contradiction.resolved = True
            contradiction.resolved_at = result.resolved_at
        return result.success

    # ----------------------------------------------------------
    # Provenance queries
    # ----------------------------------------------------------

    def get_fact_provenance(self, fact_id: str) -> Optional[Dict[str, Any]]:
        """Get provenance summary for a fact."""
        return self._provenance.get_provenance_summary(fact_id)

    def get_validation_stats(self) -> Dict[str, Any]:
        """Get validation statistics."""
        return {
            "provenance": self._provenance.get_statistics(),
            "conflict_resolution": self._conflict_resolver.get_resolution_stats(),
            "blocked_facts": len(self._false_memory_prevention.get_blocked_facts()),
            "pending_confirmations": len(self._false_memory_prevention.get_pending_confirmations()),
        }

    # ----------------------------------------------------------
    # False memory confirmation
    # ----------------------------------------------------------

    def confirm_fact(self, fact_id: str) -> bool:
        """Confirm a fact that was pending confirmation."""
        return self._false_memory_prevention.confirm_fact(fact_id)

    def reject_fact(self, fact_id: str) -> bool:
        """Reject a fact."""
        return self._false_memory_prevention.reject_fact(fact_id)
