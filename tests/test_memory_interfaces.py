"""Tests for memory.interfaces module."""

import time
import pytest
from memory.interfaces import (
    ConsolidationAction,
    ExpiryPolicy,
    ForgettingDecision,
    ImportanceLevel,
    MemoryRecord,
    MemorySource,
    MemoryType,
    PreferenceCategory,
    RelationshipPhase,
    RelationshipState,
    RetrievalQuery,
    RetrievalResult,
    ScoringFactors,
    ScoringResult,
    UserPreferences,
)


# ============================================================
# MemoryRecord
# ============================================================


class TestMemoryRecord:
    def test_construction_defaults(self):
        rec = MemoryRecord()
        assert rec.id
        assert rec.content == ""
        assert rec.memory_type == MemoryType.SHORT_TERM
        assert rec.importance == 0.0
        assert rec.confidence == 1.0
        assert rec.tags == []
        assert rec.source == MemorySource.USER_MESSAGE
        assert rec.expiry_policy == ExpiryPolicy.GRADUAL
        assert rec.user_id == ""
        assert rec.category == "general"
        assert rec.access_count == 0

    def test_construction_custom(self):
        rec = MemoryRecord(
            content="test memory",
            memory_type=MemoryType.LONG_TERM,
            importance=75.0,
            tags=["emotion:happy"],
            user_id="user1",
        )
        assert rec.content == "test memory"
        assert rec.memory_type == MemoryType.LONG_TERM
        assert rec.importance == 75.0
        assert rec.user_id == "user1"

    def test_importance_level_critical(self):
        rec = MemoryRecord(importance=85.0)
        assert rec.importance_level == ImportanceLevel.CRITICAL

    def test_importance_level_high(self):
        rec = MemoryRecord(importance=65.0)
        assert rec.importance_level == ImportanceLevel.HIGH

    def test_importance_level_moderate(self):
        rec = MemoryRecord(importance=45.0)
        assert rec.importance_level == ImportanceLevel.MODERATE

    def test_importance_level_low(self):
        rec = MemoryRecord(importance=25.0)
        assert rec.importance_level == ImportanceLevel.LOW

    def test_importance_level_trivial(self):
        rec = MemoryRecord(importance=5.0)
        assert rec.importance_level == ImportanceLevel.TRIVIAL

    def test_age_hours(self):
        rec = MemoryRecord(created_at=time.time() - 7200)  # 2 hours ago
        assert 1.9 < rec.age_hours < 2.1

    def test_staleness_fresh(self):
        rec = MemoryRecord()
        assert rec.staleness == 0.0

    def test_staleness_old(self):
        now = time.time()
        rec = MemoryRecord(
            created_at=now - 86400,
            last_accessed=now - 43200,
        )
        assert rec.staleness > 0.0

    def test_access_updates_fields(self):
        rec = MemoryRecord()
        old_access = rec.last_accessed
        old_count = rec.access_count
        import time as _time
        _time.sleep(0.01)
        rec.access()
        assert rec.access_count == old_count + 1
        assert rec.last_accessed >= old_access

    def test_to_dict_roundtrip(self):
        rec = MemoryRecord(
            content="roundtrip test",
            memory_type=MemoryType.EPISODIC,
            importance=60.0,
            tags=["test"],
            user_id="user1",
        )
        d = rec.to_dict()
        restored = MemoryRecord.from_dict(d)
        assert restored.content == rec.content
        assert restored.memory_type == rec.memory_type
        assert restored.importance == rec.importance
        assert restored.tags == rec.tags
        assert restored.user_id == rec.user_id

    def test_from_dict_defaults(self):
        restored = MemoryRecord.from_dict({})
        assert restored.id
        assert restored.content == ""


# ============================================================
# ScoringFactors
# ============================================================


class TestScoringFactors:
    def test_defaults(self):
        f = ScoringFactors()
        assert f.emotion == 0.0
        assert f.novelty == 0.0
        assert f.explicit_request == 0.0

    def test_to_dict(self):
        f = ScoringFactors(emotion=0.8, novelty=0.5)
        d = f.to_dict()
        assert d["emotion"] == 0.8
        assert d["novelty"] == 0.5
        assert len(d) == 10


# ============================================================
# ScoringResult
# ============================================================


class TestScoringResult:
    def test_construction(self):
        r = ScoringResult(
            score=75.0,
            factors=ScoringFactors(emotion=0.8),
            level=ImportanceLevel.HIGH,
            reasoning="High emotional content",
        )
        assert r.score == 75.0
        assert r.level == ImportanceLevel.HIGH


# ============================================================
# RetrievalQuery
# ============================================================


class TestRetrievalQuery:
    def test_construction(self):
        q = RetrievalQuery(query="test", user_id="user1")
        assert q.query == "test"
        assert q.user_id == "user1"
        assert q.max_results == 10
        assert q.memory_types is None
        assert q.min_importance == 0.0


# ============================================================
# RelationshipState
# ============================================================


class TestRelationshipState:
    def test_construction(self):
        r = RelationshipState(user_id="user1")
        assert r.user_id == "user1"
        assert r.phase == RelationshipPhase.STRANGER
        assert r.trust_level == 0.0
        assert r.bond_strength == 0.0

    def test_bond_strength_calculation(self):
        r = RelationshipState(
            user_id="user1",
            trust_level=0.8,
            intimacy_level=0.7,
            shared_experiences=20,
            conversation_count=50,
            inside_jokes=["joke1", "joke2"],
        )
        bond = r.bond_strength
        assert bond > 0.3
        assert bond <= 1.0

    def test_to_dict_roundtrip(self):
        r = RelationshipState(
            user_id="user1",
            phase=RelationshipPhase.FRIEND,
            trust_level=0.5,
        )
        d = r.to_dict()
        restored = RelationshipState.from_dict(d)
        assert restored.user_id == r.user_id
        assert restored.phase == r.phase
        assert restored.trust_level == r.trust_level


# ============================================================
# UserPreferences
# ============================================================


class TestUserPreferences:
    def test_construction(self):
        p = UserPreferences(user_id="user1")
        assert p.user_id == "user1"
        assert p.preferences == {}

    def test_get_preference_empty(self):
        p = UserPreferences(user_id="user1")
        assert p.get_preference("food") == []

    def test_get_preference_exists(self):
        p = UserPreferences(
            user_id="user1",
            preferences={"food": ["pizza", "sushi"]},
        )
        assert p.get_preference("food") == ["pizza", "sushi"]

    def test_get_confidence(self):
        p = UserPreferences(user_id="user1", confidence={"food": 0.8})
        assert p.get_confidence("food") == 0.8
        assert p.get_confidence("music") == 0.0

    def test_to_dict_roundtrip(self):
        p = UserPreferences(
            user_id="user1",
            preferences={"food": ["pizza"]},
            confidence={"food": 0.8},
        )
        d = p.to_dict()
        restored = UserPreferences.from_dict(d)
        assert restored.user_id == "user1"
        assert restored.preferences == {"food": ["pizza"]}


# ============================================================
# Enums
# ============================================================


class TestEnums:
    def test_memory_type_values(self):
        assert MemoryType.SHORT_TERM.value == "short_term"
        assert MemoryType.LONG_TERM.value == "long_term"
        assert MemoryType.EPISODIC.value == "episodic"
        assert MemoryType.SEMANTIC.value == "semantic"
        assert MemoryType.PREFERENCE.value == "preference"
        assert MemoryType.RELATIONSHIP.value == "relationship"

    def test_expiry_policy_values(self):
        assert ExpiryPolicy.NEVER.value == "never"
        assert ExpiryPolicy.SESSION.value == "session"
        assert ExpiryPolicy.GRADUAL.value == "gradual"

    def test_importance_level_values(self):
        assert ImportanceLevel.CRITICAL.value == "critical"
        assert ImportanceLevel.TRIVIAL.value == "trivial"

    def test_preference_category_values(self):
        assert PreferenceCategory.FOOD.value == "food"
        assert PreferenceCategory.CODING.value == "coding"

    def test_relationship_phase_values(self):
        assert RelationshipPhase.STRANGER.value == "stranger"
        assert RelationshipPhase.DEEP_BOND.value == "deep_bond"
