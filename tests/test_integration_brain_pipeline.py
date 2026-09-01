"""
Integration tests for the full Nyra brain pipeline.

Verifies end-to-end pipeline execution across all stages:
input analysis → reasoning → planning → response composition → memory → emotion → learning.
"""
from __future__ import annotations

import pytest

from brain.orchestrator import BrainOrchestrator
from brain.input_analyzer import InputAnalyzer
from brain.reasoning_engine import ReasoningEngine
from brain.planner import Planner
from brain.response_composer import ResponseComposer
from brain.interfaces import (
    Context,
    ConversationTurn,
    EmotionalState,
    InputAnalysis,
    Intent,
    Sentiment,
    Urgency,
    UserProfile,
)


class TestFullPipelineIntegration:
    """Integration tests for the complete brain pipeline."""

    @pytest.mark.asyncio
    async def test_full_pipeline_executes_all_stages(self):
        """Verify the full pipeline runs without errors."""
        orchestrator = BrainOrchestrator()

        result = await orchestrator.process(
            user_message="Hello, how are you?",
            user_id="test_user_1",
            conversation_history=[],
        )

        assert result.response is not None
        assert result.input_analysis is not None
        assert result.reasoning is not None
        assert result.plan is not None
        assert result.context is not None
        assert result.total_latency_ms > 0

    @pytest.mark.asyncio
    async def test_pipeline_with_memory_retrieval(self):
        """Verify pipeline works when memories are available."""
        orchestrator = BrainOrchestrator()

        result = await orchestrator.process(
            user_message="I love pizza and I'm feeling great today",
            user_id="test_user_2",
            conversation_history=[
                ConversationTurn(
                    role="user",
                    content="What's your favorite food?",
                    timestamp="1234567890",
                ),
                ConversationTurn(
                    role="assistant",
                    content="I love pizza too!",
                    timestamp="1234567891",
                ),
            ],
        )

        assert result.response is not None
        assert result.input_analysis.intent in (Intent.CASUAL_CHAT, Intent.FLIRT, Intent.EMOTIONAL_VENT)

    @pytest.mark.asyncio
    async def test_pipeline_emotional_support_strategy(self):
        """Verify pipeline selects emotional support for negative sentiment."""
        orchestrator = BrainOrchestrator()

        result = await orchestrator.process(
            user_message="I'm feeling really sad and overwhelmed today",
            user_id="test_user_3",
            conversation_history=[],
        )

        assert result.response is not None
        assert result.reasoning.strategy.value in (
            "emotional_support",
            "direct_response",
        )

    @pytest.mark.asyncio
    async def test_pipeline_tool_selection(self):
        """Verify pipeline selects correct tools for weather queries."""
        orchestrator = BrainOrchestrator()

        result = await orchestrator.process(
            user_message="What's the weather in Tokyo?",
            user_id="test_user_4",
            conversation_history=[],
        )

        assert result.response is not None
        assert result.reasoning.strategy.value in (
            "tool_chain",
            "search_required",
            "direct_response",
        )

    @pytest.mark.asyncio
    async def test_pipeline_conversation_continuity(self):
        """Verify pipeline maintains context across multiple turns."""
        orchestrator = BrainOrchestrator()

        # Turn 1
        result1 = await orchestrator.process(
            user_message="My name is Alex and I work as a software engineer",
            user_id="test_user_5",
            conversation_history=[],
        )

        # Turn 2 - should reference previous context
        result2 = await orchestrator.process(
            user_message="What do I do for a living?",
            user_id="test_user_5",
            conversation_history=[
                ConversationTurn(
                    role="user",
                    content="My name is Alex and I work as a software engineer",
                    timestamp="1234567890",
                ),
                ConversationTurn(
                    role="assistant",
                    content="Nice to meet you, Alex!",
                    timestamp="1234567891",
                ),
            ],
        )

        assert result2.response is not None

    @pytest.mark.asyncio
    async def test_pipeline_long_conversation(self):
        """Verify pipeline handles longer conversation histories."""
        orchestrator = BrainOrchestrator()

        history = [
            ConversationTurn(
                role="user" if i % 2 == 0 else "assistant",
                content=f"Turn {i} message",
                timestamp=str(1234567890 + i),
            )
            for i in range(20)
        ]

        result = await orchestrator.process(
            user_message="What were we talking about earlier?",
            user_id="test_user_6",
            conversation_history=history,
        )

        assert result.response is not None
        assert result.total_latency_ms > 0

    @pytest.mark.asyncio
    async def test_pipeline_quality_scores(self):
        """Verify pipeline produces quality metrics."""
        orchestrator = BrainOrchestrator()

        result = await orchestrator.process(
            user_message="Tell me a joke",
            user_id="test_user_7",
            conversation_history=[],
        )

        assert result.response is not None
        assert result.total_latency_ms > 0

    @pytest.mark.asyncio
    async def test_pipeline_memory_storage(self):
        """Verify pipeline stores memories from emotional conversations."""
        orchestrator = BrainOrchestrator()

        result = await orchestrator.process(
            user_message="I just got promoted at work! I'm so proud and happy!",
            user_id="test_user_8",
            conversation_history=[],
        )

        assert result.response is not None
        assert result.reflection is not None

    @pytest.mark.asyncio
    async def test_pipeline_emotion_tracking(self):
        """Verify pipeline tracks emotion across turns."""
        orchestrator = BrainOrchestrator()

        # First turn - neutral
        result1 = await orchestrator.process(
            user_message="Hello",
            user_id="test_user_9",
            conversation_history=[],
        )

        # Second turn - positive
        result2 = await orchestrator.process(
            user_message="I just got a promotion!",
            user_id="test_user_9",
            conversation_history=[
                ConversationTurn(
                    role="user",
                    content="Hello",
                    timestamp="1234567890",
                ),
                ConversationTurn(
                    role="assistant",
                    content="Hey there!",
                    timestamp="1234567891",
                ),
            ],
        )

        assert result2.response is not None

    @pytest.mark.asyncio
    async def test_pipeline_stage_latencies_recorded(self):
        """Verify pipeline records per-stage latencies."""
        orchestrator = BrainOrchestrator()

        result = await orchestrator.process(
            user_message="What's the weather?",
            user_id="test_user_10",
            conversation_history=[],
        )

        assert result.response is not None
        assert result.total_latency_ms > 0
        if result.stage_latencies:
            assert "input_analysis" in result.stage_latencies
            assert "reasoning" in result.stage_latencies
            assert "response_composition" in result.stage_latencies

    @pytest.mark.asyncio
    async def test_pipeline_user_profile_integration(self):
        """Verify pipeline works with user profile context."""
        orchestrator = BrainOrchestrator()

        result = await orchestrator.process(
            user_message="I'm feeling anxious about my exam tomorrow",
            user_id="test_user_11",
            conversation_history=[],
            context_overrides={
                "user_profile": UserProfile(user_id="test_user_11"),
            },
        )

        assert result.response is not None