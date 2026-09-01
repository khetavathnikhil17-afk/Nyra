import pytest
from learning.fact_validator import SimpleFactValidator
from learning.interfaces import (
    Confidence,
    ContradictionResolution,
    KnowledgeNode,
    KnowledgeType,
    LearnedFact,
    LearningSource,
)
from learning.knowledge_graph import InMemoryKnowledgeGraph


@pytest.fixture
def kg():
    return InMemoryKnowledgeGraph()


@pytest.fixture
def validator(kg):
    return SimpleFactValidator(kg)


@pytest.mark.asyncio
class TestFactValidation:
    async def test_validate_simple_fact(self, validator):
        fact = LearnedFact(user_id="u1", fact="The sky is blue", knowledge_type=KnowledgeType.FACT)
        result = await validator.validate_fact(fact)
        assert result is True

    async def test_validate_empty_fact_fails(self, validator):
        fact = LearnedFact(user_id="u1", fact="")
        result = await validator.validate_fact(fact)
        assert result is False

    async def test_validate_no_user_fails(self, validator):
        fact = LearnedFact(user_id="", fact="something")
        result = await validator.validate_fact(fact)
        assert result is False


@pytest.mark.asyncio
class TestContradictionDetection:
    async def test_detect_no_contradictions(self, validator, kg):
        await kg.add_node(KnowledgeNode(user_id="u1", subject="sky", predicate="is", obj="blue", knowledge_type=KnowledgeType.FACT))
        fact = LearnedFact(user_id="u1", fact="The sky is clear", knowledge_type=KnowledgeType.FACT)
        contradictions = await validator.detect_contradictions("u1", fact)
        assert len(contradictions) == 0

    async def test_detect_contradiction(self, validator, kg):
        await kg.add_node(KnowledgeNode(user_id="u1", subject="sky", predicate="is", obj="blue", knowledge_type=KnowledgeType.FACT))
        fact = LearnedFact(user_id="u1", fact="sky is not blue", knowledge_type=KnowledgeType.FACT)
        contradictions = await validator.detect_contradictions("u1", fact)
        assert len(contradictions) >= 1

    async def test_detect_preference_contradiction(self, validator, kg):
        await kg.add_node(KnowledgeNode(user_id="u1", subject="user", predicate="likes", obj="coffee", knowledge_type=KnowledgeType.PREFERENCE))
        fact = LearnedFact(user_id="u1", fact="user dislikes coffee", knowledge_type=KnowledgeType.PREFERENCE)
        contradictions = await validator.detect_contradictions("u1", fact)
        assert len(contradictions) >= 1


@pytest.mark.asyncio
class TestContradictionResolution:
    async def test_resolve_newest_wins(self, validator, kg):
        old = KnowledgeNode(id="old1", user_id="u1", subject="sky", predicate="is", obj="grey", knowledge_type=KnowledgeType.FACT)
        new = KnowledgeNode(id="new1", user_id="u1", subject="sky", predicate="is", obj="blue", knowledge_type=KnowledgeType.FACT)
        await kg.add_node(old)
        await kg.add_node(new)
        from learning.interfaces import ContradictionInfo
        c = ContradictionInfo(
            existing_fact_id="old1",
            new_fact_id="new1",
            resolution=ContradictionResolution.NEWEST_WINS,
        )
        result = await validator.resolve_contradiction(c)
        assert result is True
        assert c.resolved is True
        old_node = await kg.get_node("old1")
        assert old_node.is_active is False

    async def test_resolve_keep_both(self, validator, kg):
        from learning.interfaces import ContradictionInfo
        c = ContradictionInfo(
            existing_fact_id="a",
            new_fact_id="b",
            resolution=ContradictionResolution.KEEP_BOTH,
        )
        result = await validator.resolve_contradiction(c)
        assert result is True
        assert c.resolved is True
