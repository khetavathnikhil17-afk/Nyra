"""Tests for memory.memory_classifier module."""

import pytest
from memory.memory_classifier import MemoryClassifier
from memory.interfaces import (
    ExpiryPolicy,
    MemorySource,
    MemoryType,
    ScoringFactors,
    ScoringResult,
    ImportanceLevel,
)


@pytest.fixture
def classifier():
    return MemoryClassifier()


# ============================================================
# Basic classification
# ============================================================


@pytest.mark.asyncio
async def test_classify_returns_tuple(classifier):
    result = await classifier.classify("Hello world")
    assert isinstance(result, tuple)
    assert len(result) == 4
    memory_type, expiry, tags, category = result
    assert isinstance(memory_type, MemoryType)
    assert isinstance(expiry, ExpiryPolicy)
    assert isinstance(tags, list)
    assert isinstance(category, str)


# ============================================================
# Type classification
# ============================================================


@pytest.mark.asyncio
async def test_episodic_detection(classifier):
    memory_type, _, _, _ = await classifier.classify(
        "Today I went to the store and remembered when we talked about food"
    )
    assert memory_type == MemoryType.EPISODIC


@pytest.mark.asyncio
async def test_semantic_detection(classifier):
    memory_type, _, _, _ = await classifier.classify(
        "Python is a programming language that means simplicity"
    )
    assert memory_type == MemoryType.SEMANTIC


@pytest.mark.asyncio
async def test_preference_detection(classifier):
    memory_type, _, _, _ = await classifier.classify(
        "I love sushi and I prefer Japanese food, my favorite is ramen"
    )
    assert memory_type == MemoryType.PREFERENCE


@pytest.mark.asyncio
async def test_relationship_detection(classifier):
    memory_type, _, _, _ = await classifier.classify(
        "We shared a beautiful moment together, our bond is strong"
    )
    assert memory_type == MemoryType.RELATIONSHIP


@pytest.mark.asyncio
async def test_short_term_default(classifier):
    memory_type, _, _, _ = await classifier.classify(
        "A random fact about clouds"
    )
    assert memory_type in (MemoryType.SHORT_TERM, MemoryType.LONG_TERM)


# ============================================================
# High importance promotes to long-term
# ============================================================


@pytest.mark.asyncio
async def test_high_importance_promotes_long_term(classifier):
    scoring = ScoringResult(
        score=85.0,
        factors=ScoringFactors(),
        level=ImportanceLevel.CRITICAL,
        reasoning="test",
    )
    memory_type, _, _, _ = await classifier.classify(
        "Remember this: my birthday is June 15",
        scoring_result=scoring,
    )
    assert memory_type == MemoryType.LONG_TERM


# ============================================================
# Expiry policy
# ============================================================


@pytest.mark.asyncio
async def test_short_term_expiry(classifier):
    _, expiry, _, _ = await classifier.classify("Just a quick note")
    assert expiry in (ExpiryPolicy.SHORT_LIVED, ExpiryPolicy.DAILY, ExpiryPolicy.GRADUAL)


@pytest.mark.asyncio
async def test_relationship_never_expires(classifier):
    _, expiry, _, _ = await classifier.classify(
        "We have a strong bond together, our connection is deep"
    )
    assert expiry == ExpiryPolicy.NEVER


# ============================================================
# Tags
# ============================================================


@pytest.mark.asyncio
async def test_tags_include_type(classifier):
    _, _, tags, _ = await classifier.classify("test content")
    assert any("term" in t for t in tags)  # short_term or long_term


@pytest.mark.asyncio
async def test_question_tag(classifier):
    _, _, tags, _ = await classifier.classify("What is the meaning of life?")
    assert "question" in tags


# ============================================================
# Category detection
# ============================================================


@pytest.mark.asyncio
async def test_work_category(classifier):
    _, _, _, category = await classifier.classify(
        "Meeting with boss about project deadline"
    )
    assert category == "work"


@pytest.mark.asyncio
async def test_tech_category(classifier):
    _, _, _, category = await classifier.classify(
        "Debugging the API code and deploying the server"
    )
    assert category == "tech"


@pytest.mark.asyncio
async def test_personal_category(classifier):
    _, _, _, category = await classifier.classify(
        "Dinner with family and friends at home"
    )
    assert category == "personal"


@pytest.mark.asyncio
async def test_general_category(classifier):
    _, _, _, category = await classifier.classify(
        "The sky is blue today"
    )
    assert category == "general"


# ============================================================
# Source handling
# ============================================================


@pytest.mark.asyncio
async def test_explicit_request_source(classifier):
    memory_type, _, _, _ = await classifier.classify(
        "Remember this important fact",
        source=MemorySource.EXPLICIT_REQUEST,
    )
    assert isinstance(memory_type, MemoryType)
