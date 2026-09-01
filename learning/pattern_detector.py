from __future__ import annotations

import logging
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from .interfaces import (
    Confidence,
    LearningExperience,
    PatternType,
    UserPattern,
)

logger = logging.getLogger("nyra.learning.pattern_detector")


class InMemoryPatternDetector:
    """Detects patterns from user experiences."""

    def __init__(self) -> None:
        self._patterns: Dict[str, UserPattern] = {}
        self._user_patterns: Dict[str, List[str]] = defaultdict(list)

    async def detect_patterns(
        self, user_id: str, experiences: List[LearningExperience]
    ) -> List[UserPattern]:
        if not experiences:
            return []
        detected: List[UserPattern] = []
        topic_freq: Dict[str, int] = defaultdict(int)
        tool_freq: Dict[str, int] = defaultdict(int)
        sentiment_counts: Dict[str, int] = defaultdict(int)
        hourly_counts: Dict[int, int] = defaultdict(int)
        for exp in experiences:
            for tag in exp.metadata.get("topics", []):
                topic_freq[tag] += 1
            for tool in exp.tools_used:
                tool_freq[tool] += 1
            sentiment_counts[exp.user_sentiment] += 1
            hour = exp.created_at.hour
            hourly_counts[hour] += 1
        topic_patterns = self._detect_topic_patterns(user_id, topic_freq, len(experiences))
        detected.extend(topic_patterns)
        tool_patterns = self._detect_tool_patterns(user_id, tool_freq, len(experiences))
        detected.extend(tool_patterns)
        time_patterns = self._detect_temporal_patterns(user_id, hourly_counts, len(experiences))
        detected.extend(time_patterns)
        style_patterns = self._detect_style_patterns(user_id, sentiment_counts, len(experiences))
        detected.extend(style_patterns)
        for pattern in detected:
            existing = self._find_similar_pattern(user_id, pattern)
            if existing:
                await self.update_pattern(existing.id, pattern.description)
            else:
                self._patterns[pattern.id] = pattern
                self._user_patterns[user_id].append(pattern.id)
        return detected

    def _detect_topic_patterns(
        self, user_id: str, freq: Dict[str, int], total: int
    ) -> List[UserPattern]:
        patterns: List[UserPattern] = []
        for topic, count in freq.items():
            if count >= 2 and count / total >= 0.2:
                confidence = self._calculate_confidence(count, total)
                patterns.append(
                    UserPattern(
                        user_id=user_id,
                        pattern_type=PatternType.TOPIC_PREFERENCE,
                        description=f"User frequently discusses: {topic}",
                        evidence=[f"Mentioned {count} times in {total} interactions"],
                        confidence=confidence,
                        sample_size=total,
                    )
                )
        return patterns

    def _detect_tool_patterns(
        self, user_id: str, freq: Dict[str, int], total: int
    ) -> List[UserPattern]:
        patterns: List[UserPattern] = []
        for tool, count in freq.items():
            if count >= 3 and count / total >= 0.3:
                confidence = self._calculate_confidence(count, total)
                patterns.append(
                    UserPattern(
                        user_id=user_id,
                        pattern_type=PatternType.TOOL_PREFERENCE,
                        description=f"User frequently uses tool: {tool}",
                        evidence=[f"Used {count} times in {total} interactions"],
                        confidence=confidence,
                        sample_size=total,
                    )
                )
        return patterns

    def _detect_temporal_patterns(
        self, user_id: str, hourly: Dict[int, int], total: int
    ) -> List[UserPattern]:
        patterns: List[UserPattern] = []
        time_buckets = {
            "morning": range(6, 12),
            "afternoon": range(12, 18),
            "evening": range(18, 24),
            "night": range(0, 6),
        }
        for bucket_name, hours in time_buckets.items():
            count = sum(hourly.get(h, 0) for h in hours)
            if count >= 3 and count / total >= 0.4:
                confidence = self._calculate_confidence(count, total)
                patterns.append(
                    UserPattern(
                        user_id=user_id,
                        pattern_type=PatternType.TEMPORAL,
                        description=f"User tends to interact during {bucket_name}",
                        evidence=[f"{count} interactions during {bucket_name} hours"],
                        confidence=confidence,
                        sample_size=total,
                    )
                )
        return patterns

    def _detect_style_patterns(
        self, user_id: str, sentiments: Dict[str, int], total: int
    ) -> List[UserPattern]:
        patterns: List[UserPattern] = []
        dominant = max(sentiments, key=sentiments.get) if sentiments else "neutral"
        dominant_count = sentiments.get(dominant, 0)
        if dominant_count / total >= 0.6 and dominant != "neutral":
            confidence = self._calculate_confidence(dominant_count, total)
            patterns.append(
                UserPattern(
                    user_id=user_id,
                    pattern_type=PatternType.CONVERSATION_STYLE,
                    description=f"User tends to be {dominant} in conversations",
                    evidence=[f"{dominant_count} out of {total} interactions were {dominant}"],
                    confidence=confidence,
                    sample_size=total,
                )
            )
        return patterns

    def _calculate_confidence(self, count: int, total: int) -> Confidence:
        ratio = count / total if total > 0 else 0
        if ratio >= 0.7 and count >= 5:
            return Confidence.VERY_HIGH
        elif ratio >= 0.5 and count >= 3:
            return Confidence.HIGH
        elif ratio >= 0.3 and count >= 2:
            return Confidence.MEDIUM
        return Confidence.LOW

    def _find_similar_pattern(self, user_id: str, pattern: UserPattern) -> Optional[UserPattern]:
        existing_ids = self._user_patterns.get(user_id, [])
        for pid in existing_ids:
            existing = self._patterns.get(pid)
            if existing and existing.pattern_type == pattern.pattern_type:
                if self._descriptions_match(existing.description, pattern.description):
                    return existing
        return None

    def _descriptions_match(self, desc1: str, desc2: str) -> bool:
        words1 = set(desc1.lower().split())
        words2 = set(desc2.lower().split())
        overlap = len(words1 & words2)
        total = len(words1 | words2)
        return total > 0 and overlap / total >= 0.6

    async def get_active_patterns(
        self, user_id: str, pattern_type: Optional[PatternType] = None
    ) -> List[UserPattern]:
        pids = self._user_patterns.get(user_id, [])
        results: List[UserPattern] = []
        for pid in pids:
            pattern = self._patterns.get(pid)
            if pattern and pattern.is_active:
                if pattern_type is None or pattern.pattern_type == pattern_type:
                    results.append(pattern)
        return results

    async def update_pattern(
        self, pattern_id: str, new_evidence: str
    ) -> bool:
        pattern = self._patterns.get(pattern_id)
        if not pattern:
            return False
        pattern.evidence.append(new_evidence)
        pattern.sample_size += 1
        pattern.last_updated = datetime.now(timezone.utc)
        if len(pattern.evidence) >= 5:
            pattern.confidence = Confidence.VERY_HIGH
        elif len(pattern.evidence) >= 3:
            pattern.confidence = Confidence.HIGH
        return True

    async def get_user_stats(self, user_id: str) -> Dict[str, Any]:
        pids = self._user_patterns.get(user_id, [])
        active = sum(1 for pid in pids if self._patterns.get(pid, UserPattern()).is_active)
        type_counts: Dict[str, int] = defaultdict(int)
        for pid in pids:
            p = self._patterns.get(pid)
            if p:
                type_counts[p.pattern_type.value] += 1
        return {
            "user_id": user_id,
            "total_patterns": len(pids),
            "active_patterns": active,
            "by_type": dict(type_counts),
        }
