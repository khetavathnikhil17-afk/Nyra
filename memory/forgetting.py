"""
Memory Intelligence Layer — Forgetting Engine.

Intelligently forgets low-value, old, irrelevant, duplicate,
and temporary memories while preserving important long-term
information.
"""

from __future__ import annotations

import logging
import time
from typing import Dict, List, Optional, Set

from memory.interfaces import (
    ExpiryPolicy,
    ForgettingDecision,
    ImportanceLevel,
    MemoryRecord,
    MemoryType,
)

logger = logging.getLogger("nyra.memory.forgetting")


# ============================================================
# Configuration
# ============================================================

# Minimum importance to survive automatic forgetting
_MIN_IMPORTANCE_PRESERVE = 30.0

# Maximum age (hours) for different expiry policies
_EXPIRY_HOURS: Dict[ExpiryPolicy, float] = {
    ExpiryPolicy.SESSION: 0.0,        # Immediate
    ExpiryPolicy.SHORT_LIVED: 1.0,    # 1 hour
    ExpiryPolicy.DAILY: 24.0,         # 1 day
    ExpiryPolicy.WEEKLY: 168.0,       # 7 days
    ExpiryPolicy.MONTHLY: 720.0,      # 30 days
    ExpiryPolicy.GRADUAL: 2160.0,     # 90 days (with decay)
    ExpiryPolicy.NEVER: float("inf"),
    ExpiryPolicy.MANUAL: float("inf"),
}

# Types that should never be auto-forgotten
_PRESERVE_TYPES = {MemoryType.RELATIONSHIP, MemoryType.PREFERENCE}

# Importance levels that survive expiry
_PRESERVE_LEVELS = {ImportanceLevel.CRITICAL, ImportanceLevel.HIGH}


class MemoryForgetter:
    """
    Intelligent forgetting engine.

    Evaluates each memory against expiry policies, importance
    thresholds, and preservation rules to decide what to forget.
    """

    def __init__(
        self,
        min_importance: float = _MIN_IMPORTANCE_PRESERVE,
    ) -> None:
        self._min_importance = min_importance

    async def evaluate(
        self,
        memories: List[MemoryRecord],
        session_ended: bool = False,
    ) -> List[ForgettingDecision]:
        """
        Evaluate all memories and decide what to forget.

        Args:
            memories: All memories for a user.
            session_ended: Whether the current session has ended.

        Returns:
            List of forgetting decisions.
        """
        decisions: List[ForgettingDecision] = []

        for memory in memories:
            decision = self._evaluate_single(memory, session_ended)
            if decision:
                decisions.append(decision)

        logger.debug(
            "Forgetting %d/%d memories", len(decisions), len(memories),
        )
        return decisions

    def _evaluate_single(
        self,
        memory: MemoryRecord,
        session_ended: bool,
    ) -> Optional[ForgettingDecision]:
        """Evaluate a single memory for forgetting."""

        # Never forget preserved types
        if memory.memory_type in _PRESERVE_TYPES:
            return None

        # Never forget NEVER-expiry memories unless session-scoped
        if (
            memory.expiry_policy == ExpiryPolicy.NEVER
            and memory.memory_type != MemoryType.SHORT_TERM
        ):
            return None

        # Never forget critical/high importance unless explicitly expired
        if (
            memory.importance_level in _PRESERVE_LEVELS
            and memory.expiry_policy != ExpiryPolicy.SESSION
        ):
            return None

        # Check session-based expiry
        if memory.expiry_policy == ExpiryPolicy.SESSION and session_ended:
            return ForgettingDecision(
                memory_id=memory.id,
                reason="Session ended, session-scoped memory expired",
                category="temporary",
            )

        # Check time-based expiry
        max_hours = _EXPIRY_HOURS.get(memory.expiry_policy, float("inf"))
        if memory.age_hours > max_hours:
            return ForgettingDecision(
                memory_id=memory.id,
                reason=f"Expired after {memory.age_hours:.1f}h (policy: {memory.expiry_policy.value})",
                category="old",
            )

        # Check for low importance
        if (
            memory.importance < self._min_importance
            and memory.access_count == 0
            and memory.age_hours > 24
        ):
            return ForgettingDecision(
                memory_id=memory.id,
                reason=f"Low importance ({memory.importance:.1f}) and never accessed",
                category="low_value",
            )

        # Check gradual decay
        if memory.expiry_policy == ExpiryPolicy.GRADUAL:
            decay_score = self._gradual_decay_score(memory)
            if decay_score < 0.1:
                return ForgettingDecision(
                    memory_id=memory.id,
                    reason=f"Gradual decay complete (score={decay_score:.2f})",
                    category="low_value",
                    confidence=0.7,
                )

        # Check for temporary memories older than threshold
        if (
            memory.memory_type == MemoryType.SHORT_TERM
            and memory.age_hours > 48
            and memory.importance < 50
        ):
            return ForgettingDecision(
                memory_id=memory.id,
                reason="Short-term memory aged out",
                category="temporary",
            )

        return None

    def _gradual_decay_score(self, memory: MemoryRecord) -> float:
        """
        Compute decay score for gradual expiry.

        Uses a combination of:
        - Time since creation (older = more decayed)
        - Access frequency (frequently accessed = less decayed)
        - Importance (important = less decayed)
        """
        import math

        # Time decay: halves every 30 days
        time_factor = math.exp(-memory.age_hours / (30 * 24))

        # Access boost: each access adds 10% preservation
        access_factor = min(1.0, 0.5 + memory.access_count * 0.1)

        # Importance factor
        importance_factor = memory.importance / 100.0

        return time_factor * 0.4 + access_factor * 0.3 + importance_factor * 0.3

    async def find_duplicates(
        self,
        memories: List[MemoryRecord],
    ) -> List[ForgettingDecision]:
        """
        Find and mark duplicate memories for forgetting.
        Keeps the newest/most important version.
        """
        decisions: List[ForgettingDecision] = []

        # Group by normalized content
        content_groups: Dict[str, List[MemoryRecord]] = {}
        for mem in memories:
            key = " ".join(mem.content.lower().split())
            if key not in content_groups:
                content_groups[key] = []
            content_groups[key].append(mem)

        for key, group in content_groups.items():
            if len(group) <= 1:
                continue

            # Keep the one with highest importance, then newest
            group.sort(
                key=lambda m: (m.importance, m.created_at),
                reverse=True,
            )
            keeper = group[0]

            for duplicate in group[1:]:
                decisions.append(ForgettingDecision(
                    memory_id=duplicate.id,
                    reason=f"Duplicate of {keeper.id} (same content)",
                    category="duplicate",
                ))

        return decisions
