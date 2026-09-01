"""Tests for memory.scorer module."""

import pytest
from memory.scorer import MemoryScorer
from memory.interfaces import ImportanceLevel, ScoringResult


@pytest.fixture
def scorer():
    return MemoryScorer()


# ============================================================
# Basic scoring
# ============================================================


@pytest.mark.asyncio
async def test_score_returns_result(scorer):
    result = await scorer.score("Hello world")
    assert isinstance(result, ScoringResult)
    assert 0.0 <= result.score <= 100.0


@pytest.mark.asyncio
async def test_score_baseline(scorer):
    result = await scorer.score("ok")
    assert result.score >= 0.0
    assert result.score <= 100.0
    assert result.level in ImportanceLevel


@pytest.mark.asyncio
async def test_score_empty_content(scorer):
    result = await scorer.score("")
    assert isinstance(result, ScoringResult)


# ============================================================
# Emotion scoring
# ============================================================


@pytest.mark.asyncio
async def test_emotional_content_scores_higher(scorer):
    result = await scorer.score(
        "I feel so happy and excited about this!",
        context={"sentiment": "positive", "user_emotional_intensity": 0.8},
    )
    assert result.factors.emotion > 0.3


@pytest.mark.asyncio
async def test_neutral_content_low_emotion(scorer):
    result = await scorer.score(
        "The meeting is at 3pm",
        context={"sentiment": "neutral", "user_emotional_intensity": 0.0},
    )
    assert result.factors.emotion == 0.0


# ============================================================
# Explicit request scoring
# ============================================================


@pytest.mark.asyncio
async def test_explicit_remember_request(scorer):
    result = await scorer.score("Remember this: my birthday is June 15")
    assert result.factors.explicit_request == 1.0


@pytest.mark.asyncio
async def test_explicit_dont_forget(scorer):
    result = await scorer.score("Don't forget the meeting tomorrow")
    assert result.factors.explicit_request == 1.0


@pytest.mark.asyncio
async def test_no_explicit_request(scorer):
    result = await scorer.score("Just chatting")
    assert result.factors.explicit_request == 0.0


# ============================================================
# Achievement scoring
# ============================================================


@pytest.mark.asyncio
async def test_achievement_content(scorer):
    result = await scorer.score("I finally achieved my goal!")
    assert result.factors.achievement > 0.0


@pytest.mark.asyncio
async def test_no_achievement(scorer):
    result = await scorer.score("Normal day today")
    assert result.factors.achievement == 0.0


# ============================================================
# Failure scoring
# ============================================================


@pytest.mark.asyncio
async def test_failure_content(scorer):
    result = await scorer.score("I failed the exam and feel terrible")
    assert result.factors.failure > 0.0


@pytest.mark.asyncio
async def test_no_failure(scorer):
    result = await scorer.score("Everything went well")
    assert result.factors.failure == 0.0


# ============================================================
# Preference scoring
# ============================================================


@pytest.mark.asyncio
async def test_preference_content(scorer):
    result = await scorer.score("I love sushi and prefer Japanese food")
    assert result.factors.preference_signal > 0.0


@pytest.mark.asyncio
async def test_no_preference(scorer):
    result = await scorer.score("The weather is nice")
    assert result.factors.preference_signal == 0.0


# ============================================================
# Goal scoring
# ============================================================


@pytest.mark.asyncio
async def test_goal_content(scorer):
    result = await scorer.score("My goal is to learn Python this year")
    assert result.factors.goal_relevance > 0.0


@pytest.mark.asyncio
async def test_no_goals(scorer):
    result = await scorer.score("I went to the store")
    assert result.factors.goal_relevance == 0.0


# ============================================================
# Novelty scoring
# ============================================================


@pytest.mark.asyncio
async def test_novelty_first_memory(scorer):
    result = await scorer.score(
        "Something new",
        context={"existing_memories": 0},
    )
    assert result.factors.novelty == 1.0


@pytest.mark.asyncio
async def test_novelty_many_memories(scorer):
    result = await scorer.score(
        "Something new",
        context={"existing_memories": 50},
    )
    assert result.factors.novelty < 0.5


# ============================================================
# Future usefulness scoring
# ============================================================


@pytest.mark.asyncio
async def test_future_usefulness_question(scorer):
    result = await scorer.score(
        "What is the capital of France?",
        context={"is_question": True},
    )
    assert result.factors.future_usefulness > 0.3


@pytest.mark.asyncio
async def test_future_usefulness_entities(scorer):
    result = await scorer.score(
        "I met with John and Sarah today",
        context={"entities": ["John", "Sarah"]},
    )
    assert result.factors.future_usefulness > 0.3


# ============================================================
# Weight normalization
# ============================================================


def test_weights_normalize_to_one(scorer):
    total = sum(scorer.weights.values())
    assert abs(total - 1.0) < 0.001


def test_custom_weights():
    custom = {"emotion": 1.0, "novelty": 1.0}
    scorer = MemoryScorer(weights=custom)
    total = sum(scorer.weights.values())
    assert abs(total - 1.0) < 0.001


# ============================================================
# Reasoning
# ============================================================


@pytest.mark.asyncio
async def test_reasoning_populated(scorer):
    result = await scorer.score(
        "I feel happy and I achieved something great!",
        context={"sentiment": "positive", "user_emotional_intensity": 0.8},
    )
    assert len(result.reasoning) > 0
    assert result.reasoning.startswith("Score")
