"""
Brain Module — Conversation Summarizer.

Provides incremental and rolling conversation summarization for
long-conversation support. Summarizes conversation segments and
maintains a hierarchical summary structure.

Features:
- Extractive summarization (key sentence selection)
- Incremental rolling summary updates
- Topic tracking across segments
- Emotional arc extraction
- Token-efficient summary format
"""

from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from brain.interfaces import ConversationTurn
from brain.token_counter import TokenCounter

logger = logging.getLogger("nyra.brain.summarizer")


# ============================================================
# Data structures
# ============================================================


@dataclass
class SegmentSummary:
    """Summary of a conversation segment (chunk of turns)."""
    segment_id: int
    start_turn: int
    end_turn: int
    summary_text: str
    key_topics: List[str]
    emotional_arc: str  # e.g., "neutral -> excited -> calm"
    participant_sentiment: Dict[str, float]  # role -> avg sentiment
    important_facts: List[str]
    turn_count: int
    token_count: int
    created_at: float = field(default_factory=time.time)

    def to_context_string(self) -> str:
        """Serialize to compact context string."""
        parts = [self.summary_text]
        if self.key_topics:
            parts.append(f"Topics: {', '.join(self.key_topics)}")
        if self.emotional_arc and self.emotional_arc != "neutral":
            parts.append(f"Emotional arc: {self.emotional_arc}")
        if self.important_facts:
            parts.append("Key facts: " + "; ".join(self.important_facts[:3]))
        return " | ".join(parts)


@dataclass
class RollingSummary:
    """Maintains a rolling summary across the entire conversation."""
    overall_summary: str
    segments: List[SegmentSummary]
    total_turns: int
    total_tokens: int
    key_topics_all: List[str]
    relationship_progression: List[str]
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)

    @property
    def segment_count(self) -> int:
        return len(self.segments)

    def to_context_string(self) -> str:
        """Serialize to compact context string for LLM injection."""
        parts = []
        if self.overall_summary:
            parts.append(f"Conversation summary: {self.overall_summary}")
        if self.key_topics_all:
            parts.append(f"Topics discussed: {', '.join(self.key_topics_all[:10])}")
        if self.relationship_progression:
            latest = self.relationship_progression[-1]
            parts.append(f"Relationship note: {latest}")
        parts.append(f"Total conversation length: {self.total_turns} turns")
        return "\n".join(parts)


# ============================================================
# Summarizer
# ============================================================


class ConversationSummarizer:
    """
    Summarizes conversation segments for long-conversation support.

    Uses extractive summarization (key sentence selection) with
    rule-based topic extraction and emotional arc tracking.
    """

    # Segment size in turns
    SEGMENT_SIZE: int = 20
    # Max tokens per segment summary
    MAX_SUMMARY_TOKENS: int = 150
    # Max tokens for overall rolling summary
    MAX_OVERALL_SUMMARY_TOKENS: int = 300

    # Topic detection keywords
    _TOPIC_KEYWORDS: Dict[str, List[str]] = {
        "work": ["work", "job", "office", "meeting", "deadline", "project", "boss", "colleague", "career"],
        "family": ["family", "mom", "dad", "brother", "sister", "parents", "sibling", "relative"],
        "health": ["health", "doctor", "sick", "cold", "fever", "pain", "medicine", "hospital", "exercise"],
        "relationship": ["love", "relationship", "together", "miss", "heart", "feelings", "trust", "us"],
        "food": ["food", "eat", "dinner", "lunch", "breakfast", "cook", "recipe", "restaurant", "hungry"],
        "travel": ["travel", "trip", "vacation", "flight", "hotel", "visit", "explore", "adventure"],
        "music": ["music", "song", "album", "concert", "band", "play", "guitar", "piano", "listen"],
        "movies": ["movie", "film", "watch", "show", "series", "netflix", "theater", "episode"],
        "weather": ["weather", "rain", "sun", "cold", "hot", "storm", "cloudy", "temperature"],
        "emotions": ["feel", "feeling", "emotion", "happy", "sad", "angry", "excited", "scared", "love"],
        "future": ["future", "plan", "goal", "dream", "hope", "want", "going to", "someday"],
        "past": ["remember", "used to", "back then", "ago", "history", "before", "remind"],
        "daily": ["today", "morning", "afternoon", "evening", "night", "day", "woke", "bed"],
    }

    # Emotional arc keywords
    _EMOTION_WORDS: Dict[str, float] = {
        "happy": 0.8, "excited": 0.9, "love": 0.9, "great": 0.7, "amazing": 0.8,
        "wonderful": 0.8, "fantastic": 0.8, "awesome": 0.7, "joy": 0.9, "grateful": 0.7,
        "sad": -0.7, "angry": -0.8, "upset": -0.6, "frustrated": -0.5, "annoyed": -0.4,
        "disappointed": -0.6, "worried": -0.5, "scared": -0.6, "anxious": -0.5, "stressed": -0.5,
        "hate": -0.9, "terrible": -0.8, "awful": -0.8, "horrible": -0.8, "miserable": -0.8,
        "fine": 0.1, "okay": 0.0, "alright": 0.1, "neutral": 0.0, "normal": 0.0,
        "tired": -0.3, "bored": -0.2, "calm": 0.2, "peaceful": 0.3, "relaxed": 0.3,
    }

    def __init__(self, segment_size: int = 20) -> None:
        self._segment_size = segment_size
        self._counter = TokenCounter()

    async def summarize_segment(
        self,
        turns: List[ConversationTurn],
        segment_id: int,
        start_turn: int,
    ) -> SegmentSummary:
        """
        Summarize a segment of conversation turns.

        Uses extractive summarization: selects the most important
        sentences based on keyword density and position.
        """
        if not turns:
            return SegmentSummary(
                segment_id=segment_id,
                start_turn=start_turn,
                end_turn=start_turn,
                summary_text="No conversation in this segment.",
                key_topics=[],
                emotional_arc="neutral",
                participant_sentiment={},
                important_facts=[],
                turn_count=0,
                token_count=0,
            )

        # Extract content from turns
        contents = []
        for turn in turns:
            content = getattr(turn, "content", "") if hasattr(turn, "content") else ""
            if not content and isinstance(turn, dict):
                content = turn.get("content", "")
            if content:
                contents.append(content)

        full_text = " ".join(contents)

        # Extract key topics
        key_topics = self._extract_topics(full_text)

        # Extract emotional arc
        emotional_arc = self._extract_emotional_arc(contents)

        # Compute participant sentiment
        sentiment = self._compute_sentiment(turns)

        # Extract important facts
        important_facts = self._extract_facts(contents)

        # Generate extractive summary
        summary_text = self._extractive_summary(contents, key_topics)

        # Count tokens
        token_count = self._counter.count_tokens(summary_text)

        return SegmentSummary(
            segment_id=segment_id,
            start_turn=start_turn,
            end_turn=start_turn + len(turns) - 1,
            summary_text=summary_text,
            key_topics=key_topics,
            emotional_arc=emotional_arc,
            participant_sentiment=sentiment,
            important_facts=important_facts,
            turn_count=len(turns),
            token_count=token_count,
        )

    async def update_rolling_summary(
        self,
        existing: Optional[RollingSummary],
        new_segment: SegmentSummary,
    ) -> RollingSummary:
        """
        Update rolling summary with a new segment.

        Merges the new segment summary into the existing rolling summary,
        maintaining a compact representation.
        """
        if existing is None:
            return RollingSummary(
                overall_summary=new_segment.summary_text,
                segments=[new_segment],
                total_turns=new_segment.turn_count,
                total_tokens=new_segment.token_count,
                key_topics_all=new_segment.key_topics,
                relationship_progression=self._extract_relationship_notes(new_segment),
            )

        # Merge segments
        segments = existing.segments + [new_segment]

        # Merge topics (deduplicated, ordered by recency)
        all_topics = list(existing.key_topics_all)
        for topic in new_segment.key_topics:
            if topic not in all_topics:
                all_topics.append(topic)
        # Keep top 15 topics
        all_topics = all_topics[-15:]

        # Update overall summary (keep it compact)
        overall_summary = self._merge_summaries(
            existing.overall_summary,
            new_segment.summary_text,
        )

        # Update relationship progression
        relationship = list(existing.relationship_progression)
        new_notes = self._extract_relationship_notes(new_segment)
        relationship.extend(new_notes)
        relationship = relationship[-10:]  # Keep last 10

        total_turns = existing.total_turns + new_segment.turn_count
        total_tokens = existing.total_tokens + new_segment.token_count

        return RollingSummary(
            overall_summary=overall_summary,
            segments=segments,
            total_turns=total_turns,
            total_tokens=total_tokens,
            key_topics_all=all_topics,
            relationship_progression=relationship,
            updated_at=time.time(),
        )

    # ----------------------------------------------------------
    # Topic extraction
    # ----------------------------------------------------------

    def _extract_topics(self, text: str) -> List[str]:
        """Extract topics from text using keyword matching."""
        text_lower = text.lower()
        topic_scores: Dict[str, int] = {}

        for topic, keywords in self._TOPIC_KEYWORDS.items():
            score = 0
            for kw in keywords:
                if kw in text_lower:
                    score += 1
            if score > 0:
                topic_scores[topic] = score

        # Return topics sorted by score
        sorted_topics = sorted(topic_scores.items(), key=lambda x: x[1], reverse=True)
        return [t[0] for t in sorted_topics[:5]]

    # ----------------------------------------------------------
    # Emotional arc
    # ----------------------------------------------------------

    def _extract_emotional_arc(self, contents: List[str]) -> str:
        """Extract emotional arc from a sequence of messages."""
        if not contents:
            return "neutral"

        emotions = []
        for content in contents:
            score = self._score_emotion(content)
            if score > 0.3:
                emotions.append("positive")
            elif score < -0.3:
                emotions.append("negative")
            else:
                emotions.append("neutral")

        if not emotions:
            return "neutral"

        # Simplify: detect transitions
        arc_parts = []
        prev = emotions[0]
        arc_parts.append(prev)
        for emotion in emotions[1:]:
            if emotion != prev:
                arc_parts.append(f"-> {emotion}")
                prev = emotion

        return " ".join(arc_parts[:5])  # Max 5 transitions

    def _score_emotion(self, text: str) -> float:
        """Score emotional valence of text."""
        text_lower = text.lower()
        words = re.findall(r"[a-z]+", text_lower)

        score = 0.0
        count = 0
        for word in words:
            if word in self._EMOTION_WORDS:
                score += self._EMOTION_WORDS[word]
                count += 1

        return score / count if count > 0 else 0.0

    # ----------------------------------------------------------
    # Sentiment
    # ----------------------------------------------------------

    def _compute_sentiment(
        self, turns: List[ConversationTurn],
    ) -> Dict[str, float]:
        """Compute average sentiment per participant."""
        role_scores: Dict[str, List[float]] = {}

        for turn in turns:
            role = getattr(turn, "role", "unknown") if hasattr(turn, "role") else "unknown"
            content = getattr(turn, "content", "") if hasattr(turn, "content") else ""
            if not content and isinstance(turn, dict):
                role = turn.get("role", "unknown")
                content = turn.get("content", "")

            if content:
                score = self._score_emotion(content)
                if role not in role_scores:
                    role_scores[role] = []
                role_scores[role].append(score)

        return {
            role: sum(scores) / len(scores) if scores else 0.0
            for role, scores in role_scores.items()
        }

    # ----------------------------------------------------------
    # Fact extraction
    # ----------------------------------------------------------

    def _extract_facts(self, contents: List[str]) -> List[str]:
        """Extract important facts from messages."""
        facts = []
        for content in contents:
            # Look for factual statements
            if any(kw in content.lower() for kw in [
                "my name is", "i am", "i work", "i live", "i have",
                "my favorite", "i love", "i hate", "i need", "i want",
                "remember that", "don't forget", "important",
            ]):
                # Truncate long facts
                fact = content[:150].strip()
                if fact and fact not in facts:
                    facts.append(fact)

        return facts[:5]  # Max 5 facts

    # ----------------------------------------------------------
    # Extractive summarization
    # ----------------------------------------------------------

    def _extractive_summary(
        self, contents: List[str], topics: List[str],
    ) -> str:
        """
        Generate extractive summary by selecting key sentences.

        Prioritizes:
        1. Sentences with topic keywords
        2. Sentences with emotional content
        3. Longer, more informative sentences
        4. Position (first and last sentences)
        """
        if not contents:
            return ""

        # Split into sentences
        sentences = []
        for content in contents:
            # Split on sentence boundaries
            sents = re.split(r'[.!?]+', content)
            for sent in sents:
                sent = sent.strip()
                if len(sent) > 10:  # Skip very short fragments
                    sentences.append(sent)

        if not sentences:
            # Fallback: use raw content
            return " ".join(contents)[:300]

        # Score sentences
        scored = []
        for i, sent in enumerate(sentences):
            score = 0.0
            sent_lower = sent.lower()

            # Topic keyword boost
            for topic in topics:
                if topic in sent_lower:
                    score += 2.0

            # Emotional content boost
            emotion_score = abs(self._score_emotion(sent))
            score += emotion_score * 1.5

            # Position boost (first and last)
            if i == 0 or i == len(sentences) - 1:
                score += 1.0

            # Length preference (medium length preferred)
            words = len(sent.split())
            if 5 <= words <= 30:
                score += 0.5

            scored.append((score, i, sent))

        # Select top sentences (by score, maintaining order)
        scored.sort(key=lambda x: (-x[0], x[1]))
        selected = scored[:5]
        selected.sort(key=lambda x: x[1])  # Restore order

        summary = ". ".join(s[2] for s in selected)
        return summary[:300]  # Cap length

    # ----------------------------------------------------------
    # Summary merging
    # ----------------------------------------------------------

    def _merge_summaries(self, old: str, new: str) -> str:
        """Merge two summaries into a compact combined summary."""
        if not old:
            return new
        if not new:
            return old

        # Simple merge: combine and truncate
        combined = f"{old}. {new}"

        # Keep within token limit
        max_chars = self.MAX_OVERALL_SUMMARY_TOKENS * 4
        if len(combined) > max_chars:
            combined = combined[:max_chars]
            # Truncate at word boundary
            last_space = combined.rfind(" ")
            if last_space > max_chars * 0.8:
                combined = combined[:last_space]

        return combined

    # ----------------------------------------------------------
    # Relationship extraction
    # ----------------------------------------------------------

    def _extract_relationship_notes(self, segment: SegmentSummary) -> List[str]:
        """Extract relationship-relevant notes from a segment."""
        notes = []
        for fact in segment.important_facts:
            if any(kw in fact.lower() for kw in [
                "love", "miss", "together", "relationship", "trust",
                "feel", "heart", "us", "we", "our",
            ]):
                notes.append(fact[:100])
        return notes[:3]
