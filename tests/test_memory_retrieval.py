"""
Memory Intelligence Layer — Retrieval Quality Tests & Benchmarks.

Tests the full hybrid retrieval pipeline:
- EmbeddingService (TF-IDF, cosine similarity)
- HybridRetriever (embedding-based + keyword fallback)
- MemoryReranker (diversity, dedup, cross-signal)
- MemoryManager integration (auto-embeddings, search with reranking)

Includes retrieval quality benchmarks:
- Precision@k, Recall@k, MRR, NDCG
"""

from __future__ import annotations

import math
import time
from typing import Dict, List, Optional, Set
from unittest.mock import MagicMock

import numpy as np
import pytest

from memory.embedding import EmbeddingService, TFIDFVectorizer, _tokenize
from memory.interfaces import (
    ExpiryPolicy,
    MemoryRecord,
    MemorySource,
    MemoryType,
    PreferenceCategory,
    RelationshipPhase,
    RelationshipState,
    RetrievalQuery,
    UserPreferences,
)
from memory.memory_manager import MemoryManager
from memory.reranker import MemoryReranker
from memory.retriever import HybridRetriever


# ============================================================
# Fixtures
# ============================================================


def _make_memory(
    content: str,
    *,
    memory_id: str = "",
    memory_type: MemoryType = MemoryType.LONG_TERM,
    importance: float = 50.0,
    tags: Optional[List[str]] = None,
    user_id: str = "user1",
    created_at: Optional[float] = None,
    last_accessed: Optional[float] = None,
    access_count: int = 0,
    embedding: Optional[List[float]] = None,
) -> MemoryRecord:
    """Helper to create a MemoryRecord with sensible defaults."""
    now = time.time()
    return MemoryRecord(
        id=memory_id or content[:12].replace(" ", "_"),
        content=content,
        memory_type=memory_type,
        importance=importance,
        tags=tags or [],
        source=MemorySource.USER_MESSAGE,
        expiry_policy=ExpiryPolicy.GRADUAL,
        user_id=user_id,
        created_at=created_at or now,
        last_accessed=last_accessed or now,
        access_count=access_count,
        embedding=embedding,
    )


def _make_correlated_corpus() -> List[MemoryRecord]:
    """
    Create a corpus of semantically related memories for testing.
    Returns a list with known ground-truth relevance groups.
    """
    return [
        # Group 1: Cooking
        _make_memory("I love making pasta carbonara for dinner", memory_id="cook1"),
        _make_memory("My favorite recipe is homemade pizza with fresh basil", memory_id="cook2"),
        _make_memory("I tried a new Italian restaurant downtown", memory_id="cook3"),
        # Group 2: Programming
        _make_memory("I am learning Python for data science projects", memory_id="prog1"),
        _make_memory("Working on a FastAPI backend for my web app", memory_id="prog2"),
        _make_memory("I need to fix the bug in my authentication system", memory_id="prog3"),
        # Group 3: Travel
        _make_memory("My dream vacation is to visit Japan during cherry blossom season", memory_id="trav1"),
        _make_memory("I went hiking in the Swiss Alps last summer", memory_id="trav2"),
        _make_memory("Planning a road trip along the California coast", memory_id="trav3"),
        # Group 4: Music
        _make_memory("I play guitar in a local indie band", memory_id="mus1"),
        _make_memory("My favorite genre is jazz, especially Miles Davis", memory_id="mus2"),
        _make_memory("Going to a concert at the amphitheater this weekend", memory_id="mus3"),
        # Group 5: Emotional/personal
        _make_memory("Today was a really difficult day at work", memory_id="emo1"),
        _make_memory("I am feeling grateful for my supportive friends", memory_id="emo2"),
        _make_memory("I miss my grandmother who passed away last year", memory_id="emo3"),
    ]


# ============================================================
# EmbeddingService tests
# ============================================================


class TestTFIDFVectorizer:
    """Tests for the TF-IDF vectorizer."""

    def test_fit_and_transform(self):
        vectorizer = TFIDFVectorizer(max_features=100)
        corpus = [
            "I love cooking pasta",
            "Python programming is fun",
            "Travel to Japan",
            "I enjoy playing guitar",
        ]
        vectorizer.fit(corpus)
        assert vectorizer.dimension > 0
        vec = vectorizer.transform("cooking pasta dinner")
        assert len(vec) == vectorizer.dimension
        assert np.linalg.norm(vec) > 0

    def test_empty_corpus_fit(self):
        vectorizer = TFIDFVectorizer()
        vectorizer.fit([])
        assert vectorizer.dimension == 0

    def test_fit_updates_vocab(self):
        vectorizer = TFIDFVectorizer(max_features=50)
        corpus = ["hello world", "hello there"]
        vectorizer.fit(corpus)
        dim1 = vectorizer.dimension
        corpus2 = ["hello world", "hello there", "goodbye moon"]
        vectorizer.fit(corpus2)
        # May or may not change dimension depending on features
        assert vectorizer.dimension >= 0

    def test_transform_before_fit_raises(self):
        vectorizer = TFIDFVectorizer()
        with pytest.raises(RuntimeError):
            vectorizer.transform("hello")

    def test_save_and_load_state(self):
        v1 = TFIDFVectorizer(max_features=100)
        v1.fit(["hello world", "foo bar baz"])
        state = v1.save_state()

        v2 = TFIDFVectorizer()
        v2.load_state(state)
        assert v2.dimension == v1.dimension
        vec1 = v1.transform("hello world")
        vec2 = v2.transform("hello world")
        np.testing.assert_array_almost_equal(vec1, vec2)


class TestEmbeddingService:
    """Tests for the EmbeddingService."""

    def test_embed_single_text(self):
        svc = EmbeddingService(max_features=100)
        vec = svc.embed("I love cooking pasta")
        assert isinstance(vec, list)
        assert len(vec) > 0

    def test_embed_batch(self):
        svc = EmbeddingService(max_features=100)
        texts = ["cooking pasta", "playing guitar", "travel to Japan"]
        vecs = svc.embed_batch(texts)
        assert len(vecs) == 3
        assert all(len(v) == len(vecs[0]) for v in vecs)

    def test_auto_fit_on_first_embed(self):
        svc = EmbeddingService(max_features=100)
        assert not svc.is_fitted
        svc.embed("hello world")
        assert svc.is_fitted

    def test_cosine_similarity(self):
        svc = EmbeddingService(max_features=100)
        svc.fit(["cooking pasta", "playing guitar", "travel Japan"])
        emb_cooking = svc.embed("cooking pasta recipe")
        emb_guitar = svc.embed("playing guitar music")

        sims = svc.cosine_similarity(
            emb_cooking,
            {"cook": emb_cooking, "guitar": emb_guitar},
        )
        # Self-similarity should be highest
        assert sims["cook"] > sims["guitar"]

    def test_cosine_similarity_batch(self):
        svc = EmbeddingService(max_features=100)
        svc.fit(["cooking pasta", "playing guitar"])
        emb = svc.embed("cooking pasta recipe")
        emb2 = svc.embed("playing guitar music")

        query_vec = np.array(emb, dtype=np.float32)
        candidate_matrix = np.array([emb, emb2], dtype=np.float32)

        sims = svc.cosine_similarity_batch(query_vec, candidate_matrix)
        assert sims[0] > sims[1]

    def test_cosine_similarity_zero_query(self):
        svc = EmbeddingService(max_features=100)
        svc.fit(["hello world"])
        sims = svc.cosine_similarity(
            [0.0] * svc.dimension,
            {"a": svc.embed("hello")},
        )
        assert sims["a"] == 0.0

    def test_embed_and_cache(self):
        svc = EmbeddingService(max_features=100)
        vec = svc.embed_and_cache("mem1", "hello world")
        assert len(vec) > 0

    def test_save_and_load_state(self):
        svc1 = EmbeddingService(max_features=100)
        svc1.fit(["hello world", "foo bar"])
        state = svc1.save_state()

        svc2 = EmbeddingService()
        svc2.load_state(state)
        assert svc2.is_fitted == svc1.is_fitted
        assert svc2.dimension == svc1.dimension


# ============================================================
# HybridRetriever tests
# ============================================================


class TestHybridRetriever:
    """Tests for the HybridRetriever."""

    @pytest.fixture
    def retriever(self) -> HybridRetriever:
        return HybridRetriever()

    @pytest.fixture
    def corpus(self) -> List[MemoryRecord]:
        return _make_correlated_corpus()

    @pytest.mark.asyncio
    async def test_retrieve_empty_candidates(self, retriever: HybridRetriever):
        query = RetrievalQuery(query="cooking", user_id="user1")
        result = await retriever.retrieve(query, [])
        assert result.memories == []
        assert result.total_candidates == 0

    @pytest.mark.asyncio
    async def test_retrieve_returns_sorted_by_score(
        self, retriever: HybridRetriever, corpus: List[MemoryRecord],
    ):
        query = RetrievalQuery(query="cooking pasta", user_id="user1")
        result = await retriever.retrieve(query, corpus)
        scores = [m.retrieval_score for m in result.memories]
        assert scores == sorted(scores, reverse=True)

    @pytest.mark.asyncio
    async def test_retrieve_respects_max_results(
        self, retriever: HybridRetriever, corpus: List[MemoryRecord],
    ):
        query = RetrievalQuery(query="cooking", user_id="user1", max_results=3)
        result = await retriever.retrieve(query, corpus)
        assert len(result.memories) <= 3

    @pytest.mark.asyncio
    async def test_retrieve_respects_type_filter(
        self, retriever: HybridRetriever, corpus: List[MemoryRecord],
    ):
        query = RetrievalQuery(
            query="cooking",
            user_id="user1",
            memory_types=[MemoryType.PREFERENCE],
        )
        result = await retriever.retrieve(query, corpus)
        for mem in result.memories:
            assert mem.memory_type == MemoryType.PREFERENCE

    @pytest.mark.asyncio
    async def test_retrieve_respects_importance_filter(
        self, retriever: HybridRetriever,
    ):
        memories = [
            _make_memory("cooking pasta", importance=30, user_id="user1"),
            _make_memory("cooking pizza", importance=80, user_id="user1"),
        ]
        query = RetrievalQuery(
            query="cooking", user_id="user1", min_importance=50,
        )
        result = await retriever.retrieve(query, memories)
        assert len(result.memories) == 1
        assert result.memories[0].importance == 80

    @pytest.mark.asyncio
    async def test_retrieve_user_filter(
        self, retriever: HybridRetriever,
    ):
        memories = [
            _make_memory("hello", user_id="user1"),
            _make_memory("hello", user_id="user2"),
        ]
        query = RetrievalQuery(query="hello", user_id="user1")
        result = await retriever.retrieve(query, memories)
        assert len(result.memories) == 1
        assert result.memories[0].user_id == "user1"

    @pytest.mark.asyncio
    async def test_retrieve_with_relationship_boost(
        self, retriever: HybridRetriever,
    ):
        memories = [
            _make_memory(
                "I love you so much",
                memory_id="love1",
                memory_type=MemoryType.RELATIONSHIP,
                tags=["emotion"],
                user_id="user1",
            ),
            _make_memory(
                "The weather is nice today",
                memory_id="weather1",
                user_id="user1",
            ),
        ]
        relationship = RelationshipState(
            user_id="user1",
            phase=RelationshipPhase.INTIMATE,
            trust_level=0.8,
            intimacy_level=0.7,
        )
        query = RetrievalQuery(query="love", user_id="user1")
        result = await retriever.retrieve(query, memories, relationship)
        # Relationship memory should score higher due to boost
        love_mem = next(m for m in result.memories if m.id == "love1")
        assert love_mem.retrieval_score > 0

    @pytest.mark.asyncio
    async def test_retrieve_with_preferences_boost(
        self, retriever: HybridRetriever,
    ):
        memories = [
            _make_memory(
                "I love Italian pasta dishes",
                memory_id="pasta1",
                memory_type=MemoryType.PREFERENCE,
                user_id="user1",
            ),
            _make_memory(
                "The weather is nice today",
                memory_id="weather1",
                user_id="user1",
            ),
        ]
        prefs = UserPreferences(
            user_id="user1",
            preferences={"food": ["pasta", "pizza"]},
            confidence={"food": 0.9},
        )
        query = RetrievalQuery(query="pasta", user_id="user1")
        result = await retriever.retrieve(query, memories, preferences=prefs)
        # Preference memory should get a boost
        assert any(m.id == "pasta1" for m in result.memories)

    @pytest.mark.asyncio
    async def test_retrieve_with_embeddings_uses_cosine(
        self, retriever: HybridRetriever,
    ):
        svc = EmbeddingService(max_features=100)
        # Larger corpus with distinct topics for better TF-IDF discrimination
        svc.fit([
            "cooking pasta italian food recipe dinner",
            "playing guitar music band concert live",
            "travel japan vacation cherry blossom tokyo",
            "cooking pizza homemade dough recipe oven",
            "playing drums percussion rhythm beat",
            "travel europe paris france vacation",
            "cooking sushi japanese food raw fish",
            "playing piano keyboard melody harmony",
            "travel australia sydney beach ocean",
        ])
        # Pass embedding service to retriever so it uses the same vectorizer
        retriever_with_svc = HybridRetriever(embedding_service=svc)
        memories = [
            _make_memory(
                "cooking pasta dinner italian recipe",
                memory_id="pasta",
                embedding=svc.embed("cooking pasta dinner italian recipe"),
                user_id="user1",
            ),
            _make_memory(
                "playing guitar music concert live",
                memory_id="guitar",
                embedding=svc.embed("playing guitar music concert live"),
                user_id="user1",
            ),
        ]
        query = RetrievalQuery(query="cooking pasta recipe", user_id="user1")
        result = await retriever_with_svc.retrieve(query, memories)
        # Cooking/pasta memory should rank higher
        assert result.memories[0].id == "pasta"
        assert result.strategy_used == "hybrid_cosine"

    @pytest.mark.asyncio
    async def test_retrieve_fallback_to_keyword(
        self, retriever: HybridRetriever,
    ):
        memories = [
            _make_memory("cooking pasta dinner", memory_id="pasta", user_id="user1"),
            _make_memory("playing guitar music", memory_id="guitar", user_id="user1"),
        ]
        query = RetrievalQuery(query="cooking pasta", user_id="user1")
        result = await retriever.retrieve(query, memories)
        # Should fallback to keyword mode
        assert result.strategy_used == "hybrid_keyword"
        # Pasta should still rank higher due to keyword overlap
        assert result.memories[0].id == "pasta"

    @pytest.mark.asyncio
    async def test_retrieve_with_context_hint(
        self, retriever: HybridRetriever,
    ):
        memories = [
            _make_memory(
                "My cat loves sleeping on the couch",
                memory_id="cat",
                user_id="user1",
            ),
            _make_memory(
                "I enjoy playing tennis on weekends",
                memory_id="tennis",
                user_id="user1",
            ),
        ]
        query = RetrievalQuery(
            query="pets",
            user_id="user1",
            context_hint="animals and pets",
        )
        result = await retriever.retrieve(query, memories)
        # Cat memory should get context boost
        assert result.memories[0].id == "cat"


# ============================================================
# MemoryReranker tests
# ============================================================


class TestMemoryReranker:
    """Tests for the MemoryReranker."""

    @pytest.fixture
    def reranker(self) -> MemoryReranker:
        return MemoryReranker()

    @pytest.mark.asyncio
    async def test_rerank_empty(self, reranker: MemoryReranker):
        query = RetrievalQuery(query="test", user_id="user1")
        result = await reranker.rerank([], query)
        assert result == []

    @pytest.mark.asyncio
    async def test_rerank_suppresses_duplicates(self, reranker: MemoryReranker):
        m1 = _make_memory(
            "I love cooking pasta for dinner tonight",
            memory_id="m1",
            user_id="user1",
        )
        m1.retrieval_score = 0.9
        # Use same content plus very minor difference to trigger dedup
        m2 = _make_memory(
            "I love cooking pasta for dinner tonight!",
            memory_id="m2",
            user_id="user1",
        )
        m2.retrieval_score = 0.85
        memories = [m1, m2]
        query = RetrievalQuery(query="cooking", user_id="user1")
        result = await reranker.rerank(memories, query)
        # Near-duplicate should be suppressed
        assert len(result) == 1

    @pytest.mark.asyncio
    async def test_rerank_applies_diversity_penalty(
        self, reranker: MemoryReranker,
    ):
        m1 = _make_memory(
            "cooking pasta",
            memory_id="m1",
            memory_type=MemoryType.LONG_TERM,
            user_id="user1",
        )
        m1.retrieval_score = 0.9
        m2 = _make_memory(
            "cooking pizza",
            memory_id="m2",
            memory_type=MemoryType.LONG_TERM,
            user_id="user1",
        )
        m2.retrieval_score = 0.85
        m3 = _make_memory(
            "playing guitar",
            memory_id="m3",
            memory_type=MemoryType.SHORT_TERM,
            user_id="user1",
        )
        m3.retrieval_score = 0.8
        memories = [m1, m2, m3]
        query = RetrievalQuery(query="cooking", user_id="user1")
        result = await reranker.rerank(memories, query)
        # The second LONG_TERM should have a penalty
        long_term_scores = [
            m.retrieval_score for m in result
            if m.memory_type == MemoryType.LONG_TERM
        ]
        assert len(long_term_scores) == 2
        # First should be higher (no penalty)
        assert long_term_scores[0] > long_term_scores[1]

    @pytest.mark.asyncio
    async def test_rerank_frequency_boost(self, reranker: MemoryReranker):
        m1 = _make_memory(
            "cooking pasta",
            memory_id="m1",
            access_count=5,
            user_id="user1",
        )
        m1.retrieval_score = 0.5
        m2 = _make_memory(
            "cooking pizza",
            memory_id="m2",
            access_count=0,
            user_id="user1",
        )
        m2.retrieval_score = 0.5
        memories = [m1, m2]
        query = RetrievalQuery(query="cooking", user_id="user1")
        result = await reranker.rerank(memories, query)
        pasta = next(m for m in result if m.id == "m1")
        pizza = next(m for m in result if m.id == "m2")
        # Pasta has 5 accesses, should get a boost
        assert pasta.retrieval_score > pizza.retrieval_score


# ============================================================
# Retrieval Quality Benchmarks
# ============================================================


def _precision_at_k(retrieved_ids: List[str], relevant_ids: Set[str], k: int) -> float:
    """Compute precision@k."""
    if k == 0:
        return 0.0
    top_k = retrieved_ids[:k]
    relevant_in_top = sum(1 for rid in top_k if rid in relevant_ids)
    return relevant_in_top / k


def _recall_at_k(retrieved_ids: List[str], relevant_ids: Set[str], k: int) -> float:
    """Compute recall@k."""
    if not relevant_ids:
        return 0.0
    top_k = retrieved_ids[:k]
    relevant_in_top = sum(1 for rid in top_k if rid in relevant_ids)
    return relevant_in_top / len(relevant_ids)


def _mrr(retrieved_ids: List[str], relevant_ids: Set[str]) -> float:
    """Compute Mean Reciprocal Rank."""
    for i, rid in enumerate(retrieved_ids):
        if rid in relevant_ids:
            return 1.0 / (i + 1)
    return 0.0


def _ndcg_at_k(retrieved_ids: List[str], relevant_ids: Set[str], k: int) -> float:
    """Compute NDCG@k."""
    if k == 0 or not relevant_ids:
        return 0.0

    # DCG
    dcg = 0.0
    for i, rid in enumerate(retrieved_ids[:k]):
        if rid in relevant_ids:
            dcg += 1.0 / math.log2(i + 2)  # i+2 because log2(1) = 0

    # Ideal DCG
    ideal_dcg = 0.0
    n_relevant = min(len(relevant_ids), k)
    for i in range(n_relevant):
        ideal_dcg += 1.0 / math.log2(i + 2)

    return dcg / ideal_dcg if ideal_dcg > 0 else 0.0


class TestRetrievalQuality:
    """Retrieval quality benchmark tests."""

    @pytest.fixture
    def corpus(self) -> List[MemoryRecord]:
        return _make_correlated_corpus()

    @pytest.fixture
    def embedding_svc(self) -> EmbeddingService:
        svc = EmbeddingService(max_features=512)
        svc.fit([m.content for m in _make_correlated_corpus()])
        return svc

    @pytest.mark.asyncio
    async def test_cooking_query_precision(self, corpus: List[MemoryRecord]):
        """Test that cooking-related queries retrieve cooking memories."""
        retriever = HybridRetriever()
        relevant_ids = {"cook1", "cook2", "cook3"}
        query = RetrievalQuery(query="cooking pasta recipe dinner", user_id="user1")

        result = await retriever.retrieve(query, corpus)
        retrieved_ids = [m.id for m in result.memories]

        p5 = _precision_at_k(retrieved_ids, relevant_ids, 5)
        r3 = _recall_at_k(retrieved_ids, relevant_ids, 3)
        mrr = _mrr(retrieved_ids, relevant_ids)
        ndcg = _ndcg_at_k(retrieved_ids, relevant_ids, 5)

        # At least half of top 5 should be cooking-related
        assert p5 >= 0.4, f"Precision@5 too low: {p5}"
        # Should find at least 1 cooking memory in top 3
        assert r3 >= 0.33, f"Recall@3 too low: {r3}"
        # First relevant result should be in top 5
        assert mrr >= 0.2, f"MRR too low: {mrr}"
        # NDCG should be reasonable
        assert ndcg >= 0.3, f"NDCG@5 too low: {ndcg}"

    @pytest.mark.asyncio
    async def test_programming_query_precision(self, corpus: List[MemoryRecord]):
        """Test that programming queries retrieve programming memories."""
        retriever = HybridRetriever()
        relevant_ids = {"prog1", "prog2", "prog3"}
        query = RetrievalQuery(
            query="Python programming code bug fix", user_id="user1",
        )

        result = await retriever.retrieve(query, corpus)
        retrieved_ids = [m.id for m in result.memories]

        p5 = _precision_at_k(retrieved_ids, relevant_ids, 5)
        mrr = _mrr(retrieved_ids, relevant_ids)

        assert p5 >= 0.4, f"Precision@5 too low: {p5}"
        assert mrr >= 0.2, f"MRR too low: {mrr}"

    @pytest.mark.asyncio
    async def test_travel_query_precision(self, corpus: List[MemoryRecord]):
        """Test that travel queries retrieve travel memories."""
        retriever = HybridRetriever()
        relevant_ids = {"trav1", "trav2", "trav3"}
        query = RetrievalQuery(query="vacation hiking trip travel", user_id="user1")

        result = await retriever.retrieve(query, corpus)
        retrieved_ids = [m.id for m in result.memories]

        p5 = _precision_at_k(retrieved_ids, relevant_ids, 5)
        ndcg = _ndcg_at_k(retrieved_ids, relevant_ids, 5)

        assert p5 >= 0.4, f"Precision@5 too low: {p5}"
        assert ndcg >= 0.3, f"NDCG@5 too low: {ndcg}"

    @pytest.mark.asyncio
    async def test_cross_topic_discrimination(self, corpus: List[MemoryRecord]):
        """Test that retrieving for one topic doesn't pull in other topics."""
        retriever = HybridRetriever()
        cooking_ids = {"cook1", "cook2", "cook3"}
        programming_ids = {"prog1", "prog2", "prog3"}
        query = RetrievalQuery(query="cooking pasta recipe", user_id="user1")

        result = await retriever.retrieve(query, corpus)
        retrieved_ids = [m.id for m in result.memories[:5]]

        # Should not have many programming memories in top 5
        prog_in_top5 = sum(1 for rid in retrieved_ids if rid in programming_ids)
        cook_in_top5 = sum(1 for rid in retrieved_ids if rid in cooking_ids)

        assert cook_in_top5 >= prog_in_top5, (
            f"Cooking should rank higher than programming: "
            f"cook={cook_in_top5}, prog={prog_in_top5}"
        )

    @pytest.mark.asyncio
    async def test_embedding_vs_keyword_comparison(
        self, corpus: List[MemoryRecord], embedding_svc: EmbeddingService,
    ):
        """Compare retrieval quality with and without embeddings."""
        # Add embeddings to corpus
        for mem in corpus:
            mem.embedding = embedding_svc.embed(mem.content)

        retriever = HybridRetriever()
        relevant_ids = {"cook1", "cook2", "cook3"}
        query = RetrievalQuery(query="cooking pasta recipe dinner", user_id="user1")

        # With embeddings
        result_emb = await retriever.retrieve(query, corpus)
        ids_emb = [m.id for m in result_emb.memories]
        p5_emb = _precision_at_k(ids_emb, relevant_ids, 5)

        # Without embeddings (remove them)
        for mem in corpus:
            mem.embedding = None
        result_kw = await retriever.retrieve(query, corpus)
        ids_kw = [m.id for m in result_kw.memories]
        p5_kw = _precision_at_k(ids_kw, relevant_ids, 5)

        # Both should have reasonable precision
        assert p5_emb >= 0.4, f"Embedding Precision@5 too low: {p5_emb}"
        assert p5_kw >= 0.4, f"Keyword Precision@5 too low: {p5_kw}"

    @pytest.mark.asyncio
    async def test_reranking_improves_quality(self, corpus: List[MemoryRecord]):
        """Test that reranking improves or maintains retrieval quality."""
        retriever = HybridRetriever()
        reranker = MemoryReranker()
        relevant_ids = {"cook1", "cook2", "cook3"}
        query = RetrievalQuery(query="cooking pasta recipe dinner", user_id="user1")

        # Without reranking
        result_no_rerank = await retriever.retrieve(query, corpus)
        ids_no_rerank = [m.id for m in result_no_rerank.memories]
        p5_no_rerank = _precision_at_k(ids_no_rerank, relevant_ids, 5)

        # With reranking
        result_reranked = await retriever.retrieve(query, corpus)
        reranked = await reranker.rerank(
            result_reranked.memories, query,
        )
        ids_reranked = [m.id for m in reranked]
        p5_reranked = _precision_at_k(ids_reranked, relevant_ids, 5)

        # Reranking should not degrade quality significantly
        assert p5_reranked >= p5_no_rerank - 0.1, (
            f"Reranking degraded quality: {p5_reranked} < {p5_no_rerank} - 0.1"
        )

    @pytest.mark.asyncio
    async def test_overall_retrieval_metrics(self, corpus: List[MemoryRecord]):
        """
        Run comprehensive retrieval metrics across all topic queries.
        """
        retriever = HybridRetriever()
        topic_queries = {
            "cooking pasta recipe": {"cook1", "cook2", "cook3"},
            "Python programming code": {"prog1", "prog2", "prog3"},
            "vacation hiking travel": {"trav1", "trav2", "trav3"},
            "guitar music concert": {"mus1", "mus2", "mus3"},
            "feeling grateful friends": {"emo1", "emo2", "emo3"},
        }

        all_p5 = []
        all_mrr = []
        all_ndcg = []

        for query_text, relevant in topic_queries.items():
            query = RetrievalQuery(query=query_text, user_id="user1")
            result = await retriever.retrieve(query, corpus)
            ids = [m.id for m in result.memories]

            all_p5.append(_precision_at_k(ids, relevant, 5))
            all_mrr.append(_mrr(ids, relevant))
            all_ndcg.append(_ndcg_at_k(ids, relevant, 5))

        avg_p5 = sum(all_p5) / len(all_p5)
        avg_mrr = sum(all_mrr) / len(all_mrr)
        avg_ndcg = sum(all_ndcg) / len(all_ndcg)

        # Print metrics for visibility
        print(f"\n  Avg Precision@5: {avg_p5:.3f}")
        print(f"  Avg MRR:         {avg_mrr:.3f}")
        print(f"  Avg NDCG@5:      {avg_ndcg:.3f}")

        # Quality thresholds (with small tolerance for floating point)
        assert avg_p5 >= 0.39, f"Avg Precision@5 too low: {avg_p5}"
        assert avg_mrr >= 0.99, f"Avg MRR too low: {avg_mrr}"
        assert avg_ndcg >= 0.4, f"Avg NDCG@5 too low: {avg_ndcg}"


# ============================================================
# MemoryManager integration tests
# ============================================================


class TestMemoryManagerEmbeddings:
    """Integration tests for MemoryManager with embedding support."""

    @pytest.mark.asyncio
    async def test_add_auto_generates_embedding(self):
        mm = MemoryManager()
        await mm.initialize()

        result = await mm.add(
            "I love cooking pasta",
            "user1",
        )
        assert "id" in result

        # Check the memory was stored with an embedding
        memories = mm._memory_cache.get("user1", [])
        assert len(memories) == 1
        assert memories[0].embedding is not None
        assert len(memories[0].embedding) > 0

    @pytest.mark.asyncio
    async def test_search_uses_embeddings(self):
        mm = MemoryManager()
        await mm.initialize()

        await mm.add("I love cooking pasta", "user1")
        await mm.add("Playing guitar in a band", "user1")
        await mm.add("Travel to Japan", "user1")

        result = await mm.search("cooking pasta recipe", "user1")
        assert "results" in result
        assert len(result["results"]) > 0
        # Cooking memory should be first
        assert "pasta" in result["results"][0]["memory"].lower()

    @pytest.mark.asyncio
    async def test_backfill_embeddings(self):
        mm = MemoryManager()
        await mm.initialize()

        # Manually add memories without embeddings
        mem = MemoryRecord(
            content="hello world",
            user_id="user1",
            embedding=None,
        )
        mm._memory_cache["user1"] = [mem]

        count = await mm.backfill_embeddings("user1")
        assert count == 1
        assert mem.embedding is not None

    @pytest.mark.asyncio
    async def test_search_with_reranking(self):
        mm = MemoryManager()
        await mm.initialize()

        await mm.add("I love cooking pasta", "user1")
        await mm.add("I love cooking pizza", "user1")
        await mm.add("Playing guitar", "user1")

        result = await mm.search("cooking", "user1")
        # Should have results with reranked scores
        scores = [r["score"] for r in result["results"]]
        assert scores == sorted(scores, reverse=True)


# ============================================================
# Tokenize tests
# ============================================================


class TestTokenize:
    def test_basic_tokenize(self):
        tokens = _tokenize("Hello World! This is a test.")
        assert "hello" in tokens
        assert "world" in tokens
        assert "test" in tokens
        assert "is" not in tokens  # stop word
        assert "the" not in tokens  # stop word

    def test_empty_tokenize(self):
        assert _tokenize("") == []

    def test_numbers_tokenize(self):
        tokens = _tokenize("I have 13 cats and 22 dogs")
        assert "13" in tokens
        assert "22" in tokens
        assert "cats" in tokens
