"""
Skills Framework — Skill Router.

Ranks and selects the best skill for a given request.
Supports keyword matching, semantic matching, and
multi-skill orchestration.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Dict, List, Optional, Tuple

from skills.base import BaseSkill
from skills.interfaces import SkillCategory, SkillMetadata

logger = logging.getLogger("nyra.skills.router")


class SkillRouter:
    """
    Routes skill requests to the best matching skill.

    Uses a combination of:
    - Keyword matching
    - Category matching
    - Tag relevance
    - Popularity/usage history
    """

    def __init__(self) -> None:
        self._keyword_index: Dict[str, List[str]] = {}
        self._usage_counts: Dict[str, int] = {}

    def index_skill(self, skill: BaseSkill) -> None:
        """Index a skill for routing."""
        meta = skill.metadata
        keywords = self._extract_keywords(meta)
        for keyword in keywords:
            if keyword not in self._keyword_index:
                self._keyword_index[keyword] = []
            if meta.id not in self._keyword_index[keyword]:
                self._keyword_index[keyword].append(meta.id)

    def index_all(self, skills: Dict[str, BaseSkill]) -> None:
        """Index all skills for routing."""
        for skill in skills.values():
            self.index_skill(skill)

    def route(
        self,
        query: str,
        skills: Dict[str, BaseSkill],
        *,
        category: Optional[SkillCategory] = None,
        limit: int = 5,
    ) -> List[Tuple[str, float]]:
        """
        Route a query to the best matching skills.

        Args:
            query: The user query or intent.
            skills: Available skills to route to.
            category: Optional category filter.
            limit: Maximum results.

        Returns:
            List of (skill_id, score) tuples, sorted by score.
        """
        scores: Dict[str, float] = {}

        query_lower = query.lower()
        query_tokens = set(re.findall(r'\w+', query_lower))

        for skill_id, skill in skills.items():
            meta = skill.metadata

            # Skip disabled skills
            if not skill.is_active:
                continue

            # Category filter
            if category and meta.category != category:
                continue

            score = self._compute_score(
                query_lower, query_tokens, meta,
            )

            if score > 0:
                scores[skill_id] = score

        # Sort by score descending
        ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        return ranked[:limit]

    def _compute_score(
        self,
        query_lower: str,
        query_tokens: set,
        meta: SkillMetadata,
    ) -> float:
        """Compute a relevance score for a skill."""
        score = 0.0

        # Name match (highest weight)
        name_lower = meta.name.lower()
        if query_lower in name_lower:
            score += 10.0
        elif any(t in name_lower for t in query_tokens):
            score += 5.0

        # Description match
        desc_lower = meta.description.lower()
        desc_tokens = set(re.findall(r'\w+', desc_lower))
        overlap = query_tokens & desc_tokens
        score += len(overlap) * 2.0

        # Tag match
        for tag in meta.tags:
            tag_lower = tag.lower()
            if tag_lower in query_lower:
                score += 3.0
            elif any(t in tag_lower for t in query_tokens):
                score += 1.5

        # Keyword index match
        for token in query_tokens:
            if token in self._keyword_index:
                if meta.id in self._keyword_index[token]:
                    score += 4.0

        # Usage popularity bonus
        usage = self._usage_counts.get(meta.id, 0)
        score += min(2.0, usage * 0.1)

        # Category bonus for well-matched categories
        category_keywords = {
            SkillCategory.INFORMATION: {"search", "find", "lookup", "what", "how"},
            SkillCategory.COMMUNICATION: {"email", "send", "message", "notify"},
            SkillCategory.PRODUCTIVITY: {"calendar", "schedule", "task", "reminder"},
            SkillCategory.MEDIA: {"music", "video", "play", "watch", "listen"},
            SkillCategory.DEVELOPMENT: {"code", "git", "repo", "commit", "deploy"},
            SkillCategory.UTILITY: {"calculate", "convert", "weather", "time"},
        }
        cat_words = category_keywords.get(meta.category, set())
        if cat_words & query_tokens:
            score += 1.0

        return score

    def record_usage(self, skill_id: str) -> None:
        """Record a skill usage for popularity ranking."""
        self._usage_counts[skill_id] = self._usage_counts.get(skill_id, 0) + 1

    def get_usage_stats(self) -> Dict[str, int]:
        """Get usage statistics."""
        return dict(self._usage_counts)

    def _extract_keywords(self, meta: SkillMetadata) -> List[str]:
        """Extract searchable keywords from skill metadata."""
        keywords = []

        # From name
        keywords.extend(meta.name.lower().split())

        # From tags
        keywords.extend(t.lower() for t in meta.tags)

        # From description (top words)
        desc_words = re.findall(r'\w+', meta.description.lower())
        # Filter common words
        stop_words = {"the", "a", "an", "is", "are", "was", "were", "be",
                       "been", "being", "have", "has", "had", "do", "does",
                       "did", "will", "would", "could", "should", "may",
                       "might", "can", "shall", "to", "of", "in", "for",
                       "on", "with", "at", "by", "from", "as", "into",
                       "through", "during", "before", "after", "and", "but",
                       "or", "nor", "not", "so", "yet", "both", "either",
                       "neither", "each", "every", "all", "any", "few",
                       "more", "most", "other", "some", "such", "no",
                       "only", "own", "same", "than", "too", "very",
                       "just", "because", "if", "when", "while", "that",
                       "this", "these", "those", "it", "its"}
        for word in desc_words:
            if word not in stop_words and len(word) > 2:
                keywords.append(word)

        return list(set(keywords))

    def clear_index(self) -> None:
        """Clear the keyword index."""
        self._keyword_index.clear()
