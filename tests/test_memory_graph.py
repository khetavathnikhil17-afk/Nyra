"""Tests for the Memory Graph Engine."""

from __future__ import annotations

import pytest

from brain.memory_graph import MemoryGraphEngine
from brain.interfaces import (
    ConversationAnalysis,
    MemoryLink,
)


@pytest.fixture
def engine() -> MemoryGraphEngine:
    return MemoryGraphEngine()


@pytest.fixture
def sample_analysis() -> ConversationAnalysis:
    return ConversationAnalysis(
        user_message="I love my cat Whiskers and I work at Google",
        user_id="test-user-1",
        intent="share_experience",
        sentiment="positive",
        entities=["Whiskers", "Google"],
        topics=["pet", "work"],
    )


class TestMemoryGraphEngine:
    async def test_link_entities_returns_link(
        self, engine
    ) -> None:
        link = await engine.link_entities(
            user_id="test-user-1",
            source_id="mem-1",
            target_id="entity-Whiskers",
            link_type="mentions",
            strength=0.7,
        )
        assert isinstance(link, MemoryLink)
        assert link.source_id == "mem-1"
        assert link.target_id == "entity-Whiskers"

    async def test_get_related_returns_list(
        self, engine
    ) -> None:
        await engine.link_entities(
            user_id="test-user-1",
            source_id="mem-1",
            target_id="entity-Whiskers",
            link_type="mentions",
            strength=0.7,
        )
        result = await engine.get_related("mem-1", max_depth=2)
        assert isinstance(result, list)
        assert "entity-Whiskers" in result

    async def test_get_related_empty_for_unknown(
        self, engine
    ) -> None:
        result = await engine.get_related("nonexistent-id")
        assert result == []

    async def test_build_graph_returns_dict(
        self, engine
    ) -> None:
        await engine.link_entities(
            user_id="test-user-1",
            source_id="mem-1",
            target_id="entity-Whiskers",
            link_type="mentions",
            strength=0.7,
        )
        result = await engine.build_graph("test-user-1")
        assert "nodes" in result
        assert "edges" in result
        assert result["node_count"] > 0

    async def test_auto_link_conversation(
        self, engine, sample_analysis
    ) -> None:
        links = await engine.auto_link_conversation(
            user_id="test-user-1",
            analysis=sample_analysis,
            memory_ids=["mem-1"],
            event_ids=["event-1"],
        )
        assert isinstance(links, list)
        assert len(links) > 0

    async def test_clear_user_graph(
        self, engine
    ) -> None:
        await engine.link_entities(
            user_id="test-user-1",
            source_id="mem-1",
            target_id="entity-Whiskers",
            link_type="mentions",
        )
        await engine.clear_user_graph("test-user-1")
        result = await engine.build_graph("test-user-1")
        assert result["node_count"] == 0

    async def test_multi_depth_search(
        self, engine
    ) -> None:
        await engine.link_entities(
            user_id="test-user-1",
            source_id="mem-1",
            target_id="entity-A",
            link_type="mentions",
            strength=0.7,
        )
        await engine.link_entities(
            user_id="test-user-1",
            source_id="entity-A",
            target_id="entity-B",
            link_type="related",
            strength=0.5,
        )
        result = await engine.get_related("mem-1", max_depth=2)
        assert len(result) >= 2

    async def test_build_graph_for_new_user(
        self, engine
    ) -> None:
        result = await engine.build_graph("new-user")
        assert result["node_count"] == 0
        assert result["edge_count"] == 0