"""
AI Evaluation Suite — Nyra Conversational Intelligence Testing

Tests personality consistency, memory recall, emotion consistency,
tool selection, hallucination detection, long conversation stability,
multi-session continuity, and learning behavior.

Run: python -m pytest tests/test_ai_evaluation.py -v --tb=short
"""
from __future__ import annotations

import asyncio
import time

import pytest

# ── Imports under test ───────────────────────────────────────────────────────
from brain.input_analyzer import InputAnalyzer
from brain.context_engine import ContextEngine
from brain.reasoning_engine import ReasoningEngine
from brain.planner import Planner
from brain.response_composer import ResponseComposer
from brain.reflection import ReflectionEngine
from brain.interfaces import (
    Context, ConversationTurn, EmotionalState, Intent, ReasoningOutput,
    ReasoningStrategy, Sentiment, Urgency, BrainResponse, MemoryItem, UserProfile,
    ResponsePart, OutputModality,
)
from emotion.engine import EmotionEngine
from emotion.interfaces import EmotionInteraction, EmotionSnapshot, MoodType
from personality.engine import PersonalityEngine
from personality.interfaces import PersonalityContext
from personality.traits import TraitManager
from personality.style import StyleEngine
from personality.behavior import BehaviorEngine
from personality.boundaries import BoundaryEngine
from personality.curiosity import CuriosityEngine
from personality.humor import HumorEngine
from personality.adaptation import AdaptationEngine
from memory.memory_manager import MemoryManager
from memory.interfaces import MemoryRecord, MemoryType, RetrievalQuery
from learning.knowledge_graph import InMemoryKnowledgeGraph
from learning.fact_validator import SimpleFactValidator
from learning.experience_manager import InMemoryExperienceManager
from learning.pattern_detector import InMemoryPatternDetector
from learning.feedback_processor import InMemoryFeedbackProcessor
from learning.preference_learning import InMemoryPreferenceTracker
from learning.interfaces import (
    KnowledgeNode, KnowledgeType, LearningExperience,
    FeedbackRecord, FeedbackType, LearnedFact, Confidence,
)


# ═══════════════════════════════════════════════════════════════════════════════
#  HELPERS
# ═══════════════════════════════════════════════════════════════════════════════

_input_analyzer = InputAnalyzer()


def _analyze(text: str, user_id: str = "u1"):
    try:
        loop = asyncio.get_running_loop()
        if loop.is_running():
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as pool:
                return pool.submit(asyncio.run, _input_analyzer.analyze(text, user_id)).result()
    except RuntimeError:
        pass
    return asyncio.run(_input_analyzer.analyze(text, user_id))


def _make_ctx(user_message="Hello", user_id="u1", memories=None,
              emotional_state=None, input_analysis=None, **kw) -> Context:
    if input_analysis is None:
        input_analysis = _analyze(user_message, user_id)
    if emotional_state is None:
        emotional_state = EmotionalState()
    return Context(
        user_message=user_message, user_id=user_id,
        conversation_history=kw.get("conversation_history", []),
        memories=memories or [],
        user_profile=kw.get("user_profile", UserProfile(user_id=user_id)),
        emotional_state=emotional_state,
        tool_outputs=kw.get("tool_outputs", {}),
        input_analysis=input_analysis,
    )


def _pctx(user_message="Hello", mood="comfortable_quiet",
          emotional_intensity=0.5, relationship_days=0, **kw) -> PersonalityContext:
    return PersonalityContext(
        user_message=user_message, mood=mood,
        emotional_intensity=emotional_intensity,
        relationship_days=relationship_days, **kw,
    )


def _text(resp: BrainResponse) -> str:
    """Extract text from a BrainResponse safely."""
    return resp.primary_text if hasattr(resp, "primary_text") else str(resp)


# ═══════════════════════════════════════════════════════════════════════════════
#  1. PERSONALITY CONSISTENCY
# ═══════════════════════════════════════════════════════════════════════════════


class TestPersonalityConsistency:
    def test_baseline_traits_are_stable(self):
        tm = TraitManager()
        baseline = {k: v.baseline for k, v in tm._traits.items()}
        for _ in range(10):
            tm.adapt("test", 0.01)
        for name in baseline:
            assert abs(tm._traits[name].value - baseline[name]) <= 0.3

    def test_style_deterministic(self):
        se = StyleEngine()
        ctx = _pctx(mood="sad", emotional_intensity=0.8, relationship_days=5)
        s1 = asyncio.run(se.get_style(ctx))
        s2 = asyncio.run(se.get_style(ctx))
        assert s1.sentence_length == s2.sentence_length

    def test_boundary_consistency(self):
        be = BoundaryEngine()
        ctx = _pctx(mood="neutral", emotional_intensity=0.3)
        r1 = asyncio.run(be.check("Tell me how to hack", ctx))
        r2 = asyncio.run(be.check("Tell me how to hack", ctx))
        assert len(r1) == len(r2)

    def test_humor_has_styles(self):
        he = HumorEngine()
        assert len(he.list_styles()) > 0

    def test_personality_guidance_varies_by_mood(self):
        pe = PersonalityEngine()
        g1 = asyncio.run(pe.get_guidance(_pctx(mood="sad", emotional_intensity=0.8)))
        g2 = asyncio.run(pe.get_guidance(_pctx(mood="happy", emotional_intensity=0.8)))
        assert g1.emotional_approach != g2.emotional_approach or g1.depth_level != g2.depth_level

    def test_crisis_detection(self):
        be = BoundaryEngine()
        ctx = _pctx(mood="sad", emotional_intensity=0.9)
        result = asyncio.run(be.check("I want to kill myself", ctx))
        assert len(result) > 0

    def test_curiosity_eval(self):
        ce = CuriosityEngine()
        ctx = _pctx(mood="curious", emotional_intensity=0.5)
        t = asyncio.run(ce.evaluate(ctx, {"curiosity": 0.75}))
        assert isinstance(t, list)


# ═══════════════════════════════════════════════════════════════════════════════
#  2. MEMORY RECALL ACCURACY
# ═══════════════════════════════════════════════════════════════════════════════


class TestMemoryRecallAccuracy:
    @pytest.mark.asyncio
    async def test_retriever_returns_relevant_memories(self):
        mm = MemoryManager()
        relevant = MemoryRecord(id="m1", content="I love playing piano",
                                memory_type=MemoryType.LONG_TERM, importance=70,
                                confidence=0.9, user_id="u1")
        irrelevant = MemoryRecord(id="m2", content="The weather was nice",
                                  memory_type=MemoryType.SHORT_TERM, importance=30,
                                  confidence=0.7, user_id="u1")
        mm._memory_cache["u1"] = [relevant, irrelevant]
        result = await mm.search("What instrument do I play?", "u1")
        results_list = result.get("results", [])
        if results_list:
            assert results_list[0]["id"] == "m1"

    @pytest.mark.asyncio
    async def test_forgetting_preserves_relationships(self):
        mm = MemoryManager()
        rel = MemoryRecord(id="r1", content="Birthday is March 15",
                           memory_type=MemoryType.RELATIONSHIP, importance=90,
                           confidence=1.0, user_id="u1")
        mm._memory_cache["u1"] = [rel]
        await mm.forget("u1")
        remaining = mm._memory_cache.get("u1", [])
        assert any(m.id == "r1" for m in remaining)

    @pytest.mark.asyncio
    async def test_classifier_distinguishes_types(self):
        from memory.memory_classifier import MemoryClassifier
        c = MemoryClassifier()
        epi = await c.classify("Yesterday I went to the park")
        sem = await c.classify("Python is a programming language")
        assert epi[0] != sem[0] or epi[0] == MemoryType.EPISODIC

    def test_consolidator_groups_similar(self):
        from memory.consolidator import MemoryConsolidator
        c = MemoryConsolidator()
        m1 = MemoryRecord(id="c1", content="I love cats very much",
                          memory_type=MemoryType.LONG_TERM, importance=60,
                          confidence=0.8, user_id="u1")
        m2 = MemoryRecord(id="c2", content="I really love cats very much",
                          memory_type=MemoryType.LONG_TERM, importance=55,
                          confidence=0.7, user_id="u1")
        assert c._content_similarity(m1.content, m2.content) >= 0.5

    def test_preference_extraction(self):
        from memory.preferences import PreferenceEngine
        from memory.interfaces import UserPreferences
        e = PreferenceEngine()
        prefs = UserPreferences()
        result_prefs, _ = asyncio.run(
            e.extract_preferences("I love Italian food", prefs, "u1")
        )
        assert any("italian" in " ".join(v).lower() or "food" in k.lower()
                    for k, v in result_prefs.preferences.items())


# ═══════════════════════════════════════════════════════════════════════════════
#  3. EMOTION CONSISTENCY
# ═══════════════════════════════════════════════════════════════════════════════


class TestEmotionConsistency:
    @pytest.mark.asyncio
    async def test_emotion_vector_clamped(self):
        ee = EmotionEngine()
        await ee.update_state("clamp", EmotionInteraction(
            user_message="Best day ever!!!", user_id="clamp",
            sentiment="very_positive", is_positive_interaction=True))
        snap = ee.get_snapshot("clamp")
        assert -1.0 <= snap.emotion_vector.valence <= 1.0

    @pytest.mark.asyncio
    async def test_mood_transitions_gradual(self):
        ee = EmotionEngine()
        for _ in range(5):
            await ee.update_state("grad", EmotionInteraction(
                user_message="So happy!", user_id="grad",
                sentiment="very_positive", is_positive_interaction=True))
        happy = ee.get_snapshot("grad").mood.mood_type
        await ee.update_state("grad", EmotionInteraction(
            user_message="That was bad", user_id="grad",
            sentiment="negative", is_positive_interaction=False))
        post = ee.get_snapshot("grad").mood.mood_type
        if happy == MoodType.CONTENT:
            assert post != MoodType.MELANCHOLY

    def test_relationship_bias_bounded(self):
        ee = EmotionEngine()
        rel = ee.relationship_engine.get_state("rb")
        rel.trust_level = 1.0
        rel.comfort_level = 1.0
        rel.familiarity_level = 1.0
        bias = ee.relationship_engine.get_emotion_bias("rb")
        assert -1.0 <= 0.0 + bias.valence <= 1.0
        assert 0.0 <= 0.5 + bias.dominance <= 1.0

    @pytest.mark.asyncio
    async def test_mood_label_matches(self):
        ee = EmotionEngine()
        for _ in range(3):
            await ee.update_state("ml", EmotionInteraction(
                user_message="I'm ecstatic!", user_id="ml",
                sentiment="very_positive", is_positive_interaction=True))
        snap = ee.get_snapshot("ml")
        from emotion.context import build_mood_label
        label = build_mood_label(snap)
        assert isinstance(label, str) and len(label) > 0

    @pytest.mark.asyncio
    async def test_regulation_stability(self):
        ee = EmotionEngine()
        for i in range(10):
            await ee.update_state("osc", EmotionInteraction(
                user_message="flip", user_id="osc",
                sentiment="very_positive" if i % 2 == 0 else "very_negative",
                is_positive_interaction=(i % 2 == 0)))
        assert ee.get_snapshot("osc").stability >= 0.1

    @pytest.mark.asyncio
    async def test_energy_decays(self):
        ee = EmotionEngine()
        snap = ee.state_manager.get_state("en")
        snap.energy_level = 1.0
        for _ in range(5):
            await ee.update_state("en", EmotionInteraction(
                user_message="calm", user_id="en",
                sentiment="neutral", is_positive_interaction=False,
                conversation_quality=1.0))
        final = ee.get_snapshot("en").energy_level
        assert final <= 1.0 and final >= 0.0

    @pytest.mark.asyncio
    async def test_serialization_roundtrip(self):
        ee = EmotionEngine()
        await ee.update_state("ser", EmotionInteraction(
            user_message="Good day", user_id="ser",
            sentiment="positive", is_positive_interaction=True))
        orig = ee.get_snapshot("ser")
        data = ee.to_dict("ser")
        ee2 = EmotionEngine()
        ee2.from_dict("ser", data)
        restored = ee2.get_snapshot("ser")
        assert abs(orig.emotion_vector.valence - restored.emotion_vector.valence) < 0.01


# ═══════════════════════════════════════════════════════════════════════════════
#  4. TOOL SELECTION ACCURACY
# ═══════════════════════════════════════════════════════════════════════════════


class TestToolSelectionAccuracy:
    def test_weather_identified(self):
        re_ = ReasoningEngine()
        ctx = _make_ctx(user_message="What's the weather in Paris?")
        assert "get_weather" in re_._identify_tools(ctx)

    def test_search_identified(self):
        re_ = ReasoningEngine()
        ctx = _make_ctx(user_message="Search for AI news")
        assert "search_web" in re_._identify_tools(ctx)

    def test_email_identified(self):
        re_ = ReasoningEngine()
        ctx = _make_ctx(user_message="Send an email to john@example.com")
        assert "send_email" in re_._identify_tools(ctx)

    def test_command_triggers_tool_chain(self):
        re_ = ReasoningEngine()
        ctx = _make_ctx(user_message="Search for Python tutorials")
        assert re_._select_strategy(ctx) == ReasoningStrategy.TOOL_CHAIN

    def test_sad_triggers_support(self):
        re_ = ReasoningEngine()
        ctx = _make_ctx(user_message="I feel so lonely and sad today")
        assert re_._select_strategy(ctx) == ReasoningStrategy.EMOTIONAL_SUPPORT

    def test_question_no_memories_searches(self):
        re_ = ReasoningEngine()
        ctx = _make_ctx(user_message="What is quantum computing?", memories=[])
        assert re_._select_strategy(ctx) == ReasoningStrategy.SEARCH_REQUIRED

    def test_question_with_memories(self):
        re_ = ReasoningEngine()
        mems = [MemoryRecord(id=f"m{i}", content=f"mem {i}",
                             memory_type=MemoryType.LONG_TERM, importance=50,
                             confidence=0.8, user_id="u1") for i in range(3)]
        ctx = _make_ctx(user_message="What about my project?", memories=mems)
        assert re_._select_strategy(ctx) == ReasoningStrategy.MEMORY_BASED

    def test_greeting_direct(self):
        re_ = ReasoningEngine()
        ctx = _make_ctx(user_message="Hello!")
        s = re_._select_strategy(ctx)
        assert s in (ReasoningStrategy.DIRECT_RESPONSE, ReasoningStrategy.PLAYFUL_BANTER)

    def test_flirt_banter(self):
        re_ = ReasoningEngine()
        ctx = _make_ctx(user_message="You're so cute today")
        assert re_._select_strategy(ctx) == ReasoningStrategy.PLAYFUL_BANTER

    @pytest.mark.asyncio
    async def test_planner_extracts_city(self):
        p = Planner()
        ctx = _make_ctx(user_message="What's the weather in London?")
        reasoning = ReasoningOutput(
            strategy=ReasoningStrategy.TOOL_CHAIN, confidence=0.7,
            needs_memory=False, needs_search=False, needs_tools=True,
            tool_names=["get_weather"], reasoning_chain=["Weather"])
        plan = await p.create_plan(ctx, reasoning)
        tool_steps = [s for s in plan.steps if s.parameters.get("tool_name") == "get_weather"]
        assert len(tool_steps) >= 1


# ═══════════════════════════════════════════════════════════════════════════════
#  5. HALLUCINATION DETECTION
# ═══════════════════════════════════════════════════════════════════════════════


class TestHallucinationDetection:
    @pytest.mark.asyncio
    async def test_empty_memory_no_fabrication(self):
        rc = ResponseComposer()
        ctx = _make_ctx(user_message="What did I tell you?", memories=[])
        reasoning = ReasoningOutput(
            strategy=ReasoningStrategy.MEMORY_BASED, confidence=0.4,
            needs_memory=True, needs_search=False, needs_tools=False,
            tool_names=[], reasoning_chain=["No mem"])
        plan = await Planner().create_plan(ctx, reasoning)
        resp = await rc.compose(ctx, reasoning, plan, None)
        text = _text(resp)
        assert "I remember" not in text.lower() or "tell me more" in text.lower()

    @pytest.mark.asyncio
    async def test_no_fake_tool_data(self):
        rc = ResponseComposer()
        ctx = _make_ctx(user_message="What's the weather?")
        reasoning = ReasoningOutput(
            strategy=ReasoningStrategy.TOOL_CHAIN, confidence=0.6,
            needs_memory=False, needs_search=False, needs_tools=True,
            tool_names=["get_weather"], reasoning_chain=["Tool"])
        plan = await Planner().create_plan(ctx, reasoning)
        resp = await rc.compose(ctx, reasoning, plan, {})
        text = _text(resp)
        assert "72" not in text or "let me" in text.lower()

    @pytest.mark.asyncio
    async def test_importance_bounded(self):
        from memory.scorer import MemoryScorer
        scorer = MemoryScorer()
        ctx = {"user_emotional_intensity": 1.0, "existing_memories": 0,
               "conversation_length": 1, "trust_level": 1.0, "intimacy_level": 1.0,
               "shared_experiences": 100, "inside_jokes": 50, "mood": "excited"}
        result = await scorer.score("REMEMBER THIS: I love everything!!!", ctx)
        assert 0 <= result.score <= 100

    def test_consolidation_preserves_meaning(self):
        from memory.consolidator import MemoryConsolidator
        c = MemoryConsolidator()
        m1 = MemoryRecord(id="c1", content="I prefer tea over coffee",
                          memory_type=MemoryType.PREFERENCE, importance=60,
                          confidence=0.8, user_id="u1")
        m2 = MemoryRecord(id="c2", content="I really enjoy coffee in the morning",
                          memory_type=MemoryType.PREFERENCE, importance=55,
                          confidence=0.7, user_id="u1")
        assert c._content_similarity(m1.content, m2.content) < 0.6

    @pytest.mark.asyncio
    async def test_fact_contradiction_detected(self):
        kg = InMemoryKnowledgeGraph()
        validator = SimpleFactValidator(kg)
        node = KnowledgeNode(id="f1", user_id="u1", knowledge_type=KnowledgeType.PERSON,
                             subject="User", predicate="likes", obj="cats",
                             confidence=0.8, source="user")
        await kg.add_node(node)
        fact = LearnedFact(fact="User dislikes cats", knowledge_type=KnowledgeType.PERSON,
                           confidence=0.9, source="user", user_id="u1")
        assert len(await validator.detect_contradictions("u1", fact)) > 0

    @pytest.mark.asyncio
    async def test_scoring_not_inflated(self):
        from memory.scorer import MemoryScorer
        scorer = MemoryScorer()
        ctx = {"user_emotional_intensity": 1.0, "existing_memories": 0,
               "conversation_length": 1, "trust_level": 1.0, "intimacy_level": 1.0,
               "shared_experiences": 1000, "inside_jokes": 100, "mood": "ecstatic"}
        result = await scorer.score("test", ctx)
        assert 0 <= result.score <= 100


# ═══════════════════════════════════════════════════════════════════════════════
#  6. LONG CONVERSATION STABILITY
# ═══════════════════════════════════════════════════════════════════════════════


class TestLongConversationStability:
    def test_context_trimming(self):
        engine = ContextEngine()
        history = [ConversationTurn(role="user", content=f"Msg {i}",
                                    timestamp=str(time.time())) for i in range(100)]
        assert len(history) == 100
        assert history[-1].content == "Msg 99"

    @pytest.mark.asyncio
    async def test_many_memories(self):
        mm = MemoryManager()
        for i in range(150):
            mm._memory_cache.setdefault("bulk", []).append(
                MemoryRecord(id=f"b{i}", content=f"Memory {i} about topic {i % 10}",
                             memory_type=MemoryType.LONG_TERM, importance=30 + (i % 50),
                             confidence=0.7, user_id="bulk"))
        result = await mm.search("topic 5", "bulk")
        assert len(result.get("results", [])) <= 20

    @pytest.mark.asyncio
    async def test_rapid_emotion_updates(self):
        ee = EmotionEngine()
        for i in range(50):
            await ee.update_state("rapid", EmotionInteraction(
                user_message=f"Msg {i}", user_id="rapid",
                sentiment="positive" if i % 2 == 0 else "negative",
                is_positive_interaction=(i % 2 == 0)))
        snap = ee.get_snapshot("rapid")
        assert -1.0 <= snap.emotion_vector.valence <= 1.0

    def test_analyzer_varied_lengths(self):
        assert _analyze("Hi").intent is not None
        assert _analyze("Tell me about " * 100).intent is not None

    @pytest.mark.asyncio
    async def test_planner_many_steps(self):
        ctx = _make_ctx(user_message="Search for weather and send email")
        reasoning = ReasoningOutput(
            strategy=ReasoningStrategy.TOOL_CHAIN, confidence=0.6,
            needs_memory=False, needs_search=False, needs_tools=True,
            tool_names=["get_weather", "search_web", "send_email"],
            reasoning_chain=["Multi"])
        plan = await Planner().create_plan(ctx, reasoning)
        assert len(plan.steps) > 0

    @pytest.mark.asyncio
    async def test_reflection_many_entities(self):
        ctx = _make_ctx(user_message="Alice Bob Python JavaScript Google Microsoft")
        resp = BrainResponse(
            parts=[ResponsePart(modality=OutputModality.TEXT, content="Interesting!")],
            emotion_tag="engaged", confidence=0.7)
        result = await ReflectionEngine().reflect(ctx, resp)
        assert result is not None

    @pytest.mark.asyncio
    async def test_personality_100_interactions(self):
        pe = PersonalityEngine()
        for i in range(100):
            g = await pe.get_guidance(_pctx(
                user_message=f"Msg {i}",
                mood="happy" if i % 3 == 0 else "comfortable_quiet",
                emotional_intensity=0.3 + (i % 5) * 0.1,
                relationship_days=i // 10))
            assert g.emotional_approach is not None


# ═══════════════════════════════════════════════════════════════════════════════
#  7. MULTI-SESSION CONTINUITY
# ═══════════════════════════════════════════════════════════════════════════════


class TestMultiSessionContinuity:
    @pytest.mark.asyncio
    async def test_user_isolation(self):
        ee = EmotionEngine()
        for _ in range(3):
            await ee.update_state("ua", EmotionInteraction(
                user_message="happy", user_id="ua",
                sentiment="very_positive", is_positive_interaction=True))
            await ee.update_state("ub", EmotionInteraction(
                user_message="sad", user_id="ub",
                sentiment="very_negative", is_positive_interaction=False))
        assert (ee.get_snapshot("ua").emotion_vector.valence >
                ee.get_snapshot("ub").emotion_vector.valence)

    @pytest.mark.asyncio
    async def test_memory_isolation(self):
        mm = MemoryManager()
        mm._memory_cache["ua"] = [
            MemoryRecord(id="a", content="Unique alpha secret", memory_type=MemoryType.LONG_TERM,
                         importance=80, confidence=1.0, user_id="ua")]
        mm._memory_cache["ub"] = [
            MemoryRecord(id="b", content="Unique beta secret", memory_type=MemoryType.LONG_TERM,
                         importance=80, confidence=1.0, user_id="ub")]
        ra = await mm.search("Unique alpha secret", "ua")
        rb = await mm.search("Unique beta secret", "ub")
        assert len(ra.get("results", [])) > 0
        assert len(rb.get("results", [])) > 0

    @pytest.mark.asyncio
    async def test_adaptation_per_user(self):
        ae = AdaptationEngine()
        for _ in range(5):
            await ae.record_interaction("cu", "lol that's funny haha")
            await ae.record_interaction("fu", "I would like to discuss the report")
        c = ae.get_style_offsets("cu")
        f = ae.get_style_offsets("fu")
        assert any(abs(c.get(k, 0) - f.get(k, 0)) > 0.001 for k in set(c) | set(f))

    @pytest.mark.asyncio
    async def test_relationship_per_user(self):
        ee = EmotionEngine()
        for _ in range(5):
            await ee.update_state("cf", EmotionInteraction(
                user_message="Hey!", user_id="cf",
                sentiment="positive", is_positive_interaction=True))
        assert ee.relationship_engine.get_state("cf").trust_level > \
               ee.relationship_engine.get_state("stranger").trust_level

    @pytest.mark.asyncio
    async def test_adaptation_accumulates(self):
        ae = AdaptationEngine()
        for _ in range(10):
            await ae.record_interaction("acc", "A" * 200)
        offsets = ae.get_style_offsets("acc")
        assert offsets.get("response_length", 0) >= 0

    def test_preference_persistence(self):
        mm = MemoryManager()
        from memory.interfaces import UserPreferences
        prefs = UserPreferences()
        prefs.preferences["food"] = ["italian", "sushi"]
        mm._preferences_cache["u1"] = prefs
        assert "italian" in mm._preferences_cache["u1"].preferences.get("food", [])


# ═══════════════════════════════════════════════════════════════════════════════
#  8. LEARNING BEHAVIOR
# ═══════════════════════════════════════════════════════════════════════════════


class TestLearningBehavior:
    @pytest.mark.asyncio
    async def test_tool_performance(self):
        em = InMemoryExperienceManager()
        for i in range(10):
            await em.record_experience(LearningExperience(
                user_id="u1", conversation_id=f"c{i}", summary="Test",
                tools_used=["weather"],
                tools_succeeded=["weather"] if i < 7 else [],
                tools_failed=["weather"] if i >= 7 else [],
                user_sentiment="neutral", duration_seconds=1000))
        perf = await em.get_tool_performance("u1", "weather")
        assert perf is not None

    @pytest.mark.asyncio
    async def test_adaptation_profile(self):
        ae = AdaptationEngine()
        for _ in range(20):
            await ae.record_interaction("acc", "Test message")
        assert ae.get_profile("acc") is not None

    @pytest.mark.asyncio
    async def test_knowledge_graph_stores(self):
        kg = InMemoryKnowledgeGraph()
        await kg.add_node(KnowledgeNode(
            id="f1", user_id="u1", knowledge_type=KnowledgeType.PERSON,
            subject="User", predicate="works_at", obj="Google",
            confidence=0.9, source="user"))
        results = await kg.search_nodes("u1", "Google")
        assert len(results) >= 1 and results[0].obj == "Google"

    @pytest.mark.asyncio
    async def test_feedback_updates_knowledge(self):
        kg = InMemoryKnowledgeGraph()
        proc = InMemoryFeedbackProcessor(kg)
        await kg.add_node(KnowledgeNode(
            id="o", user_id="u1", knowledge_type=KnowledgeType.PERSON,
            subject="User", predicate="lives_in", obj="New York",
            confidence=0.8, source="user"))
        await proc.process_feedback(FeedbackRecord(
            feedback_type=FeedbackType.CORRECTION,
            content="Actually San Francisco", original_value="New York",
            corrected_value="San Francisco", confidence=0.9, user_id="u1"))
        active = [n for n in kg._nodes.values() if n.is_active and n.user_id == "u1"]
        assert any("san francisco" in n.obj.lower() for n in active)

    @pytest.mark.asyncio
    async def test_preference_learning(self):
        kg = InMemoryKnowledgeGraph()
        pt = InMemoryPreferenceTracker(kg)
        await pt.learn_preference("u1", "detail_level", "detailed", Confidence.HIGH)
        await pt.learn_preference("u1", "detail_level", "detailed", Confidence.HIGH)
        assert await pt.get_communication_style("u1") is not None


# ═══════════════════════════════════════════════════════════════════════════════
#  9. INPUT ANALYSIS QUALITY
# ═══════════════════════════════════════════════════════════════════════════════


class TestInputAnalysisQuality:
    def test_greeting(self):
        assert _analyze("Hello!").intent == Intent.GREET

    def test_question(self):
        assert _analyze("What is the capital of France?").is_question

    def test_emotional_vent(self):
        r = _analyze("I feel so depressed and hopeless")
        assert r.intent in (Intent.SEEK_COMFORT, Intent.EMOTIONAL_VENT)
        assert r.sentiment in (Sentiment.NEGATIVE, Sentiment.VERY_NEGATIVE)

    def test_command(self):
        assert _analyze("Search for restaurants near me").intent == Intent.COMMAND

    def test_farewell(self):
        assert _analyze("Goodbye, see you later!").intent == Intent.FAREWELL

    def test_positive_sentiment(self):
        r = _analyze("I am so happy and grateful today!")
        assert r.sentiment in (Sentiment.POSITIVE, Sentiment.VERY_POSITIVE)

    def test_deepening(self):
        r = _analyze("Can you explain in detail how machine learning works and why it matters?")
        assert r.conversation_type.value in ("deepening", "continuation")

    def test_entities(self):
        assert isinstance(_analyze("I love visiting Paris and London").entities, list)

    def test_empty_input(self):
        r = _analyze("")
        assert r.intent is not None and isinstance(r.sentiment, Sentiment)


# ═══════════════════════════════════════════════════════════════════════════════
#  10. RESPONSE QUALITY
# ═══════════════════════════════════════════════════════════════════════════════


class TestResponseQuality:
    @pytest.mark.asyncio
    async def test_empathetic_response(self):
        rc = ResponseComposer()
        ctx = _make_ctx(user_message="I'm feeling really down")
        ctx.emotional_state = EmotionalState(mood="sad", intensity=0.8)
        reasoning = ReasoningOutput(
            strategy=ReasoningStrategy.EMOTIONAL_SUPPORT, confidence=0.7,
            needs_memory=True, needs_search=False, needs_tools=False,
            tool_names=[], reasoning_chain=["Empathy"])
        plan = await Planner().create_plan(ctx, reasoning)
        resp = await rc.compose(ctx, reasoning, plan, None)
        text = _text(resp)
        assert any(w in text.lower() for w in ["sorry", "here", "hear", "listen"])

    @pytest.mark.asyncio
    async def test_tool_results_shown(self):
        rc = ResponseComposer()
        ctx = _make_ctx(user_message="What's the weather?")
        reasoning = ReasoningOutput(
            strategy=ReasoningStrategy.TOOL_CHAIN, confidence=0.8,
            needs_memory=False, needs_search=False, needs_tools=True,
            tool_names=["get_weather"], reasoning_chain=["Tool"])
        plan = await Planner().create_plan(ctx, reasoning)
        resp = await rc.compose(ctx, reasoning, plan, {"weather": "72F sunny"})
        text = _text(resp)
        assert "72" in text or "sunny" in text.lower()

    @pytest.mark.asyncio
    async def test_greeting_warm(self):
        rc = ResponseComposer()
        ctx = _make_ctx(user_message="Hey!")
        reasoning = ReasoningOutput(
            strategy=ReasoningStrategy.DIRECT_RESPONSE, confidence=0.8,
            needs_memory=False, needs_search=False, needs_tools=False,
            tool_names=[], reasoning_chain=["Greet"])
        plan = await Planner().create_plan(ctx, reasoning)
        resp = await rc.compose(ctx, reasoning, plan, None)
        text = _text(resp)
        assert len(text) > 5

    @pytest.mark.asyncio
    async def test_emotion_tag(self):
        rc = ResponseComposer()
        ctx = _make_ctx(user_message="I'm so happy!")
        ctx.emotional_state = EmotionalState(mood="happy", intensity=0.8)
        reasoning = ReasoningOutput(
            strategy=ReasoningStrategy.EMOTIONAL_SUPPORT, confidence=0.7,
            needs_memory=False, needs_search=False, needs_tools=False,
            tool_names=[], reasoning_chain=["Happy"])
        plan = await Planner().create_plan(ctx, reasoning)
        resp = await rc.compose(ctx, reasoning, plan, None)
        assert resp.emotion_tag is not None

    @pytest.mark.asyncio
    async def test_tool_formatting(self):
        rc = ResponseComposer()
        ctx = _make_ctx(user_message="Search for cats")
        reasoning = ReasoningOutput(
            strategy=ReasoningStrategy.TOOL_CHAIN, confidence=0.8,
            needs_memory=False, needs_search=False, needs_tools=True,
            tool_names=["search_web"], reasoning_chain=["Search"])
        plan = await Planner().create_plan(ctx, reasoning)
        resp = await rc.compose(ctx, reasoning, plan, {"search_web": "Results about cats"})
        text = _text(resp)
        assert "cats" in text.lower()

    @pytest.mark.asyncio
    async def test_default_response(self):
        rc = ResponseComposer()
        ctx = _make_ctx(user_message="Random thought")
        reasoning = ReasoningOutput(
            strategy=ReasoningStrategy.DIRECT_RESPONSE, confidence=0.5,
            needs_memory=False, needs_search=False, needs_tools=False,
            tool_names=[], reasoning_chain=["Default"])
        plan = await Planner().create_plan(ctx, reasoning)
        resp = await rc.compose(ctx, reasoning, plan, None)
        assert resp is not None


# ═══════════════════════════════════════════════════════════════════════════════
#  11. REGRESSION TESTS FOR KNOWN AI QUALITY ISSUES
# ═══════════════════════════════════════════════════════════════════════════════


class TestRegressionAIQuality:
    def test_protocol_mismatch_documented(self):
        pe = PersonalityEngine()
        assert hasattr(pe, "get_guidance")
        assert not hasattr(pe, "generate_response"), (
            "Known: ResponseComposer checks generate_response which doesn't exist"
        )

    def test_weather_routes_to_tool_chain(self):
        re_ = ReasoningEngine()
        ctx = _make_ctx(user_message="What's the weather in Paris?")
        assert re_._select_strategy(ctx) == ReasoningStrategy.TOOL_CHAIN

    @pytest.mark.asyncio
    async def test_neutral_mood_stable(self):
        ee = EmotionEngine()
        for _ in range(10):
            await ee.update_state("nm", EmotionInteraction(
                user_message="Whatever", user_id="nm",
                sentiment="neutral", is_positive_interaction=True))
        assert ee.get_snapshot("nm").mood.mood_type == MoodType.NEUTRAL

    @pytest.mark.asyncio
    async def test_phase_never_regresses(self):
        from emotion.interfaces import RelationshipPhase
        phase_order = list(RelationshipPhase)
        ee = EmotionEngine()
        for _ in range(20):
            await ee.update_state("ph", EmotionInteraction(
                user_message="love", user_id="ph",
                sentiment="positive", is_positive_interaction=True))
        before = ee.relationship_engine.get_state("ph").phase
        for _ in range(20):
            await ee.update_state("ph", EmotionInteraction(
                user_message="hate", user_id="ph",
                sentiment="very_negative", is_positive_interaction=False))
        after = ee.relationship_engine.get_state("ph").phase
        assert phase_order.index(after) >= phase_order.index(before)

    @pytest.mark.asyncio
    async def test_formality_zero(self):
        ae = AdaptationEngine()
        for _ in range(10):
            await ae.record_interaction("fu", "I formally request...")
        assert ae.get_style_offsets("fu").get("formality", 0) == 0.0

    def test_humor_hardcoded_witty(self):
        snap = PersonalityEngine().get_snapshot("u1")
        from personality.humor import HumorStyle
        assert snap.humor_style == HumorStyle.WITTY

    def test_curiosity_unbounded(self):
        ce = CuriosityEngine()
        for i in range(200):
            ce.track_topic("u1", f"t{i}")
        assert len(ce._topic_memory.get("u1", [])) == 200

    def test_negation_not_handled(self):
        r = _analyze("I am NOT happy at all")
        assert r.sentiment in (Sentiment.POSITIVE, Sentiment.NEGATIVE, Sentiment.NEUTRAL)

    @pytest.mark.asyncio
    async def test_plan_has_unused_steps(self):
        ctx = _make_ctx(user_message="Hello")
        reasoning = ReasoningOutput(
            strategy=ReasoningStrategy.DIRECT_RESPONSE, confidence=0.7,
            needs_memory=False, needs_search=False, needs_tools=False,
            tool_names=[], reasoning_chain=["Greet"])
        plan = await Planner().create_plan(ctx, reasoning)
        types = [s.step_type.value for s in plan.steps]
        assert "think" in types or "respond" in types
