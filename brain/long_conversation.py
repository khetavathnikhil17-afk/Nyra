"""
Brain Module — Long Conversation Handler.

Supports conversations exceeding 1000 turns through hierarchical
summarization, segmented processing, and intelligent context management.

Features:
- Hierarchical summary levels (segment -> chapter -> overview)
- Segmented conversation processing
- Token-efficient context assembly
- State preservation across segments
- Automatic segment boundary detection
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from brain.carryover import CarryoverManager, CarryoverState
from brain.interfaces import ConversationTurn, EmotionalState, MemoryItem, UserProfile
from brain.summarizer import ConversationSummarizer, RollingSummary, SegmentSummary
from brain.token_counter import BudgetManager, TokenCounter

logger = logging.getLogger("nyra.brain.long_conversation")


# ============================================================
# Data structures
# ============================================================


@dataclass
class ConversationSegment:
    """A processed segment of conversation."""
    segment_id: int
    start_turn: int
    end_turn: int
    turns: List[ConversationTurn]
    summary: SegmentSummary
    carryover: Optional[CarryoverState]
    processed_at: float = field(default_factory=time.time)

    @property
    def turn_count(self) -> int:
        return self.end_turn - self.start_turn + 1


@dataclass
class ConversationChapter:
    """A chapter (group of segments) in a long conversation."""
    chapter_id: int
    segments: List[ConversationSegment]
    chapter_summary: str
    key_topics: List[str]
    emotional_arc: str
    turn_range: Tuple[int, int]

    @property
    def segment_count(self) -> int:
        return len(self.segments)

    @property
    def turn_count(self) -> int:
        return self.turn_range[1] - self.turn_range[0] + 1


@dataclass
class HierarchicalSummary:
    """Multi-level summary of an entire long conversation."""
    # Level 1: Individual segment summaries
    segments: List[SegmentSummary]
    # Level 2: Chapter summaries (groups of segments)
    chapters: List[ConversationChapter]
    # Level 3: Overall conversation overview
    overview: str
    # Metadata
    total_turns: int
    total_segments: int
    total_chapters: int
    key_topics: List[str]
    relationship_progression: List[str]
    emotional_journey: List[str]

    def to_context_string(self, max_levels: int = 3) -> str:
        """Serialize to compact context string for LLM injection."""
        parts = []

        # Overview (always include)
        if self.overview:
            parts.append(f"Conversation overview: {self.overview}")

        # Key topics
        if self.key_topics:
            parts.append(f"Main topics: {', '.join(self.key_topics[:8])}")

        # Latest chapter summary (if multiple chapters)
        if self.chapters and max_levels >= 2:
            latest_chapter = self.chapters[-1]
            parts.append(f"Recent discussion: {latest_chapter.chapter_summary}")

        # Latest segment summary (if available)
        if self.segments and max_levels >= 1:
            latest_segment = self.segments[-1]
            parts.append(f"Latest context: {latest_segment.summary_text[:200]}")

        # Relationship progression
        if self.relationship_progression:
            parts.append(f"Relationship: {self.relationship_progression[-1]}")

        # Emotional journey
        if self.emotional_journey:
            parts.append(f"Emotional arc: {self.emotional_journey[-1]}")

        # Scale indicator
        parts.append(f"Conversation depth: {self.total_turns} turns across {self.total_chapters} chapters")

        return "\n".join(parts)


@dataclass
class LongConversationMetrics:
    """Metrics for long conversation processing."""
    total_turns: int
    total_segments: int
    total_chapters: int
    original_tokens: int
    compressed_tokens: int
    summary_tokens: int
    compression_ratio: float
    token_efficiency: float
    processing_time_ms: float
    carryover_state_size: int


# ============================================================
# Long Conversation Handler
# ============================================================


class LongConversationHandler:
    """
    Handles conversations exceeding 1000 turns.

    Uses hierarchical summarization:
    - Segments: ~20 turns each, summarized individually
    - Chapters: ~5 segments each, with chapter-level summary
    - Overview: High-level summary of entire conversation

    Maintains carryover state (emotion, personality, relationship)
    across all levels.
    """

    # Segment configuration
    SEGMENT_SIZE: int = 20
    CHAPTER_SIZE: int = 5  # segments per chapter

    # Context budget for long conversation content
    MAX_OVERVIEW_TOKENS: int = 200
    MAX_CHAPTER_SUMMARY_TOKENS: int = 150
    MAX_SEGMENT_SUMMARY_TOKENS: int = 100

    def __init__(
        self,
        summarizer: Optional[ConversationSummarizer] = None,
        carryover_manager: Optional[CarryoverManager] = None,
        budget_manager: Optional[BudgetManager] = None,
    ) -> None:
        self._summarizer = summarizer or ConversationSummarizer()
        self._carryover = carryover_manager or CarryoverManager()
        self._budget_manager = budget_manager or BudgetManager()
        self._counter = self._budget_manager.counter

        # Per-user conversation state
        self._segments: Dict[str, List[ConversationSegment]] = {}
        self._chapters: Dict[str, List[ConversationChapter]] = {}
        self._rolling_summaries: Dict[str, RollingSummary] = {}
        self._turn_buffers: Dict[str, List[ConversationTurn]] = {}

    async def process_turn(
        self,
        user_id: str,
        turn: ConversationTurn,
        emotional_state: Optional[EmotionalState] = None,
        user_profile: Optional[UserProfile] = None,
    ) -> Optional[HierarchicalSummary]:
        """
        Process a new conversation turn.

        Returns a HierarchicalSummary if a segment boundary was crossed,
        None otherwise.
        """
        # Add turn to buffer
        if user_id not in self._turn_buffers:
            self._turn_buffers[user_id] = []
        self._turn_buffers[user_id].append(turn)

        # Check if we need to process a segment
        buffer = self._turn_buffers[user_id]
        if len(buffer) >= self.SEGMENT_SIZE:
            # Process segment
            await self._process_segment(
                user_id, buffer, emotional_state, user_profile,
            )
            self._turn_buffers[user_id] = []

            # Return updated hierarchical summary
            return await self.get_hierarchical_summary(user_id)

        return None

    async def process_remaining(self, user_id: str) -> None:
        """Process any remaining turns in the buffer."""
        buffer = self._turn_buffers.get(user_id, [])
        if buffer:
            await self._process_segment(user_id, buffer, None, None)
            self._turn_buffers[user_id] = []

    async def get_hierarchical_summary(
        self, user_id: str,
    ) -> HierarchicalSummary:
        """Get the current hierarchical summary for a user."""
        segments = self._segments.get(user_id, [])
        chapters = self._chapters.get(user_id, [])

        # Compute totals
        total_turns = sum(s.turn_count for s in segments)
        total_segments = len(segments)
        total_chapters = len(chapters)

        # Merge all topics
        all_topics: List[str] = []
        for seg in segments:
            for topic in seg.summary.key_topics:
                if topic not in all_topics:
                    all_topics.append(topic)
        all_topics = all_topics[-15:]

        # Merge relationship progression
        relationship_progression: List[str] = []
        for seg in segments:
            if seg.carryover and seg.carryover.relationship:
                phase = seg.carryover.relationship.phase
                if not relationship_progression or relationship_progression[-1] != phase:
                    relationship_progression.append(phase)

        # Merge emotional journey
        emotional_journey: List[str] = []
        for seg in segments:
            if seg.summary.emotional_arc and seg.summary.emotional_arc != "neutral":
                emotional_journey.append(seg.summary.emotional_arc)
        emotional_journey = emotional_journey[-5:]

        # Generate overview
        overview = self._generate_overview(segments, chapters, total_turns)

        return HierarchicalSummary(
            segments=[s.summary for s in segments],
            chapters=chapters,
            overview=overview,
            total_turns=total_turns,
            total_segments=total_segments,
            total_chapters=total_chapters,
            key_topics=all_topics,
            relationship_progression=relationship_progression,
            emotional_journey=emotional_journey,
        )

    async def get_context_string(
        self, user_id: str, token_budget: int = 2000,
    ) -> str:
        """Get a token-efficient context string for LLM injection."""
        summary = await self.get_hierarchical_summary(user_id)

        # Start with overview (highest priority)
        parts = []
        overview_tokens = self._counter.count_tokens(summary.overview)
        if overview_tokens <= token_budget * 0.3:
            parts.append(f"Conversation overview: {summary.overview}")
            token_budget -= overview_tokens

        # Add key topics
        topics_str = f"Main topics: {', '.join(summary.key_topics[:6])}"
        topics_tokens = self._counter.count_tokens(topics_str)
        if topics_tokens <= token_budget * 0.2:
            parts.append(topics_str)
            token_budget -= topics_tokens

        # Add latest chapter summary
        if summary.chapters and token_budget > 200:
            latest = summary.chapters[-1]
            chapter_str = f"Recent discussion: {latest.chapter_summary[:150]}"
            chapter_tokens = self._counter.count_tokens(chapter_str)
            if chapter_tokens <= token_budget * 0.3:
                parts.append(chapter_str)
                token_budget -= chapter_tokens

        # Add relationship context
        if summary.relationship_progression and token_budget > 100:
            rel_str = f"Relationship: {summary.relationship_progression[-1]}"
            parts.append(rel_str)

        # Scale indicator
        parts.append(f"Context: {summary.total_turns} turns across {summary.total_chapters} chapters")

        return "\n".join(parts)

    def get_metrics(self, user_id: str) -> LongConversationMetrics:
        """Compute metrics for a user's long conversation."""
        segments = self._segments.get(user_id, [])
        chapters = self._chapters.get(user_id, [])

        total_turns = sum(s.turn_count for s in segments)
        total_tokens = sum(s.summary.token_count for s in segments)
        summary_tokens = sum(
            len(c.chapter_summary) // 4 for c in chapters
        )

        # Estimate original tokens (rough: 50 tokens per turn)
        original_tokens = total_turns * 50
        compressed_tokens = total_tokens + summary_tokens

        compression_ratio = compressed_tokens / original_tokens if original_tokens > 0 else 1.0
        token_efficiency = 1.0 - compression_ratio

        return LongConversationMetrics(
            total_turns=total_turns,
            total_segments=len(segments),
            total_chapters=len(chapters),
            original_tokens=original_tokens,
            compressed_tokens=compressed_tokens,
            summary_tokens=summary_tokens,
            compression_ratio=compression_ratio,
            token_efficiency=token_efficiency,
            processing_time_ms=0.0,
            carryover_state_size=0,
        )

    # ----------------------------------------------------------
    # Internal processing
    # ----------------------------------------------------------

    async def _process_segment(
        self,
        user_id: str,
        turns: List[ConversationTurn],
        emotional_state: Optional[EmotionalState],
        user_profile: Optional[UserProfile],
    ) -> None:
        """Process a segment of turns."""
        segment_id = len(self._segments.get(user_id, []))
        start_turn = sum(s.turn_count for s in self._segments.get(user_id, []))

        # Summarize segment
        summary = await self._summarizer.summarize_segment(
            turns, segment_id, start_turn,
        )

        # Extract carryover state
        carryover = await self._carryover.extract_from_context(
            user_id,
            emotional_state=emotional_state,
            user_profile=user_profile,
            conversation_history=turns,
        )

        # Create segment
        segment = ConversationSegment(
            segment_id=segment_id,
            start_turn=start_turn,
            end_turn=start_turn + len(turns) - 1,
            turns=turns,
            summary=summary,
            carryover=carryover,
        )

        # Store segment
        if user_id not in self._segments:
            self._segments[user_id] = []
        self._segments[user_id].append(segment)

        # Update rolling summary
        rolling = self._rolling_summaries.get(user_id)
        rolling = await self._summarizer.update_rolling_summary(rolling, summary)
        self._rolling_summaries[user_id] = rolling

        # Check if we need to create a chapter
        segments = self._segments[user_id]
        if len(segments) % self.CHAPTER_SIZE == 0:
            await self._create_chapter(user_id)

        logger.debug(
            "Processed segment %d for %s (%d turns, %d tokens)",
            segment_id, user_id, len(turns), summary.token_count,
        )

    async def _create_chapter(self, user_id: str) -> None:
        """Create a chapter from recent segments."""
        segments = self._segments.get(user_id, [])
        if not segments:
            return

        chapter_id = len(self._chapters.get(user_id, []))
        start_idx = chapter_id * self.CHAPTER_SIZE
        end_idx = min(start_idx + self.CHAPTER_SIZE, len(segments))

        chapter_segments = segments[start_idx:end_idx]
        if not chapter_segments:
            return

        # Generate chapter summary
        summaries = [s.summary.summary_text for s in chapter_segments]
        chapter_summary = ". ".join(summaries)[:300]

        # Merge topics
        all_topics: List[str] = []
        for seg in chapter_segments:
            for topic in seg.summary.key_topics:
                if topic not in all_topics:
                    all_topics.append(topic)

        # Emotional arc
        arcs = [s.summary.emotional_arc for s in chapter_segments if s.summary.emotional_arc != "neutral"]
        emotional_arc = " -> ".join(arcs[:3]) if arcs else "neutral"

        # Turn range
        start_turn = chapter_segments[0].start_turn
        end_turn = chapter_segments[-1].end_turn

        chapter = ConversationChapter(
            chapter_id=chapter_id,
            segments=chapter_segments,
            chapter_summary=chapter_summary,
            key_topics=all_topics[:5],
            emotional_arc=emotional_arc,
            turn_range=(start_turn, end_turn),
        )

        if user_id not in self._chapters:
            self._chapters[user_id] = []
        self._chapters[user_id].append(chapter)

        logger.debug(
            "Created chapter %d for %s (%d segments)",
            chapter_id, user_id, len(chapter_segments),
        )

    def _generate_overview(
        self,
        segments: List[ConversationSegment],
        chapters: List[ConversationChapter],
        total_turns: int,
    ) -> str:
        """Generate a high-level overview of the conversation."""
        if not segments:
            return "No conversation history."

        # Key topics across all segments
        all_topics: List[str] = []
        for seg in segments:
            for topic in seg.summary.key_topics:
                if topic not in all_topics:
                    all_topics.append(topic)

        # Relationship progression
        phases = []
        for seg in segments:
            if seg.carryover and seg.carryover.relationship:
                phase = seg.carryover.relationship.phase
                if not phases or phases[-1] != phase:
                    phases.append(phase)

        # Build overview
        parts = []
        parts.append(f"A conversation spanning {total_turns} turns")

        if all_topics:
            parts.append(f"covering topics: {', '.join(all_topics[:5])}")

        if phases:
            parts.append(f"relationship evolved through: {' -> '.join(phases)}")

        if chapters:
            parts.append(f"organized into {len(chapters)} chapters")

        return ". ".join(parts) + "."

    # ----------------------------------------------------------
    # State management
    # ----------------------------------------------------------

    def clear_user(self, user_id: str) -> None:
        """Clear all state for a user."""
        self._segments.pop(user_id, None)
        self._chapters.pop(user_id, None)
        self._rolling_summaries.pop(user_id, None)
        self._turn_buffers.pop(user_id, None)

    def get_segment_count(self, user_id: str) -> int:
        """Get the number of processed segments for a user."""
        return len(self._segments.get(user_id, []))

    def get_total_turns(self, user_id: str) -> int:
        """Get total processed turns for a user."""
        return sum(s.turn_count for s in self._segments.get(user_id, []))
