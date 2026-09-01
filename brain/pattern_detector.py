"""
Pattern Detector — Detects recurring patterns in user behavior and conversation.

Identifies daily/weekly/monthly/seasonal routines, topic patterns,
emotion patterns, and conversation patterns from historical data.
"""

from __future__ import annotations

import logging
import time
import uuid
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

from brain.exceptions import PatternDetectionError
from brain.interfaces import (
    ConversationAnalysis,
    DetectedPattern,
    PatternType,
    TimelineEvent,
)

logger = logging.getLogger("nyra.brain.pattern_detector")


@dataclass
class TimeSlot:
    """A time slot for pattern analysis."""

    hour: int = 0
    day_of_week: int = 0  # 0=Monday, 6=Sunday
    day_of_month: int = 0
    month: int = 0
    count: int = 0


@dataclass
class TopicFrequency:
    """Frequency tracking for a topic."""

    topic: str = ""
    count: int = 0
    last_occurrence: float = 0.0
    first_occurrence: float = 0.0
    timestamps: List[float] = field(default_factory=list)


class PatternDetector:
    """
    Detects recurring patterns in user behavior and conversation.

    Analyzes conversation history, timeline events, and other data sources
    to identify daily/weekly/monthly routines, topic patterns, emotion patterns,
    and conversation patterns.
    """

    def __init__(
        self,
        min_occurrences: int = 3,
        confidence_threshold: float = 0.5,
    ) -> None:
        """
        Initialize the PatternDetector.

        Args:
            min_occurrences: Minimum occurrences to consider a pattern valid
            confidence_threshold: Minimum confidence to report a pattern
        """
        self._min_occurrences = min_occurrences
        self._confidence_threshold = confidence_threshold
        self._patterns: Dict[str, DetectedPattern] = {}
        self._topic_frequencies: Dict[str, Dict[str, TopicFrequency]] = {}
        self._time_slots: Dict[str, List[TimeSlot]] = {}

        logger.info(
            "PatternDetector initialized (min_occurrences=%d, threshold=%.2f)",
            min_occurrences,
            confidence_threshold,
        )

    async def detect_patterns(
        self,
        user_id: str,
        conversation_analysis: ConversationAnalysis,
        conversation_history: Optional[List[Dict[str, Any]]] = None,
        timeline_events: Optional[List[TimelineEvent]] = None,
    ) -> List[DetectedPattern]:
        """
        Detect patterns from conversation analysis and historical data.

        Args:
            user_id: The user identifier
            conversation_analysis: Current conversation analysis
            conversation_history: Historical conversation turns
            timeline_events: Historical timeline events

        Returns:
            List of detected patterns
        """
        try:
            patterns: List[DetectedPattern] = []

            # Detect topic patterns
            topic_patterns = await self._detect_topic_patterns(
                user_id, conversation_analysis, conversation_history
            )
            patterns.extend(topic_patterns)

            # Detect emotion patterns
            emotion_patterns = await self._detect_emotion_patterns(
                user_id, conversation_analysis, conversation_history
            )
            patterns.extend(emotion_patterns)

            # Detect conversation patterns
            conv_patterns = await self._detect_conversation_patterns(
                user_id, conversation_analysis, conversation_history
            )
            patterns.extend(conv_patterns)

            # Detect time-based patterns if we have history
            if conversation_history and len(conversation_history) >= self._min_occurrences:
                time_patterns = await self._detect_time_patterns(
                    user_id, conversation_history
                )
                patterns.extend(time_patterns)

            # Store detected patterns
            for pattern in patterns:
                self._patterns[pattern.pattern_id] = pattern

            logger.info(
                "Detected %d patterns for user %s", len(patterns), user_id
            )
            return patterns

        except Exception as e:
            logger.error("Pattern detection failed: %s", e)
            raise PatternDetectionError(
                f"Pattern detection failed: {e}",
                module="pattern_detector",
                cause=e,
            )

    async def _detect_topic_patterns(
        self,
        user_id: str,
        analysis: ConversationAnalysis,
        history: Optional[List[Dict[str, Any]]] = None,
    ) -> List[DetectedPattern]:
        """Detect recurring topic patterns."""
        patterns: List[DetectedPattern] = []
        current_time = time.time()

        # Initialize topic tracking for user
        if user_id not in self._topic_frequencies:
            self._topic_frequencies[user_id] = {}

        # Track current topics
        for topic in analysis.topics:
            if topic not in self._topic_frequencies[user_id]:
                self._topic_frequencies[user_id][topic] = TopicFrequency(
                    topic=topic,
                    count=0,
                    first_occurrence=current_time,
                )

            freq = self._topic_frequencies[user_id][topic]
            freq.count += 1
            freq.last_occurrence = current_time
            freq.timestamps.append(current_time)

            # Check if this constitutes a pattern
            if freq.count >= self._min_occurrences:
                confidence = self._calculate_topic_confidence(freq)
                if confidence >= self._confidence_threshold:
                    pattern = DetectedPattern(
                        pattern_id=f"topic_{user_id}_{uuid.uuid4().hex[:8]}",
                        user_id=user_id,
                        pattern_type=PatternType.TOPIC_PATTERN.value,
                        title=f"Recurring topic: {topic}",
                        description=f"User frequently discusses {topic}",
                        confidence=confidence,
                        frequency=freq.count,
                        last_occurrence=freq.last_occurrence,
                        first_occurrence=freq.first_occurrence,
                        related_topics=[topic],
                    )
                    patterns.append(pattern)

        return patterns

    def _calculate_topic_confidence(self, freq: TopicFrequency) -> float:
        """Calculate confidence for a topic pattern."""
        # Base confidence from frequency
        freq_confidence = min(1.0, freq.count / 10.0)

        # Recency bonus
        current_time = time.time()
        hours_since_last = (current_time - freq.last_occurrence) / 3600
        recency_bonus = max(0, 0.2 - (hours_since_last * 0.01))

        # Consistency bonus (regular intervals)
        consistency_bonus = 0.0
        if len(freq.timestamps) >= 3:
            intervals = [
                freq.timestamps[i + 1] - freq.timestamps[i]
                for i in range(len(freq.timestamps) - 1)
            ]
            if intervals:
                avg_interval = sum(intervals) / len(intervals)
                if avg_interval > 0:
                    variance = sum((i - avg_interval) ** 2 for i in intervals) / len(intervals)
                    std_dev = variance ** 0.5
                    # Lower std dev = more consistent = higher bonus
                    consistency_bonus = max(0, 0.2 - (std_dev / avg_interval * 0.1))

        return min(1.0, freq_confidence + recency_bonus + consistency_bonus)

    async def _detect_emotion_patterns(
        self,
        user_id: str,
        analysis: ConversationAnalysis,
        history: Optional[List[Dict[str, Any]]] = None,
    ) -> List[DetectedPattern]:
        """Detect recurring emotion patterns."""
        patterns: List[DetectedPattern] = []

        if not analysis.emotional_state:
            return patterns

        # Track emotion occurrences
        emotion_key = f"{user_id}_emotions"
        if emotion_key not in self._time_slots:
            self._time_slots[emotion_key] = []

        current_time = time.time()
        slot = TimeSlot(
            hour=datetime.now().hour,
            day_of_week=datetime.now().weekday(),
            count=1,
        )
        self._time_slots[emotion_key].append(slot)

        # Check for emotion patterns
        if len(self._time_slots[emotion_key]) >= self._min_occurrences:
            # Group by emotion state
            emotion_counts = Counter(
                s.hour for s in self._time_slots[emotion_key]
            )

            for emotion, count in emotion_counts.items():
                if count >= self._min_occurrences:
                    confidence = min(1.0, count / len(self._time_slots[emotion_key]))
                    if confidence >= self._confidence_threshold:
                        pattern = DetectedPattern(
                            pattern_id=f"emotion_{user_id}_{uuid.uuid4().hex[:8]}",
                            user_id=user_id,
                            pattern_type=PatternType.EMOTION_PATTERN.value,
                            title=f"Emotion pattern at hour {emotion}",
                            description=f"User tends to feel {analysis.emotional_state} around hour {emotion}",
                            confidence=confidence,
                            frequency=count,
                            last_occurrence=current_time,
                        )
                        patterns.append(pattern)

        return patterns

    async def _detect_conversation_patterns(
        self,
        user_id: str,
        analysis: ConversationAnalysis,
        history: Optional[List[Dict[str, Any]]] = None,
    ) -> List[DetectedPattern]:
        """Detect conversation behavior patterns."""
        patterns: List[Dict[str, Any]] = []

        # Track conversation timing
        conv_key = f"{user_id}_conversation_timing"
        if conv_key not in self._time_slots:
            self._time_slots[conv_key] = []

        current_time = time.time()
        now = datetime.now()
        slot = TimeSlot(
            hour=now.hour,
            day_of_week=now.weekday(),
            count=1,
        )
        self._time_slots[conv_key].append(slot)

        # Check for timing patterns
        if len(self._time_slots[conv_key]) >= self._min_occurrences:
            # Group by hour
            hour_counts = Counter(s.hour for s in self._time_slots[conv_key])

            for hour, count in hour_counts.items():
                if count >= self._min_occurrences:
                    confidence = min(1.0, count / len(self._time_slots[conv_key]))
                    if confidence >= self._confidence_threshold:
                        pattern = DetectedPattern(
                            pattern_id=f"conv_timing_{user_id}_{uuid.uuid4().hex[:8]}",
                            user_id=user_id,
                            pattern_type=PatternType.CONVERSATION_PATTERN.value,
                            title=f"Conversation timing at hour {hour}",
                            description=f"User tends to converse around hour {hour}",
                            confidence=confidence,
                            frequency=count,
                            last_occurrence=current_time,
                        )
                        patterns.append(pattern)

        # Group by day of week
        day_counts = Counter(s.day_of_week for s in self._time_slots[conv_key])
        for day, count in day_counts.items():
            if count >= self._min_occurrences:
                confidence = min(1.0, count / len(self._time_slots[conv_key]))
                if confidence >= self._confidence_threshold:
                    day_names = [
                        "Monday", "Tuesday", "Wednesday", "Thursday",
                        "Friday", "Saturday", "Sunday"
                    ]
                    pattern = DetectedPattern(
                        pattern_id=f"conv_day_{user_id}_{uuid.uuid4().hex[:8]}",
                        user_id=user_id,
                        pattern_type=PatternType.CONVERSATION_PATTERN.value,
                        title=f"Conversation pattern on {day_names[day]}",
                        description=f"User tends to converse on {day_names[day]}s",
                        confidence=confidence,
                        frequency=count,
                        last_occurrence=current_time,
                    )
                    patterns.append(pattern)

        return patterns

    async def _detect_time_patterns(
        self,
        user_id: str,
        history: List[Dict[str, Any]],
    ) -> List[DetectedPattern]:
        """Detect time-based patterns from conversation history."""
        patterns: List[Dict[str, Any]] = []

        # Analyze conversation timestamps
        timestamps = []
        for turn in history:
            if "timestamp" in turn:
                try:
                    ts = float(turn["timestamp"])
                    timestamps.append(ts)
                except (ValueError, TypeError):
                    continue

        if len(timestamps) < self._min_occurrences:
            return patterns

        # Sort timestamps
        timestamps.sort()

        # Detect daily patterns
        daily_pattern = self._detect_periodic_pattern(
            timestamps, period_seconds=86400  # 24 hours
        )
        if daily_pattern:
            patterns.append(
                DetectedPattern(
                    pattern_id=f"daily_{user_id}_{uuid.uuid4().hex[:8]}",
                    user_id=user_id,
                    pattern_type=PatternType.DAILY_ROUTINE.value,
                    title="Daily conversation routine",
                    description="User tends to converse at similar times each day",
                    confidence=daily_pattern["confidence"],
                    frequency=daily_pattern["count"],
                    last_occurrence=timestamps[-1],
                    first_occurrence=timestamps[0],
                    next_expected=daily_pattern.get("next_expected"),
                )
            )

        # Detect weekly patterns
        weekly_pattern = self._detect_periodic_pattern(
            timestamps, period_seconds=604800  # 7 days
        )
        if weekly_pattern:
            patterns.append(
                DetectedPattern(
                    pattern_id=f"weekly_{user_id}_{uuid.uuid4().hex[:8]}",
                    user_id=user_id,
                    pattern_type=PatternType.WEEKLY_ROUTINE.value,
                    title="Weekly conversation routine",
                    description="User tends to converse at similar times each week",
                    confidence=weekly_pattern["confidence"],
                    frequency=weekly_pattern["count"],
                    last_occurrence=timestamps[-1],
                    first_occurrence=timestamps[0],
                    next_expected=weekly_pattern.get("next_expected"),
                )
            )

        return patterns

    def _detect_periodic_pattern(
        self,
        timestamps: List[float],
        period_seconds: float,
        tolerance_ratio: float = 0.2,
    ) -> Optional[Dict[str, Any]]:
        """
        Detect if timestamps follow a periodic pattern.

        Args:
            timestamps: Sorted list of timestamps
            period_seconds: Expected period in seconds
            tolerance_ratio: Tolerance as ratio of period

        Returns:
            Pattern info dict or None
        """
        if len(timestamps) < self._min_occurrences:
            return None

        tolerance = period_seconds * tolerance_ratio
        match_count = 0
        intervals = []

        for i in range(1, len(timestamps)):
            interval = timestamps[i] - timestamps[i - 1]
            intervals.append(interval)

            # Check if interval matches period (within tolerance)
            if abs(interval - period_seconds) <= tolerance:
                match_count += 1

        if match_count < self._min_occurrences - 1:
            return None

        confidence = min(1.0, match_count / (len(timestamps) - 1))

        # Predict next occurrence
        avg_interval = sum(intervals) / len(intervals) if intervals else period_seconds
        next_expected = timestamps[-1] + avg_interval

        return {
            "confidence": confidence,
            "count": match_count + 1,
            "next_expected": next_expected,
            "avg_interval": avg_interval,
        }

    async def get_patterns(
        self,
        user_id: str,
        pattern_type: Optional[PatternType] = None,
    ) -> List[DetectedPattern]:
        """Get detected patterns for a user."""
        patterns = [
            p for p in self._patterns.values()
            if p.user_id == user_id
        ]

        if pattern_type:
            patterns = [
                p for p in patterns
                if p.pattern_type == pattern_type.value
            ]

        return sorted(patterns, key=lambda p: p.confidence, reverse=True)

    async def get_pattern(self, pattern_id: str) -> Optional[DetectedPattern]:
        """Get a specific pattern by ID."""
        return self._patterns.get(pattern_id)

    async def update_pattern(
        self,
        pattern_id: str,
        additional_occurrences: int = 1,
    ) -> Optional[DetectedPattern]:
        """Update pattern with new occurrences."""
        pattern = self._patterns.get(pattern_id)
        if not pattern:
            return None

        pattern.frequency += additional_occurrences
        pattern.last_occurrence = time.time()

        # Recalculate confidence
        pattern.confidence = min(
            1.0,
            pattern.confidence + (0.05 * additional_occurrences)
        )

        return pattern

    async def prune_patterns(
        self,
        user_id: str,
        max_age_days: int = 90,
        min_confidence: float = 0.3,
    ) -> int:
        """Remove old or low-confidence patterns."""
        cutoff = time.time() - (max_age_days * 24 * 3600)
        to_remove = []

        for pattern_id, pattern in self._patterns.items():
            if (
                pattern.user_id == user_id
                and (
                    pattern.last_occurrence < cutoff
                    or pattern.confidence < min_confidence
                )
            ):
                to_remove.append(pattern_id)

        for pattern_id in to_remove:
            del self._patterns[pattern_id]

        return len(to_remove)

    def get_stats(self) -> Dict[str, Any]:
        """Get pattern detection statistics."""
        return {
            "total_patterns": len(self._patterns),
            "users_tracked": len(set(p.user_id for p in self._patterns.values())),
            "topic_frequencies": len(self._topic_frequencies),
            "time_slot_groups": len(self._time_slots),
        }