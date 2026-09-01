"""
Learning Module — Conflict Resolver.

Handles contradiction resolution with multiple strategies:
  1. Newest wins (temporal priority)
  2. Higher confidence wins
  3. Keep both (non-overlapping facts)
  4. Ask user (interactive resolution)
  5. Merge (combine compatible facts)

Tracks resolution history for audit and learning.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple

from learning.interfaces import (
    Confidence,
    ContradictionInfo,
    ContradictionResolution,
    KnowledgeNode,
    KnowledgeType,
    LearnedFact,
    LearningSource,
)

logger = logging.getLogger("nyra.learning.conflict_resolver")


# ============================================================
# Resolution result
# ============================================================


@dataclass
class ResolutionResult:
    """Result of a conflict resolution."""
    success: bool
    resolution: ContradictionResolution
    kept_fact_id: str
    deprecated_fact_id: str
    merged_text: Optional[str] = None
    resolved_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class PendingConflict:
    """A conflict that requires user input to resolve."""
    conflict_id: str
    existing_node: KnowledgeNode
    new_fact: LearnedFact
    contradiction_info: ContradictionInfo
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    metadata: Dict[str, Any] = field(default_factory=dict)


# ============================================================
# Conflict Resolver
# ============================================================


class ConflictResolver:
    """
    Resolves knowledge conflicts using multiple strategies.

    Supports automatic resolution and user-guided resolution.
    Tracks all resolutions for audit purposes.
    """

    def __init__(self, knowledge_graph: Any) -> None:
        self._kg = knowledge_graph
        self._pending_conflicts: Dict[str, PendingConflict] = {}
        self._resolution_history: List[ResolutionResult] = []
        self._user_resolvers: Dict[str, Callable] = {}

    # ----------------------------------------------------------
    # Main resolution methods
    # ----------------------------------------------------------

    async def resolve(
        self,
        contradiction: ContradictionInfo,
        strategy: Optional[ContradictionResolution] = None,
    ) -> ResolutionResult:
        """
        Resolve a contradiction using the specified strategy.

        If strategy is None, auto-selects based on the contradiction.
        """
        if strategy is None:
            strategy = self._auto_select_strategy(contradiction)

        if strategy == ContradictionResolution.ASK_USER:
            return await self._queue_for_user_resolution(contradiction)

        existing_node = await self._kg.get_node(contradiction.existing_fact_id)

        if strategy == ContradictionResolution.NEWEST_WINS:
            return await self._resolve_newest_wins(contradiction, existing_node)
        elif strategy == ContradictionResolution.HIGHER_CONFIDENCE:
            return await self._resolve_higher_confidence(contradiction, existing_node)
        elif strategy == ContradictionResolution.KEEP_BOTH:
            return await self._resolve_keep_both(contradiction, existing_node)
        else:
            logger.warning("Unknown strategy %s, falling back to newest_wins", strategy)
            return await self._resolve_newest_wins(contradiction, existing_node)

    async def resolve_batch(
        self,
        contradictions: List[ContradictionInfo],
        strategy: Optional[ContradictionResolution] = None,
    ) -> List[ResolutionResult]:
        """Resolve multiple contradictions."""
        results = []
        for c in contradictions:
            result = await self.resolve(c, strategy=strategy)
            results.append(result)
        return results

    # ----------------------------------------------------------
    # Strategy implementations
    # ----------------------------------------------------------

    async def _resolve_newest_wins(
        self, contradiction: ContradictionInfo, existing_node: Optional[KnowledgeNode],
    ) -> ResolutionResult:
        """Deactivate the older fact, keep the newer one."""
        if existing_node is None:
            return ResolutionResult(
                success=False,
                resolution=ContradictionResolution.NEWEST_WINS,
                kept_fact_id=contradiction.new_fact_id,
                deprecated_fact_id=contradiction.existing_fact_id,
                metadata={"error": "existing_node_not_found"},
            )

        existing_node.is_active = False
        existing_node.updated_at = datetime.now(timezone.utc)
        existing_node.metadata["deactivated_by"] = contradiction.new_fact_id
        existing_node.metadata["deactivation_reason"] = "newest_wins"
        await self._kg.update_node(existing_node)

        result = ResolutionResult(
            success=True,
            resolution=ContradictionResolution.NEWEST_WINS,
            kept_fact_id=contradiction.new_fact_id,
            deprecated_fact_id=contradiction.existing_fact_id,
        )
        self._resolution_history.append(result)

        logger.info(
            "Resolved (newest_wins): kept %s, deprecated %s",
            contradiction.new_fact_id,
            contradiction.existing_fact_id,
        )
        return result

    async def _resolve_higher_confidence(
        self, contradiction: ContradictionInfo, existing_node: Optional[KnowledgeNode],
    ) -> ResolutionResult:
        """Keep the higher-confidence fact."""
        if existing_node is None:
            return ResolutionResult(
                success=False,
                resolution=ContradictionResolution.HIGHER_CONFIDENCE,
                kept_fact_id=contradiction.new_fact_id,
                deprecated_fact_id=contradiction.existing_fact_id,
                metadata={"error": "existing_node_not_found"},
            )

        confidence_order = {
            Confidence.LOW: 0, Confidence.MEDIUM: 1,
            Confidence.HIGH: 2, Confidence.VERY_HIGH: 3,
        }

        existing_conf = confidence_order.get(existing_node.confidence, 1)
        # For new fact, default to MEDIUM since ContradictionInfo has no metadata
        new_conf = confidence_order.get(Confidence.MEDIUM, 1)

        if new_conf >= existing_conf:
            # New wins
            existing_node.is_active = False
            existing_node.updated_at = datetime.now(timezone.utc)
            existing_node.metadata["deactivated_by"] = contradiction.new_fact_id
            existing_node.metadata["deactivation_reason"] = "higher_confidence"
            await self._kg.update_node(existing_node)
            kept_id = contradiction.new_fact_id
            deprecated_id = contradiction.existing_fact_id
        else:
            # Existing wins — deactivate new fact
            kept_id = contradiction.existing_fact_id
            deprecated_id = contradiction.new_fact_id

        result = ResolutionResult(
            success=True,
            resolution=ContradictionResolution.HIGHER_CONFIDENCE,
            kept_fact_id=kept_id,
            deprecated_fact_id=deprecated_id,
        )
        self._resolution_history.append(result)

        logger.info(
            "Resolved (higher_confidence): kept %s, deprecated %s",
            kept_id,
            deprecated_id,
        )
        return result

    async def _resolve_keep_both(
        self, contradiction: ContradictionInfo, existing_node: Optional[KnowledgeNode],
    ) -> ResolutionResult:
        """Keep both facts (non-overlapping or temporal)."""
        # Mark existing node with temporal context
        if existing_node is not None:
            existing_node.metadata["has_temporal_variant"] = True
            existing_node.metadata["variant_fact_id"] = contradiction.new_fact_id
            await self._kg.update_node(existing_node)

        result = ResolutionResult(
            success=True,
            resolution=ContradictionResolution.KEEP_BOTH,
            kept_fact_id=contradiction.existing_fact_id,
            deprecated_fact_id="",  # Nothing deprecated
            metadata={"both_kept": True},
        )
        self._resolution_history.append(result)

        logger.info(
            "Resolved (keep_both): %s and %s both retained",
            contradiction.existing_fact_id,
            contradiction.new_fact_id,
        )
        return result

    # ----------------------------------------------------------
    # User-guided resolution
    # ----------------------------------------------------------

    async def _queue_for_user_resolution(
        self, contradiction: ContradictionInfo,
    ) -> ResolutionResult:
        """Queue a conflict for user resolution."""
        existing_node = await self._kg.get_node(contradiction.existing_fact_id)

        if existing_node is None:
            return ResolutionResult(
                success=False,
                resolution=ContradictionResolution.ASK_USER,
                kept_fact_id=contradiction.new_fact_id,
                deprecated_fact_id=contradiction.existing_fact_id,
                metadata={"error": "existing_node_not_found"},
            )

        conflict_id = f"conflict_{contradiction.existing_fact_id}_{contradiction.new_fact_id}"
        pending = PendingConflict(
            conflict_id=conflict_id,
            existing_node=existing_node,
            new_fact=LearnedFact(
                id=contradiction.new_fact_id,
                fact=contradiction.new_fact,
            ),
            contradiction_info=contradiction,
        )
        self._pending_conflicts[conflict_id] = pending

        return ResolutionResult(
            success=True,
            resolution=ContradictionResolution.ASK_USER,
            kept_fact_id="",
            deprecated_fact_id="",
            metadata={
                "conflict_id": conflict_id,
                "existing_fact": contradiction.existing_fact,
                "new_fact": contradiction.new_fact,
                "awaiting_user_input": True,
            },
        )

    async def resolve_by_user(
        self,
        conflict_id: str,
        keep: str,  # "existing" | "new" | "both"
        merged_text: Optional[str] = None,
    ) -> ResolutionResult:
        """
        Resolve a pending conflict based on user input.

        Args:
            conflict_id: The conflict to resolve.
            keep: Which fact to keep: "existing", "new", or "both".
            merged_text: Optional merged text if combining facts.
        """
        pending = self._pending_conflicts.pop(conflict_id, None)
        if pending is None:
            return ResolutionResult(
                success=False,
                resolution=ContradictionResolution.ASK_USER,
                kept_fact_id="",
                deprecated_fact_id="",
                metadata={"error": "conflict_not_found"},
            )

        contradiction = pending.contradiction_info

        if keep == "existing":
            # Keep existing fact — no node to deactivate (new fact was never stored)
            result = ResolutionResult(
                success=True,
                resolution=ContradictionResolution.ASK_USER,
                kept_fact_id=contradiction.existing_fact_id,
                deprecated_fact_id="",
            )
        elif keep == "new":
            result = await self._resolve_newest_wins(contradiction, pending.existing_node)
            result.resolution = ContradictionResolution.ASK_USER
        elif keep == "both":
            result = await self._resolve_keep_both(contradiction, pending.existing_node)
            result.resolution = ContradictionResolution.ASK_USER
        else:
            return ResolutionResult(
                success=False,
                resolution=ContradictionResolution.ASK_USER,
                kept_fact_id="",
                deprecated_fact_id="",
                metadata={"error": f"invalid_keep_value: {keep}"},
            )

        if merged_text:
            result.merged_text = merged_text

        return result

    def get_pending_conflicts(self) -> List[PendingConflict]:
        """Get all conflicts awaiting user resolution."""
        return list(self._pending_conflicts.values())

    # ----------------------------------------------------------
    # Auto-strategy selection
    # ----------------------------------------------------------

    def _auto_select_strategy(
        self, contradiction: ContradictionInfo,
    ) -> ContradictionResolution:
        """Automatically select the best resolution strategy."""
        # Default: newest wins
        return ContradictionResolution.NEWEST_WINS

    # ----------------------------------------------------------
    # History and audit
    # ----------------------------------------------------------

    def get_resolution_history(self) -> List[ResolutionResult]:
        """Get all past resolutions."""
        return list(self._resolution_history)

    def get_resolution_stats(self) -> Dict[str, Any]:
        """Get statistics about resolutions."""
        if not self._resolution_history:
            return {
                "total": 0,
                "by_strategy": {},
                "success_rate": 0.0,
            }

        by_strategy: Dict[str, int] = {}
        success_count = 0

        for r in self._resolution_history:
            strategy = r.resolution.value
            by_strategy[strategy] = by_strategy.get(strategy, 0) + 1
            if r.success:
                success_count += 1

        return {
            "total": len(self._resolution_history),
            "by_strategy": by_strategy,
            "success_rate": success_count / len(self._resolution_history),
            "pending_count": len(self._pending_conflicts),
        }
