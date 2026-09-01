"""
Memory Intelligence Layer — Memory Classifier.

Classifies incoming content into memory types and determines
initial metadata (tags, category, expiry policy).
"""

from __future__ import annotations

import logging
import re
from typing import Dict, List, Optional, Tuple

from memory.interfaces import (
    ExpiryPolicy,
    MemoryRecord,
    MemorySource,
    MemoryType,
    ScoringResult,
)

logger = logging.getLogger("nyra.memory.classifier")


# ============================================================
# Keyword signals for classification
# ============================================================

_EPISODIC_MARKERS = {
    "today", "yesterday", "last week", "this morning", "earlier",
    "just now", "a while ago", "remember when", "that time",
    "we talked about", "you said", "i told you", "last time",
    "first time", "yesterday", "tonight", "this afternoon",
}

_SEMANTIC_MARKERS = {
    "is a", "are the", "means", "definition", "how does", "what is",
    "explain", "technically", "algorithm", "function", "protocol",
    "architecture", "principle", "concept", "theory",
}

_PREFERENCE_MARKERS = {
    "i love", "i hate", "i prefer", "i like", "i enjoy",
    "my favorite", "i can't stand", "i'm into", "i'm a fan",
    "i always", "i never", "i usually", "i typically",
    "best", "worst", "favorite", "least favorite",
}

_RELATIONSHIP_MARKERS = {
    "we", "us", "our", "together", "shared", "between us",
    "inside joke", "remember when we", "our thing",
    "you and me", "bond", "connection",
}

_EMOTIONAL_MARKERS = {
    "i feel", "i'm feeling", "makes me", "i am so",
    "i can't believe", "i'm grateful", "i'm angry",
    "i'm sad", "i'm happy", "i'm excited", "i'm scared",
    "love you", "miss you", "need you",
}


class MemoryClassifier:
    """
    Classifies content into memory types and extracts metadata.

    Uses keyword signals, pattern matching, and scoring context
    to determine the most appropriate memory type and associated
    metadata.
    """

    async def classify(
        self,
        content: str,
        scoring_result: Optional[ScoringResult] = None,
        source: MemorySource = MemorySource.USER_MESSAGE,
    ) -> Tuple[MemoryType, ExpiryPolicy, List[str], str]:
        """
        Classify content into a memory type.

        Returns:
            Tuple of (memory_type, expiry_policy, tags, category)
        """
        lower = content.lower()

        # Check signals in priority order
        type_scores = self._compute_type_scores(lower)

        # Override based on scoring result
        if scoring_result:
            if scoring_result.score >= 80:
                type_scores[MemoryType.LONG_TERM] += 0.3
            if scoring_result.factors.explicit_request > 0.5:
                type_scores[MemoryType.LONG_TERM] += 0.2

        # Check for preference content
        pref_score = self._compute_preference_score(lower)
        if pref_score > 0.5:
            type_scores[MemoryType.PREFERENCE] += pref_score

        # Check for relationship content
        rel_score = self._compute_relationship_score(lower)
        if rel_score > 0.5:
            type_scores[MemoryType.RELATIONSHIP] += rel_score

        # Select winning type
        best_type = max(type_scores, key=lambda t: type_scores[t])

        # If no strong signal, use importance to decide
        if type_scores[best_type] < 0.3 and scoring_result:
            if scoring_result.score >= 60:
                best_type = MemoryType.LONG_TERM
            else:
                best_type = MemoryType.SHORT_TERM

        # Determine expiry policy
        expiry = self._determine_expiry(best_type, scoring_result)

        # Extract tags
        tags = self._extract_tags(lower, best_type)

        # Determine category
        category = self._determine_category(lower, best_type)

        logger.debug(
            "Classified as %s (expiry=%s, category=%s)",
            best_type.value, expiry.value, category,
        )

        return best_type, expiry, tags, category

    # ----------------------------------------------------------
    # Type scoring
    # ----------------------------------------------------------

    def _compute_type_scores(self, lower: str) -> Dict[MemoryType, float]:
        """Compute base type scores from keyword signals."""
        scores = {t: 0.0 for t in MemoryType}

        episodic_hits = sum(1 for m in _EPISODIC_MARKERS if m in lower)
        semantic_hits = sum(1 for m in _SEMANTIC_MARKERS if m in lower)

        if episodic_hits:
            scores[MemoryType.EPISODIC] = min(1.0, episodic_hits * 0.3)
        if semantic_hits:
            scores[MemoryType.SEMANTIC] = min(1.0, semantic_hits * 0.3)

        return scores

    def _compute_preference_score(self, lower: str) -> float:
        """Compute preference signal strength."""
        hits = sum(1 for m in _PREFERENCE_MARKERS if m in lower)
        return min(1.0, hits * 0.35)

    def _compute_relationship_score(self, lower: str) -> float:
        """Compute relationship signal strength."""
        hits = sum(1 for m in _RELATIONSHIP_MARKERS if m in lower)
        return min(1.0, hits * 0.35)

    # ----------------------------------------------------------
    # Expiry determination
    # ----------------------------------------------------------

    def _determine_expiry(
        self,
        memory_type: MemoryType,
        scoring_result: Optional[ScoringResult],
    ) -> ExpiryPolicy:
        """Determine expiry policy based on type and importance."""
        type_expiry = {
            MemoryType.SHORT_TERM: ExpiryPolicy.SHORT_LIVED,
            MemoryType.LONG_TERM: ExpiryPolicy.NEVER,
            MemoryType.EPISODIC: ExpiryPolicy.WEEKLY,
            MemoryType.SEMANTIC: ExpiryPolicy.MONTHLY,
            MemoryType.PREFERENCE: ExpiryPolicy.MONTHLY,
            MemoryType.RELATIONSHIP: ExpiryPolicy.NEVER,
        }

        base = type_expiry.get(memory_type, ExpiryPolicy.GRADUAL)

        # Upgrade importance can extend expiry
        if scoring_result and scoring_result.score >= 80:
            if base in (ExpiryPolicy.WEEKLY, ExpiryPolicy.MONTHLY):
                return ExpiryPolicy.NEVER

        return base

    # ----------------------------------------------------------
    # Tag extraction
    # ----------------------------------------------------------

    def _extract_tags(self, lower: str, memory_type: MemoryType) -> List[str]:
        """Extract relevant tags from content."""
        tags = [memory_type.value]

        emotion_words = {"happy", "sad", "angry", "excited", "scared", "grateful", "proud"}
        for word in emotion_words:
            if word in lower:
                tags.append(f"emotion:{word}")

        tech_words = {"python", "javascript", "react", "fastapi", "docker", "api", "database"}
        for word in tech_words:
            if word in lower:
                tags.append(f"tech:{word}")

        if "?" in lower:
            tags.append("question")
        if any(w in lower for w in ("!", "amazing", "wow", "incredible")):
            tags.append("excited")

        return tags

    # ----------------------------------------------------------
    # Category determination
    # ----------------------------------------------------------

    def _determine_category(self, lower: str, memory_type: MemoryType) -> str:
        """Determine the content category."""
        category_signals = {
            "work": {"work", "office", "meeting", "deadline", "project", "colleague", "boss"},
            "personal": {"family", "friend", "home", "relationship", "partner", "kid"},
            "health": {"health", "doctor", "exercise", "diet", "sleep", "weight"},
            "finance": {"money", "salary", "budget", "savings", "invest", "expense"},
            "tech": {"code", "programming", "bug", "deploy", "server", "api"},
            "creative": {"art", "music", "write", "design", "photo", "video"},
            "learning": {"learn", "study", "course", "book", "tutorial", "class"},
            "entertainment": {"movie", "game", "show", "podcast", "youtube", "netflix"},
        }

        for category, keywords in category_signals.items():
            if any(kw in lower for kw in keywords):
                return category

        return "general"
