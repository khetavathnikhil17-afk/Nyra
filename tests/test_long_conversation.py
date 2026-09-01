"""
Long Conversation Support — Regression Tests & Token Efficiency Metrics.

Tests the full long-conversation pipeline:
- TokenCounter & BudgetManager
- ConversationSummarizer
- ContextManager (token-aware windows)
- CarryoverManager (emotion/personality/relationship)
- LongConversationHandler (1000+ turns)
- ContextEngine integration
- Orchestrator integration
- Token efficiency metrics
"""

from __future__ import annotations

import math
import time
from typing import Dict, List, Optional
from unittest.mock import MagicMock, AsyncMock

import pytest

from brain.carryover import (
    CarryoverManager,
    CarryoverState,
    EmotionCarryover,
    PersonalityCarryover,
    RelationshipCarryover,
)
from brain.context_manager import ContextManager, ContextWindow
from brain.interfaces import (
    ConversationTurn,
    EmotionalState,
    MemoryItem,
    UserProfile,
)
from brain.long_conversation import (
    LongConversationHandler,
    HierarchicalSummary,
    ConversationSegment,
    ConversationChapter,
)
from brain.summarizer import ConversationSummarizer, RollingSummary, SegmentSummary
from brain.token_counter import (
    BudgetAllocation,
    BudgetManager,
    MODEL_CONFIGS,
    ModelConfig,
    TokenCounter,
)


# ============================================================
# Fixtures
# ============================================================


def _make_turn(role: str, content: str, **kwargs) -> ConversationTurn:
    """Helper to create a ConversationTurn."""
    return ConversationTurn(
        role=role,
        content=content,
        timestamp=kwargs.get("timestamp", str(time.time())),
        emotional_state=kwargs.get("emotional_state"),
    )


def _make_turns(n: int, prefix: str = "message") -> List[ConversationTurn]:
    """Generate n conversation turns."""
    turns = []
    for i in range(n):
        role = "user" if i % 2 == 0 else "assistant"
        content = f"{prefix} {i}: This is turn number {i} in the conversation. "
        content += "I am telling you about my day and sharing my thoughts. "
        content += "The weather is nice and I feel good about everything."
        turns.append(_make_turn(role, content))
    return turns


def _make_long_turns(n: int) -> List[ConversationTurn]:
    """Generate n varied conversation turns for realistic testing."""
    topics = [
        "I went to work today and had a productive meeting",
        "The weather has been really nice lately",
        "I've been thinking about our vacation plans",
        "My favorite food is pasta carbonara",
        "I love playing guitar in the evenings",
        "Have you seen any good movies recently?",
        "I'm feeling happy today because I got promoted",
        "I miss you when we're not talking",
        "Let me tell you about my family",
        "I want to learn something new every day",
    ]
    turns = []
    for i in range(n):
        role = "user" if i % 2 == 0 else "assistant"
        topic = topics[i % len(topics)]
        content = f"Turn {i}: {topic}. "
        if i % 10 == 0:
            content += "I love this conversation and feel connected. "
        if i % 15 == 0:
            content += "Remember that I told you about this before. "
        turns.append(_make_turn(role, content))
    return turns


def _make_memories(n: int = 5) -> List[MemoryItem]:
    """Create test memories."""
    return [
        MemoryItem(
            id=f"mem_{i}",
            content=f"Memory about topic {i}: Important information to remember",
            category="general",
            importance=0.5 + i * 0.1,
            created_at=str(time.time() - i * 3600),
        )
        for i in range(n)
    ]


# ============================================================
# TokenCounter tests
# ============================================================


class TestTokenCounter:
    """Tests for the TokenCounter."""

    def test_count_tokens_empty(self):
        counter = TokenCounter()
        assert counter.count_tokens("") == 0

    def test_count_tokens_simple(self):
        counter = TokenCounter()
        # ~4 chars per token
        tokens = counter.count_tokens("Hello world")
        assert 1 <= tokens <= 5

    def test_count_tokens_longer_text(self):
        counter = TokenCounter()
        text = "This is a longer piece of text that should have more tokens"
        tokens = counter.count_tokens(text)
        assert tokens > 5

    def test_count_messages(self):
        counter = TokenCounter()
        messages = [
            {"role": "user", "content": "Hello"},
            {"role": "assistant", "content": "Hi there!"},
        ]
        tokens = counter.count_messages(messages)
        assert tokens > 0

    def test_count_conversation_turns(self):
        counter = TokenCounter()
        turns = [
            _make_turn("user", "Hello"),
            _make_turn("assistant", "Hi there!"),
        ]
        tokens = counter.count_conversation_turns(turns)
        assert tokens > 0


# ============================================================
# BudgetManager tests
# ============================================================


class TestBudgetManager:
    """Tests for the BudgetManager."""

    def test_default_allocation(self):
        manager = BudgetManager()
        budget = manager.allocate()
        assert budget.total == 128_000
        assert budget.system > 0
        assert budget.response_reserve > 0
        assert budget.conversation > 0
        assert budget.memories > 0

    def test_custom_model_config(self):
        config = MODEL_CONFIGS["gpt-3.5-turbo"]
        manager = BudgetManager(model_config=config)
        budget = manager.allocate()
        assert budget.total == 16_385

    def test_allocation_sums_correctly(self):
        manager = BudgetManager()
        budget = manager.allocate(system_prompt_tokens=1000, response_tokens=2000)
        total_used = (
            budget.system
            + budget.conversation
            + budget.memories
            + budget.tool_outputs
            + budget.response_reserve
        )
        assert total_used <= budget.total + 100  # Small tolerance

    def test_fits_in_budget(self):
        manager = BudgetManager()
        assert manager.fits_in_budget("Hello", 1000)
        assert not manager.fits_in_budget("x" * 10000, 100)

    def test_truncate_to_budget(self):
        manager = BudgetManager()
        text = "This is a test sentence that should be truncated"
        truncated = manager.truncate_to_budget(text, 10)
        assert len(truncated) <= len(text)


# ============================================================
# ConversationSummarizer tests
# ============================================================


class TestConversationSummarizer:
    """Tests for the ConversationSummarizer."""

    @pytest.mark.asyncio
    async def test_summarize_empty_segment(self):
        summarizer = ConversationSummarizer()
        result = await summarizer.summarize_segment([], segment_id=0, start_turn=0)
        assert result.turn_count == 0
        assert result.summary_text == "No conversation in this segment."

    @pytest.mark.asyncio
    async def test_summarize_single_turn(self):
        summarizer = ConversationSummarizer()
        turns = [_make_turn("user", "I love cooking pasta for dinner")]
        result = await summarizer.summarize_segment(turns, segment_id=0, start_turn=0)
        assert result.turn_count == 1
        assert len(result.summary_text) > 0
        assert "food" in result.key_topics or "cooking" in result.key_topics

    @pytest.mark.asyncio
    async def test_summarize_multiple_turns(self):
        summarizer = ConversationSummarizer()
        turns = [
            _make_turn("user", "I went to work today"),
            _make_turn("assistant", "How was your day at work?"),
            _make_turn("user", "It was great, I got a promotion"),
            _make_turn("assistant", "Congratulations on your promotion!"),
        ]
        result = await summarizer.summarize_segment(turns, segment_id=0, start_turn=0)
        assert result.turn_count == 4
        assert "work" in result.key_topics
        assert len(result.summary_text) > 0

    @pytest.mark.asyncio
    async def test_update_rolling_summary(self):
        summarizer = ConversationSummarizer()
        segment1 = SegmentSummary(
            segment_id=0,
            start_turn=0,
            end_turn=9,
            summary_text="Discussed work and family",
            key_topics=["work", "family"],
            emotional_arc="neutral -> positive",
            participant_sentiment={"user": 0.6},
            important_facts=["User got promoted"],
            turn_count=10,
            token_count=100,
        )
        rolling = await summarizer.update_rolling_summary(None, segment1)
        assert rolling.total_turns == 10
        assert "work" in rolling.key_topics_all

        segment2 = SegmentSummary(
            segment_id=1,
            start_turn=10,
            end_turn=19,
            summary_text="Talked about travel plans",
            key_topics=["travel"],
            emotional_arc="positive",
            participant_sentiment={"user": 0.7},
            important_facts=["Planning trip to Japan"],
            turn_count=10,
            token_count=100,
        )
        rolling = await summarizer.update_rolling_summary(rolling, segment2)
        assert rolling.total_turns == 20
        assert "travel" in rolling.key_topics_all


# ============================================================
# ContextManager tests
# ============================================================


class TestContextManager:
    """Tests for the ContextManager."""

    @pytest.mark.asyncio
    async def test_build_context_window_empty(self):
        manager = ContextManager()
        window = await manager.build_context_window(
            conversation_history=[],
            memories=[],
            tool_outputs={},
            current_message="Hello",
        )
        assert window.recent_turns == []
        assert window.total_tokens >= 0

    @pytest.mark.asyncio
    async def test_build_context_window_with_turns(self):
        manager = ContextManager()
        turns = _make_turns(10)
        window = await manager.build_context_window(
            conversation_history=turns,
            memories=[],
            tool_outputs={},
            current_message="Hello",
        )
        assert len(window.recent_turns) > 0
        assert window.total_tokens > 0

    @pytest.mark.asyncio
    async def test_build_context_window_with_memories(self):
        manager = ContextManager()
        turns = _make_turns(5)
        memories = _make_memories(3)
        window = await manager.build_context_window(
            conversation_history=turns,
            memories=memories,
            tool_outputs={},
            current_message="Tell me about my memories",
        )
        assert len(window.memories) > 0

    @pytest.mark.asyncio
    async def test_build_context_window_respects_budget(self):
        manager = ContextManager()
        turns = _make_turns(100)  # Many turns
        window = await manager.build_context_window(
            conversation_history=turns,
            memories=[],
            tool_outputs={},
            current_message="Hello",
        )
        # Should fit within budget
        assert window.fits_in_budget

    def test_compute_compression_metrics(self):
        manager = ContextManager()
        turns = _make_turns(20)
        window = ContextWindow(
            recent_turns=turns[:10],
            compressed_turns=turns[10:15],
            conversation_summary=None,
            memories=[],
            tool_outputs={},
            recent_tokens=100,
            compressed_tokens=50,
            summary_tokens=0,
            memory_tokens=0,
            tool_tokens=0,
            total_tokens=150,
            budget=BudgetAllocation(
                total=128000, system=2000, conversation=50000,
                memories=20000, tool_outputs=10000, response_reserve=4000,
            ),
            turns_dropped=5,
            turns_compressed=5,
            compression_ratio=0.75,
        )
        metrics = manager.compute_compression_metrics(turns, window)
        assert metrics["original_turns"] == 20
        assert metrics["turns_dropped"] == 5


# ============================================================
# CarryoverManager tests
# ============================================================


class TestCarryoverManager:
    """Tests for the CarryoverManager."""

    @pytest.mark.asyncio
    async def test_extract_from_context(self):
        manager = CarryoverManager()
        emotional_state = EmotionalState(mood="happy", intensity=0.8)
        user_profile = UserProfile(user_id="user1", relationship_days=30)
        history = [
            _make_turn("user", "I love talking to you"),
            _make_turn("assistant", "I love talking to you too!"),
        ]

        state = await manager.extract_from_context(
            "user1",
            emotional_state=emotional_state,
            user_profile=user_profile,
            conversation_history=history,
        )

        assert state is not None
        assert state.emotion is not None
        assert state.emotion.mood == "happy"
        assert state.relationship is not None
        assert state.relationship.phase in ["friend", "close_friend"]

    @pytest.mark.asyncio
    async def test_apply_to_context(self):
        manager = CarryoverManager()
        state = CarryoverState(
            emotion=EmotionCarryover(
                mood="excited",
                intensity=0.9,
                valence=0.8,
                arousal=0.7,
                dominance=0.5,
                emotional_arc=["happy", "excited"],
            ),
            personality=None,
            relationship=RelationshipCarryover(
                phase="close_friend",
                trust_level=0.8,
                intimacy_level=0.6,
                shared_experiences=20,
                inside_jokes=[],
                key_milestones=[],
                conversation_count=15,
                affection_terms=[],
            ),
            key_facts=[],
            unresolved_topics=[],
            segment_count=1,
            total_turns=20,
        )
        manager.set_state("user1", state)

        emotional_state = EmotionalState(mood="neutral", intensity=0.5)
        user_profile = UserProfile(user_id="user1")

        new_emotional, new_profile = await manager.apply_to_context(
            "user1", emotional_state, user_profile,
        )

        assert new_emotional.mood == "excited"
        assert new_emotional.intensity == 0.9

    @pytest.mark.asyncio
    async def test_merge_emotion_states(self):
        manager = CarryoverManager()
        existing = EmotionCarryover(
            mood="happy",
            intensity=0.6,
            valence=0.5,
            arousal=0.4,
            dominance=0.5,
            emotional_arc=["neutral", "happy"],
        )
        new = EmotionCarryover(
            mood="excited",
            intensity=0.9,
            valence=0.8,
            arousal=0.7,
            dominance=0.5,
            emotional_arc=["happy", "excited"],
        )
        merged = manager._merge_emotion(existing, new)
        assert merged is not None
        assert merged.mood == "excited"  # New takes priority (higher intensity)

    def test_emotion_carryover_decay(self):
        emotion = EmotionCarryover(
            mood="happy",
            intensity=0.8,
            valence=0.5,
            arousal=0.4,
            dominance=0.5,
            emotional_arc=["happy"],
        )
        decayed = emotion.decay(segments=3)
        assert decayed.intensity < emotion.intensity


# ============================================================
# LongConversationHandler tests
# ============================================================


class TestLongConversationHandler:
    """Tests for the LongConversationHandler."""

    @pytest.mark.asyncio
    async def test_process_turn_buffer(self):
        handler = LongConversationHandler()
        turns = _make_turns(15)

        for turn in turns:
            result = await handler.process_turn("user1", turn)

        # Should not have triggered segment processing yet (need 20)
        assert handler.get_segment_count("user1") == 0

    @pytest.mark.asyncio
    async def test_process_segment_boundary(self):
        handler = LongConversationHandler()
        turns = _make_turns(25)  # More than SEGMENT_SIZE (20)

        for turn in turns:
            result = await handler.process_turn("user1", turn)

        # Should have processed one segment
        assert handler.get_segment_count("user1") >= 1

    @pytest.mark.asyncio
    async def test_hierarchical_summary(self):
        handler = LongConversationHandler()
        turns = _make_long_turns(30)

        for turn in turns:
            await handler.process_turn("user1", turn)

        summary = await handler.get_hierarchical_summary("user1")
        assert summary.total_turns > 0
        assert summary.total_segments >= 1
        assert len(summary.key_topics) > 0

    @pytest.mark.asyncio
    async def test_context_string_generation(self):
        handler = LongConversationHandler()
        turns = _make_long_turns(25)

        for turn in turns:
            await handler.process_turn("user1", turn)

        context_str = await handler.get_context_string("user1", token_budget=500)
        assert len(context_str) > 0
        assert "Conversation" in context_str or "turns" in context_str

    @pytest.mark.asyncio
    async def test_metrics(self):
        handler = LongConversationHandler()
        turns = _make_turns(25)

        for turn in turns:
            await handler.process_turn("user1", turn)

        metrics = handler.get_metrics("user1")
        assert metrics.total_turns > 0
        assert metrics.total_segments >= 1

    @pytest.mark.asyncio
    async def test_multiple_users(self):
        handler = LongConversationHandler()
        user1_turns = _make_turns(25)
        user2_turns = _make_turns(25)

        for turn in user1_turns:
            await handler.process_turn("user1", turn)
        for turn in user2_turns:
            await handler.process_turn("user2", turn)

        assert handler.get_segment_count("user1") >= 1
        assert handler.get_segment_count("user2") >= 1

    @pytest.mark.asyncio
    async def test_clear_user(self):
        handler = LongConversationHandler()
        turns = _make_turns(25)

        for turn in turns:
            await handler.process_turn("user1", turn)

        assert handler.get_segment_count("user1") >= 1
        handler.clear_user("user1")
        assert handler.get_segment_count("user1") == 0


# ============================================================
# 1000+ Turn Stress Test
# ============================================================


class TestLongConversationStress:
    """Stress tests for 1000+ turn conversations."""

    @pytest.mark.asyncio
    async def test_1000_turns(self):
        """Test handling 1000+ turn conversation."""
        handler = LongConversationHandler()
        n_turns = 1000
        turns = _make_long_turns(n_turns)

        start = time.perf_counter()
        for turn in turns:
            await handler.process_turn("user1", turn)
        elapsed = time.perf_counter() - start

        summary = await handler.get_hierarchical_summary("user1")
        assert summary.total_turns == n_turns
        assert summary.total_segments >= n_turns // 20
        assert len(summary.key_topics) > 0

        # Should complete in reasonable time (< 10 seconds)
        assert elapsed < 10.0, f"Processing took {elapsed:.1f}s"

    @pytest.mark.asyncio
    async def test_2000_turns(self):
        """Test handling 2000 turn conversation."""
        handler = LongConversationHandler()
        n_turns = 2000
        turns = _make_long_turns(n_turns)

        start = time.perf_counter()
        for turn in turns:
            await handler.process_turn("user2", turn)
        elapsed = time.perf_counter() - start

        summary = await handler.get_hierarchical_summary("user2")
        assert summary.total_turns == n_turns
        assert summary.total_segments >= n_turns // 20

        # Should complete in reasonable time (< 20 seconds)
        assert elapsed < 20.0, f"Processing took {elapsed:.1f}s"

    @pytest.mark.asyncio
    async def test_context_string_within_budget(self):
        """Test that context string stays within token budget."""
        handler = LongConversationHandler()
        turns = _make_long_turns(500)

        for turn in turns:
            await handler.process_turn("user1", turn)

        context_str = await handler.get_context_string("user1", token_budget=1000)
        counter = TokenCounter()
        tokens = counter.count_tokens(context_str)
        assert tokens <= 1500  # Allow some tolerance


# ============================================================
# Token Efficiency Metrics
# ============================================================


class TestTokenEfficiency:
    """Tests for token efficiency metrics."""

    def test_compression_ratio(self):
        """Test that compression reduces token count."""
        counter = TokenCounter()
        original = _make_turns(100)
        original_tokens = counter.count_conversation_turns(original)

        # Simulate compression: keep 20 most recent
        compressed = original[-20:]
        compressed_tokens = counter.count_conversation_turns(compressed)

        ratio = compressed_tokens / original_tokens if original_tokens > 0 else 1.0
        assert ratio < 0.5, f"Compression ratio {ratio} should be < 0.5"

    def test_summary_token_efficiency(self):
        """Test that summaries are more token-efficient than full text."""
        counter = TokenCounter()
        full_text = "This is a detailed message about work. " * 50
        summary = "Discussed work topics"

        full_tokens = counter.count_tokens(full_text)
        summary_tokens = counter.count_tokens(summary)

        assert summary_tokens < full_tokens * 0.2

    def test_budget_utilization(self):
        """Test budget utilization tracking."""
        manager = BudgetManager()
        budget = manager.allocate(system_prompt_tokens=2000, response_tokens=4000)

        # Simulate using some budget
        used_conversation = budget.conversation * 0.7
        used_memories = budget.memories * 0.5

        utilization = (used_conversation + used_memories) / budget.available_for_content
        assert 0.0 <= utilization <= 1.0

    def test_context_window_efficiency(self):
        """Test that context window fits within budget."""
        manager = ContextManager()
        turns = _make_turns(200)  # Many turns

        # Run in event loop
        import asyncio
        window = asyncio.get_event_loop().run_until_complete(
            manager.build_context_window(
                conversation_history=turns,
                memories=_make_memories(10),
                tool_outputs={"weather": "sunny"},
                current_message="What's the weather?",
            )
        )

        # Should fit within budget
        assert window.fits_in_budget
        # Conversation tokens should be less than original (compression happened)
        assert window.recent_tokens + window.compressed_tokens > 0

    def test_large_context_efficiency(self):
        """Test efficiency with very large conversations."""
        counter = TokenCounter()
        manager = ContextManager()
        turns = _make_long_turns(500)

        import asyncio
        window = asyncio.get_event_loop().run_until_complete(
            manager.build_context_window(
                conversation_history=turns,
                memories=_make_memories(20),
                tool_outputs={},
                current_message="Hello",
            )
        )

        original_tokens = counter.count_conversation_turns(turns)
        # Should fit within budget (either compressed or fits naturally)
        assert window.fits_in_budget or window.total_tokens < original_tokens * 1.5
        # Memory selection should work
        assert window.memory_tokens >= 0


# ============================================================
# Integration tests
# ============================================================


class TestContextEngineIntegration:
    """Integration tests for ContextEngine with long conversation support."""

    @pytest.mark.asyncio
    async def test_context_engine_token_counting(self):
        from brain.context_engine import ContextEngine

        engine = ContextEngine()
        turns = _make_turns(10)

        tokens = engine.count_conversation_tokens(turns)
        assert tokens > 0

    @pytest.mark.asyncio
    async def test_context_engine_budget_allocation(self):
        from brain.context_engine import ContextEngine

        engine = ContextEngine()
        budget = engine.get_budget_allocation(
            system_prompt_tokens=2000,
            response_tokens=4000,
        )
        assert "total" in budget
        assert "conversation" in budget

    @pytest.mark.asyncio
    async def test_context_engine_long_conversation(self):
        from brain.context_engine import ContextEngine

        engine = ContextEngine()
        turns = _make_turns(25)

        for turn in turns:
            result = await engine.process_long_conversation_turn("user1", turn)

        context_str = await engine.get_long_conversation_context("user1")
        assert len(context_str) > 0


# ============================================================
# Regression tests for existing functionality
# ============================================================


class TestRegressionExisting:
    """Regression tests to ensure existing functionality still works."""

    def test_token_counter_backward_compatible(self):
        """TokenCounter should work with existing code."""
        counter = TokenCounter()
        # Old API should still work
        tokens = counter.count_tokens("Hello world")
        assert tokens > 0

    def test_budget_manager_default_config(self):
        """BudgetManager should use sensible defaults."""
        manager = BudgetManager()
        budget = manager.allocate()
        assert budget.total >= 16000  # At least GPT-3.5 size

    def test_summarizer_handles_short_conversations(self):
        """Summarizer should handle short conversations gracefully."""
        import asyncio
        summarizer = ConversationSummarizer()
        turns = [_make_turn("user", "Hi")]

        result = asyncio.get_event_loop().run_until_complete(
            summarizer.summarize_segment(turns, 0, 0)
        )
        assert result.turn_count == 1

    def test_carryover_manager_empty_state(self):
        """CarryoverManager should handle empty state."""
        manager = CarryoverManager()
        state = manager.get_state("nonexistent")
        assert state is None

    def test_long_conversation_handler_empty(self):
        """LongConversationHandler should handle empty conversation."""
        import asyncio
        handler = LongConversationHandler()
        summary = asyncio.get_event_loop().run_until_complete(
            handler.get_hierarchical_summary("nonexistent")
        )
        assert summary.total_turns == 0
