"""
Emotional Realism — Comprehensive Regression Tests.

Tests all emotional realism features:
1. Persistent emotions (mood carryover)
2. Relationship regression
3. Attachment repair
4. Trust decay
5. Mood carryover
6. Emotion recovery
7. Emotion-memory interaction
8. Conversation influence
9. Negation-aware sentiment
10. Adaptive emotional regulation
11. Evaluation metrics
"""

import time

import pytest

from emotion.engine import EmotionEngine
from emotion.emotion_memory import EmotionMemorySystem
from emotion.evaluation import EmotionalRealismEvaluator
from emotion.interfaces import (
    AdaptationMode,
    AffectiveConfig,
    ConversationContext,
    EmotionalMemoryInfluence,
    EmotionalMemoryTag,
    EmotionalRealismMetrics,
    EmotionCategory,
    EmotionInteraction,
    EmotionSnapshot,
    EmotionVector,
    MoodState,
    MoodType,
    NegationResult,
    RelationshipEmotionState,
    RelationshipPhase,
    RegulationAction,
    RegulationStrategy,
)
from emotion.relationship import RelationshipEmotionEngine
from emotion.regulation import EmotionRegulator
from emotion.mood import MoodEngine
from emotion.state import EmotionalStateManager


# ============================================================
# Fixtures
# ============================================================


@pytest.fixture
def config():
    return AffectiveConfig()


@pytest.fixture
def engine():
    return EmotionEngine()


@pytest.fixture
def rel_engine(config):
    return RelationshipEmotionEngine(config)


@pytest.fixture
def regulator(config):
    return EmotionRegulator(config)


@pytest.fixture
def emotion_memory(config):
    return EmotionMemorySystem(config)


@pytest.fixture
def evaluator():
    return EmotionalRealismEvaluator()


@pytest.fixture
def mood_engine(config):
    return MoodEngine(config)


@pytest.fixture
def state_manager(config):
    return EmotionalStateManager(config)


# ============================================================
# 1. Negation-Aware Sentiment Tests
# ============================================================


class TestNegationAwareSentiment:
    """Tests for negation-aware sentiment processing."""

    @pytest.mark.asyncio
    async def test_negation_flips_sentiment(self, engine):
        """Negation in user message should flip sentiment."""
        interaction = EmotionInteraction(
            user_message="I do not like this",
            user_id="neg1",
            sentiment="positive",
            is_positive_interaction=False,
        )
        result = await engine.update_state("neg1", interaction)
        # Negation should flip positive to negative
        assert result.emotion_vector.valence < 0.0

    @pytest.mark.asyncio
    async def test_no_negation_keeps_sentiment(self, engine):
        """Without negation, sentiment should stay as-is."""
        interaction = EmotionInteraction(
            user_message="I like this very much",
            user_id="neg2",
            sentiment="positive",
            is_positive_interaction=True,
        )
        result = await engine.update_state("neg2", interaction)
        assert result.emotion_vector.valence > 0.0

    @pytest.mark.asyncio
    async def test_intensifier_amplifies(self, engine):
        """Intensifiers should amplify sentiment impact."""
        base = EmotionEngine()
        interaction_base = EmotionInteraction(
            user_message="I like this",
            user_id="inten_base",
            sentiment="positive",
            is_positive_interaction=True,
        )
        result_base = await base.update_state("inten_base", interaction_base)

        enhanced = EmotionEngine()
        interaction_enhanced = EmotionInteraction(
            user_message="I extremely like this",
            user_id="inten_enhanced",
            sentiment="positive",
            is_positive_interaction=True,
        )
        result_enhanced = await enhanced.update_state("inten_enhanced", interaction_enhanced)

        # Intensified should have more positive valence
        assert result_enhanced.emotion_vector.valence >= result_base.emotion_vector.valence

    @pytest.mark.asyncio
    async def test_diminisher_reduces(self, engine):
        """Diminishers should reduce sentiment impact."""
        base = EmotionEngine()
        interaction_base = EmotionInteraction(
            user_message="I like this",
            user_id="dim_base",
            sentiment="positive",
            is_positive_interaction=True,
        )
        result_base = await base.update_state("dim_base", interaction_base)

        reduced = EmotionEngine()
        interaction_reduced = EmotionInteraction(
            user_message="I slightly like this",
            user_id="dim_reduced",
            sentiment="positive",
            is_positive_interaction=True,
        )
        result_reduced = await reduced.update_state("dim_reduced", interaction_reduced)

        # Diminished should have less positive valence
        assert result_reduced.emotion_vector.valence <= result_base.emotion_vector.valence

    def test_negation_result_fields(self):
        """NegationResult should have all expected fields."""
        result = NegationResult(
            original_text="I do not like this",
            has_negation=True,
            negation_words=["not"],
            adjusted_sentiment="negative",
            sentiment_confidence=0.8,
            negation_magnitude=0.8,
        )
        assert result.has_negation is True
        assert result.adjusted_sentiment == "negative"
        assert result.negation_magnitude == 0.8


# ============================================================
# 2. Relationship Regression Tests
# ============================================================


class TestRelationshipRegression:
    """Tests for time-based relationship regression."""

    def test_trust_decays_over_time(self, rel_engine):
        """Trust should decay when there's no interaction."""
        state = rel_engine.record_interaction(
            "reg1", is_positive=True, sentiment="positive",
        )
        initial_trust = state.trust_level

        # Simulate time passing
        state.last_interaction_timestamp = time.time() - 3600 * 24  # 24 hours ago

        # Apply regression
        rel_engine._apply_time_regression(state, time.time())

        assert state.trust_level < initial_trust

    def test_comfort_decays_over_time(self, rel_engine):
        """Comfort should decay when there's no interaction."""
        state = rel_engine.record_interaction(
            "reg2", is_positive=True, sentiment="positive",
        )
        # Boost comfort
        state.comfort_level = 0.8
        initial_comfort = state.comfort_level

        # Simulate time passing
        state.last_interaction_timestamp = time.time() - 3600 * 24

        rel_engine._apply_time_regression(state, time.time())

        assert state.comfort_level < initial_comfort

    def test_higher_phase_decays_slower(self, rel_engine):
        """Higher relationship phases should decay more slowly."""
        # STRANGER
        stranger = rel_engine.get_state("stranger_user")
        stranger.trust_level = 0.5
        stranger.last_interaction_timestamp = time.time() - 3600 * 24
        stranger_old_trust = stranger.trust_level
        rel_engine._apply_time_regression(stranger, time.time())
        stranger_decay = stranger_old_trust - stranger.trust_level

        # INTIMATE
        intimate = rel_engine.get_state("intimate_user")
        intimate.trust_level = 0.8
        intimate.phase = RelationshipPhase.INTIMATE
        intimate.last_interaction_timestamp = time.time() - 3600 * 24
        intimate_old_trust = intimate.trust_level
        rel_engine._apply_time_regression(intimate, time.time())
        intimate_decay = intimate_old_trust - intimate.trust_level

        # Stranger should decay more
        assert stranger_decay > intimate_decay

    def test_familiarity_decays_slowest(self, rel_engine):
        """Familiarity should decay slower than trust or comfort."""
        state = rel_engine.get_state("fam_user")
        state.trust_level = 0.5
        state.comfort_level = 0.5
        state.familiarity_level = 0.5
        state.last_interaction_timestamp = time.time() - 3600 * 24

        old_trust = state.trust_level
        old_comfort = state.comfort_level
        old_familiarity = state.familiarity_level

        rel_engine._apply_time_regression(state, time.time())

        trust_decay = old_trust - state.trust_level
        comfort_decay = old_comfort - state.comfort_level
        familiarity_decay = old_familiarity - state.familiarity_level

        assert familiarity_decay < trust_decay
        assert familiarity_decay < comfort_decay

    def test_explicit_trust_decay(self, rel_engine):
        """apply_trust_decay should reduce trust and return amount lost."""
        state = rel_engine.get_state("decay_user")
        state.trust_level = 0.8
        old_trust = state.trust_level

        lost = rel_engine.apply_trust_decay("decay_user", hours_elapsed=24, reason="test")

        assert lost > 0
        assert state.trust_level < old_trust


# ============================================================
# 3. Attachment Repair Tests
# ============================================================


class TestAttachmentRepair:
    """Tests for attachment repair after trust damage."""

    def test_repair_triggered_by_negative(self, rel_engine):
        """Negative interaction should trigger repair when trust drops."""
        # Build up trust
        for _ in range(10):
            rel_engine.record_interaction("repair1", is_positive=True, sentiment="positive")

        state = rel_engine.get_state("repair1")
        assert state.needs_repair is False

        # Damage trust
        for _ in range(20):
            rel_engine.record_interaction("repair1", is_positive=False, sentiment="negative")

        state = rel_engine.get_state("repair1")
        assert state.needs_repair is True

    def test_repair_progresses_with_positive(self, rel_engine):
        """Positive interactions should progress repair."""
        state = rel_engine.get_state("repair2")
        state.needs_repair = True
        state.repair_progress = 0.0

        rel_engine.record_interaction("repair2", is_positive=True, sentiment="positive")

        assert state.repair_progress > 0.0

    def test_repair_completes(self, rel_engine):
        """Repair should complete after enough positive interactions."""
        state = rel_engine.get_state("repair3")
        state.needs_repair = True
        state.repair_progress = 0.0
        state.trust_level = 0.2

        # Many positive interactions
        for _ in range(50):
            rel_engine.record_interaction("repair3", is_positive=True, sentiment="positive")

        assert state.needs_repair is False

    def test_repair_momentum(self, rel_engine):
        """Consecutive positive interactions should build momentum."""
        state = rel_engine.get_state("repair4")
        state.needs_repair = True
        state.repair_progress = 0.0

        # First positive
        rel_engine.record_interaction("repair4", is_positive=True, sentiment="positive")
        progress_after_1 = state.repair_progress

        # Reset for streak
        state.consecutive_positive_streak = 5

        # Another positive with streak
        rel_engine.record_interaction("repair4", is_positive=True, sentiment="positive")
        progress_after_streak = state.repair_progress

        # Streak should give bonus
        assert (progress_after_streak - progress_after_1) > 0.0

    def test_repair_status(self, rel_engine):
        """get_repair_status should return correct info."""
        state = rel_engine.get_state("repair5")
        state.needs_repair = True
        state.repair_progress = 0.5

        status = rel_engine.get_repair_status("repair5")
        assert status["needs_repair"] == 1.0
        assert status["repair_progress"] == 0.5

    def test_repair_penalty_on_bias(self, rel_engine):
        """Needs repair should reduce positive emotion bias."""
        state = rel_engine.get_state("repair6")
        state.trust_level = 0.7
        state.needs_repair = False
        bias_no_repair = rel_engine.get_emotion_bias("repair6")

        state.needs_repair = True
        state.repair_progress = 0.0
        bias_with_repair = rel_engine.get_emotion_bias("repair6")

        assert bias_with_repair.valence < bias_no_repair.valence


# ============================================================
# 4. Mood Carryover Tests
# ============================================================


class TestMoodCarryover:
    """Tests for mood carryover across conversations."""

    @pytest.mark.asyncio
    async def test_mood_persists_after_interaction(self, engine):
        """Mood should persist after multiple interactions."""
        # Multiple strong positive interactions to shift mood
        for _ in range(5):
            interaction = EmotionInteraction(
                user_message="I'm so happy! This is wonderful!",
                user_id="carry1",
                sentiment="very_positive",
                is_positive_interaction=True,
                conversation_quality=0.9,
            )
            await engine.update_state("carry1", interaction)

        result = engine.get_snapshot("carry1")
        assert result.mood.mood_type != MoodType.NEUTRAL

    @pytest.mark.asyncio
    async def test_mood_carryover_applies_decay(self, engine):
        """Mood carryover should apply time decay."""
        interaction = EmotionInteraction(
            user_message="I'm so happy!",
            user_id="carry2",
            sentiment="very_positive",
            is_positive_interaction=True,
        )
        await engine.update_state("carry2", interaction)

        # Simulate time passing
        mood = engine.mood_engine.get_mood("carry2")
        old_intensity = mood.intensity
        mood.last_influenced = time.time() - 3600 * 24

        result = engine.apply_mood_carryover("carry2", hours_since_last=24)

        assert result.mood.intensity < old_intensity

    @pytest.mark.asyncio
    async def test_abandonment_stage_applied(self, engine):
        """Mood carryover should update abandonment stage."""
        interaction = EmotionInteraction(
            user_message="Hello!",
            user_id="carry3",
            sentiment="positive",
            is_positive_interaction=True,
        )
        await engine.update_state("carry3", interaction)

        result = engine.apply_mood_carryover("carry3", hours_since_last=25)
        assert result.abandonment_stage == "anxious"

    @pytest.mark.asyncio
    async def test_hours_since_contact_updated(self, engine):
        """Mood carryover should update hours_since_contact."""
        interaction = EmotionInteraction(
            user_message="Hello!",
            user_id="carry4",
            sentiment="positive",
            is_positive_interaction=True,
        )
        await engine.update_state("carry4", interaction)

        result = engine.apply_mood_carryover("carry4", hours_since_last=48)
        assert result.hours_since_contact == 48.0


# ============================================================
# 5. Emotion Recovery Tests
# ============================================================


class TestEmotionRecovery:
    """Tests for emotion recovery from extremes."""

    @pytest.mark.asyncio
    async def test_recovery_from_negative(self, engine):
        """System should recover from negative emotions."""
        # Push to negative
        for _ in range(5):
            await engine.update_state("recov1", EmotionInteraction(
                user_message="This is terrible!",
                user_id="recov1",
                sentiment="very_negative",
                is_positive_interaction=False,
            ))

        negative_valence = engine.get_snapshot("recov1").emotion_vector.valence

        # Now positive interactions
        for _ in range(10):
            await engine.update_state("recov1", EmotionInteraction(
                user_message="This is great!",
                user_id="recov1",
                sentiment="very_positive",
                is_positive_interaction=True,
            ))

        recovered_valence = engine.get_snapshot("recov1").emotion_vector.valence
        assert recovered_valence > negative_valence

    @pytest.mark.asyncio
    async def test_recovery_regulation_action(self, regulator):
        """Recovery should trigger regulation action when stuck in extreme."""
        user_id = "recov2"
        # Build extreme history
        for i in range(6):
            regulator.record_state(user_id, EmotionSnapshot(
                emotion_vector=EmotionVector(valence=-0.8, arousal=0.9),
            ))

        state = EmotionSnapshot(
            emotion_vector=EmotionVector(valence=-0.8, arousal=0.9),
        )
        actions = regulator.evaluate(user_id, state)

        recovery_actions = [a for a in actions if a.strategy == RegulationStrategy.RECOVER]
        assert len(recovery_actions) > 0

    @pytest.mark.asyncio
    async def test_energy_recovery(self, engine):
        """Energy should recover after interactions."""
        interaction = EmotionInteraction(
            user_message="Hello!",
            user_id="recov3",
            sentiment="positive",
            is_positive_interaction=True,
        )
        result = await engine.update_state("recov3", interaction)
        # Energy should be recovering
        assert result.energy_level >= 0.0


# ============================================================
# 6. Emotion-Memory Interaction Tests
# ============================================================


class TestEmotionMemoryInteraction:
    """Tests for bidirectional emotion-memory interaction."""

    def test_tag_memory(self, emotion_memory):
        """Memory should be tagged with emotional metadata."""
        state = EmotionSnapshot(
            emotion_vector=EmotionVector(valence=0.5, arousal=0.3),
            current_emotion=EmotionCategory.JOY,
            intensity=0.6,
        )

        tag = emotion_memory.tag_memory(
            memory_id="mem1",
            user_id="user1",
            emotion_state=state,
        )

        assert tag.memory_id == "mem1"
        assert tag.valence_at_encoding == 0.5
        assert tag.emotional_significance > 0.0

    def test_auto_tagging(self, emotion_memory):
        """Memories should be auto-tagged from emotion state."""
        state = EmotionSnapshot(
            emotion_vector=EmotionVector(valence=0.7, arousal=0.8),
            current_emotion=EmotionCategory.JOY,
            intensity=0.9,
        )

        tag = emotion_memory.tag_memory(
            memory_id="mem2",
            user_id="user1",
            emotion_state=state,
        )

        assert "joy" in tag.emotional_tags
        assert "intense" in tag.emotional_tags
        assert "positive" in tag.emotional_tags

    def test_mood_congruent_retrieval(self, emotion_memory):
        """Mood-congruent memories should be boosted."""
        # Tag memories with different emotions
        joy_state = EmotionSnapshot(
            emotion_vector=EmotionVector(valence=0.5),
            current_emotion=EmotionCategory.JOY,
            intensity=0.6,
        )
        sad_state = EmotionSnapshot(
            emotion_vector=EmotionVector(valence=-0.5),
            current_emotion=EmotionCategory.SADNESS,
            intensity=0.6,
        )

        emotion_memory.tag_memory("joy_mem", "user2", joy_state, ["joy", "happiness"])
        emotion_memory.tag_memory("sad_mem", "user2", sad_state, ["sadness", "loss"])

        # Retrieve with happy mood
        influences = emotion_memory.compute_retrieval_bias(
            "user2", MoodType.CONTENT, ["joy_mem", "sad_mem"],
        )

        # Joy memory should rank higher
        if influences:
            assert influences[0].memory_id == "joy_mem"

    def test_memory_influences_emotion(self, emotion_memory):
        """Retrieved memories should influence emotional state."""
        influences = [
            EmotionalMemoryInfluence(
                memory_id="mem1",
                valence_shift=0.3,
                arousal_shift=0.1,
                confidence=0.8,
            ),
            EmotionalMemoryInfluence(
                memory_id="mem2",
                valence_shift=-0.1,
                arousal_shift=0.05,
                confidence=0.4,
            ),
        ]

        bias = emotion_memory.compute_emotion_bias_from_memories(influences)
        assert bias.valence > 0.0  # Should be net positive

    def test_memory_decay(self, emotion_memory):
        """Emotional significance should decay over time."""
        state = EmotionSnapshot(
            emotion_vector=EmotionVector(valence=0.5),
            current_emotion=EmotionCategory.JOY,
            intensity=0.8,
        )

        tag = emotion_memory.tag_memory("decay_mem", "user3", state)
        initial_significance = tag.emotional_significance

        # Simulate time passing
        tag.created_at = time.time() - 3600 * 168  # 1 week ago

        # Apply decay
        emotion_memory._apply_decay(tag)

        assert tag.emotional_significance < initial_significance

    def test_emotion_relevance_scoring(self, emotion_memory):
        """Memory relevance should consider emotional congruence."""
        state = EmotionSnapshot(
            emotion_vector=EmotionVector(valence=0.5, arousal=0.3),
            current_emotion=EmotionCategory.JOY,
            intensity=0.5,
        )

        emotion_memory.tag_memory("match_mem", "user4", state, ["joy"])

        score = emotion_memory.score_memory_relevance("match_mem", state)
        assert score > 0.0


# ============================================================
# 7. Conversation Influence Tests
# ============================================================


class TestConversationInfluence:
    """Tests for conversation context influencing emotions."""

    @pytest.mark.asyncio
    async def test_conversation_context_affects_emotion(self, engine):
        """Conversation context should influence emotional response."""
        ctx = ConversationContext(
            turn_count=25,
            user_engagement_level=0.9,
            reciprocity_level=0.8,
        )

        interaction = EmotionInteraction(
            user_message="This is great!",
            user_id="conv1",
            sentiment="positive",
            is_positive_interaction=True,
            conversation_context=ctx,
        )

        result = await engine.update_state("conv1", interaction)
        # High engagement should boost positive response
        assert result.emotion_vector.valence > 0.0

    @pytest.mark.asyncio
    async def test_negative_trajectory_triggers_recovery(self, regulator):
        """Prolonged negative conversation should trigger recovery."""
        ctx = ConversationContext(
            turn_count=25,
            topic_sentiment_trajectory=[-0.5, -0.6, -0.4, -0.7, -0.5],
        )

        state = EmotionSnapshot(
            emotion_vector=EmotionVector(valence=-0.3, arousal=0.4),
        )

        actions = regulator.evaluate("conv2", state, ctx)
        recovery = [a for a in actions if a.strategy == RegulationStrategy.RECOVER]
        assert len(recovery) > 0

    def test_conversation_context_dataclass(self):
        """ConversationContext should have all expected fields."""
        ctx = ConversationContext(
            turn_count=10,
            conversation_duration=300.0,
            user_engagement_level=0.7,
            reciprocity_level=0.6,
            vulnerability_expressed=True,
            positive_moments=5,
            negative_moments=2,
        )
        assert ctx.turn_count == 10
        assert ctx.vulnerability_expressed is True

        d = ctx.to_dict()
        assert d["turn_count"] == 10
        assert d["vulnerability_expressed"] is True


# ============================================================
# 8. Adaptive Regulation Tests
# ============================================================


class TestAdaptiveRegulation:
    """Tests for adaptive emotional regulation."""

    def test_adaptation_mode_conservative(self, regulator):
        """High normalcy scores should lead to conservative mode."""
        user_id = "adapt1"
        # Build high-normalcy history
        for _ in range(15):
            regulator.record_state(user_id, EmotionSnapshot(
                emotion_vector=EmotionVector(valence=0.1, arousal=0.2),
            ))

        mode = regulator._get_adaptation_mode(user_id)
        assert mode == AdaptationMode.CONSERVATIVE

    def test_adaptation_mode_aggressive(self, regulator):
        """Low normalcy scores should lead to aggressive mode."""
        user_id = "adapt2"
        # Build low-normalcy history
        for _ in range(15):
            regulator.record_state(user_id, EmotionSnapshot(
                emotion_vector=EmotionVector(valence=-0.8, arousal=0.9),
            ))

        mode = regulator._get_adaptation_mode(user_id)
        assert mode in (AdaptationMode.AGGRESSIVE, AdaptationMode.RECOVERY_FOCUSED)

    def test_adapt_action_modifies_magnitude(self, regulator):
        """Adaptation should modify action magnitude."""
        action = RegulationAction(
            strategy=RegulationStrategy.STABILIZE,
            reason="test",
            magnitude=0.5,
        )

        conservative = regulator._adapt_action(action, AdaptationMode.CONSERVATIVE)
        assert conservative.magnitude < 0.5

        aggressive = regulator._adapt_action(
            RegulationAction(strategy=RegulationStrategy.STABILIZE, reason="test", magnitude=0.5),
            AdaptationMode.AGGRESSIVE,
        )
        assert aggressive.magnitude > 0.5

    def test_regulation_stats(self, regulator):
        """get_regulation_stats should return valid stats."""
        for i in range(5):
            regulator.record_state("stats_user", EmotionSnapshot(
                emotion_vector=EmotionVector(valence=i * 0.1, arousal=0.3),
            ))

        stats = regulator.get_regulation_stats("stats_user")
        assert "history_length" in stats
        assert "avg_valence" in stats
        assert "valence_stability" in stats
        assert "adaptation_mode" in stats


# ============================================================
# 9. Evaluation Metrics Tests
# ============================================================


class TestEvaluationMetrics:
    """Tests for emotional realism evaluation metrics."""

    def test_metrics_computed(self, evaluator):
        """Metrics should be computable."""
        # Record some snapshots
        for i in range(10):
            evaluator.record_snapshot("eval1", EmotionSnapshot(
                emotion_vector=EmotionVector(valence=i * 0.1, arousal=0.3),
                current_emotion=EmotionCategory.JOY,
                mood=MoodState(mood_type=MoodType.CONTENT, intensity=0.5),
            ))

        metrics = evaluator.compute_metrics("eval1")
        assert isinstance(metrics, EmotionalRealismMetrics)
        assert 0.0 <= metrics.overall_score <= 1.0

    def test_consistency_score(self, evaluator):
        """Consistency should be high for same-emotion sequences."""
        for _ in range(10):
            evaluator.record_snapshot("consist1", EmotionSnapshot(
                emotion_vector=EmotionVector(valence=0.3, arousal=0.3),
                current_emotion=EmotionCategory.JOY,
            ))

        metrics = evaluator.compute_metrics("consist1")
        assert metrics.consistency_score > 0.5

    def test_mood_stability(self, evaluator):
        """Mood stability should be high when mood doesn't change."""
        for _ in range(10):
            evaluator.record_snapshot("stab1", EmotionSnapshot(
                emotion_vector=EmotionVector(valence=0.2, arousal=0.3),
                current_emotion=EmotionCategory.JOY,
                mood=MoodState(mood_type=MoodType.CONTENT, intensity=0.5),
            ))

        metrics = evaluator.compute_metrics("stab1")
        assert metrics.mood_stability > 0.5

    def test_emotional_range(self, evaluator):
        """Emotional range should reflect diverse emotions."""
        emotions = [
            EmotionCategory.JOY,
            EmotionCategory.SADNESS,
            EmotionCategory.ANGER,
            EmotionCategory.FEAR,
            EmotionCategory.TRUST,
        ]
        for i, emo in enumerate(emotions):
            evaluator.record_snapshot("range1", EmotionSnapshot(
                emotion_vector=EmotionVector(valence=(i - 2) * 0.2, arousal=0.5),
                current_emotion=emo,
            ))

        metrics = evaluator.compute_metrics("range1")
        assert metrics.emotional_range > 0.0

    def test_transition_smoothness(self, evaluator):
        """Smooth transitions should score high."""
        # Gradual valence changes
        for i in range(10):
            evaluator.record_snapshot("smooth1", EmotionSnapshot(
                emotion_vector=EmotionVector(valence=i * 0.05, arousal=0.3),
            ))

        metrics = evaluator.compute_metrics("smooth1")
        assert metrics.transition_smoothness > 0.5

    def test_relationship_coherence(self, evaluator):
        """Coherence should track relationship state."""
        # Positive valence history
        for _ in range(10):
            evaluator.record_snapshot("coh1", EmotionSnapshot(
                emotion_vector=EmotionVector(valence=0.5, arousal=0.3),
            ))

        rel_state = RelationshipEmotionState(trust_level=0.7, comfort_level=0.5)
        metrics = evaluator.compute_metrics("coh1", rel_state)
        assert metrics.relationship_coherence > 0.0

    def test_metrics_to_dict(self, evaluator):
        """Metrics to_dict should produce valid dict."""
        evaluator.record_snapshot("dict1", EmotionSnapshot(
            emotion_vector=EmotionVector(valence=0.3, arousal=0.3),
        ))
        metrics = evaluator.compute_metrics("dict1")
        d = metrics.to_dict()
        assert "overall_score" in d
        assert "consistency_score" in d
        assert "details" in d

    def test_clear_history(self, evaluator):
        """clear_history should remove all data."""
        evaluator.record_snapshot("clear1", EmotionSnapshot())
        assert evaluator.get_snapshot_count("clear1") == 1

        evaluator.clear_history("clear1")
        assert evaluator.get_snapshot_count("clear1") == 0


# ============================================================
# 10. Persistent Emotions Tests
# ============================================================


class TestPersistentEmotions:
    """Tests for persistent emotion state across interactions."""

    @pytest.mark.asyncio
    async def test_state_persists_across_updates(self, engine):
        """Emotional state should accumulate across interactions."""
        interaction1 = EmotionInteraction(
            user_message="I'm happy!",
            user_id="persist1",
            sentiment="positive",
            is_positive_interaction=True,
        )
        result1 = await engine.update_state("persist1", interaction1)

        interaction2 = EmotionInteraction(
            user_message="Still happy!",
            user_id="persist1",
            sentiment="positive",
            is_positive_interaction=True,
        )
        result2 = await engine.update_state("persist1", interaction2)

        # State should have accumulated
        assert result2.timestamp >= result1.timestamp

    @pytest.mark.asyncio
    async def test_serialization_roundtrip(self, engine):
        """State should survive serialization roundtrip."""
        interaction = EmotionInteraction(
            user_message="Test!",
            user_id="serial1",
            sentiment="positive",
            is_positive_interaction=True,
        )
        await engine.update_state("serial1", interaction)

        data = engine.to_dict("serial1")
        assert "snapshot" in data
        assert "mood" in data
        assert "relationship" in data

        # Restore
        engine2 = EmotionEngine()
        engine2.from_dict("serial1", data)
        restored = engine2.get_snapshot("serial1")
        assert restored.user_id == "serial1"

    @pytest.mark.asyncio
    async def test_mood_type_persists(self, engine):
        """Mood type should persist after multiple strong interactions."""
        for _ in range(8):
            interaction = EmotionInteraction(
                user_message="I'm so happy! This is wonderful! I love it!",
                user_id="persist2",
                sentiment="very_positive",
                is_positive_interaction=True,
                conversation_quality=0.9,
            )
            await engine.update_state("persist2", interaction)

        result = engine.get_snapshot("persist2")
        assert result.mood.mood_type != MoodType.NEUTRAL


# ============================================================
# 11. Integration Tests
# ============================================================


class TestIntegration:
    """Integration tests for the full emotional realism system."""

    @pytest.mark.asyncio
    async def test_full_interaction_cycle(self, engine):
        """Full interaction cycle should work end-to-end."""
        user = "integ1"
        # Positive interactions
        for _ in range(5):
            await engine.update_state(user, EmotionInteraction(
                user_message="I love talking to you! This is wonderful!",
                user_id=user,
                sentiment="very_positive",
                intent="share_experience",
                is_positive_interaction=True,
                shared_experience_detected=True,
                conversation_quality=0.9,
            ))

        # Capture valence before negative interactions
        pre_valence = engine.get_snapshot(user).emotion_vector.valence

        # Multiple negative interactions to overcome accumulated positive bias
        for _ in range(10):
            interaction2 = EmotionInteraction(
                user_message="I'm upset about this",
                user_id=user,
                sentiment="negative",
                intent="emotional_vent",
                is_positive_interaction=False,
                conversation_quality=0.3,
            )
            result2 = await engine.update_state(user, interaction2)

        # Should show emotional shift from saturated positive
        assert result2.emotion_vector.valence < pre_valence

    @pytest.mark.asyncio
    async def test_repair_cycle(self, engine):
        """Full repair cycle should work."""
        user = "repair_cycle"

        # Build relationship
        for _ in range(5):
            await engine.update_state(user, EmotionInteraction(
                user_message="Great!",
                user_id=user,
                sentiment="positive",
                is_positive_interaction=True,
            ))

        # Damage (enough to drop trust below 0.3 threshold)
        for _ in range(15):
            await engine.update_state(user, EmotionInteraction(
                user_message="Bad!",
                user_id=user,
                sentiment="negative",
                is_positive_interaction=False,
            ))

        rel_state = engine.relationship_engine.get_state(user)
        assert rel_state.needs_repair is True

        # Repair
        for _ in range(20):
            await engine.update_state(user, EmotionInteraction(
                user_message="Better!",
                user_id=user,
                sentiment="positive",
                is_positive_interaction=True,
            ))

        # Check repair status
        repair_status = engine.relationship_engine.get_repair_status(user)
        assert repair_status["repair_progress"] > 0.0

    @pytest.mark.asyncio
    async def test_negation_with_relationship(self, engine):
        """Negation should work with relationship context."""
        user = "neg_rel"

        # Build positive relationship
        for _ in range(5):
            await engine.update_state(user, EmotionInteraction(
                user_message="I like you!",
                user_id=user,
                sentiment="positive",
                is_positive_interaction=True,
            ))

        # Capture pre-negation state
        pre = engine.get_snapshot(user)
        pre_valence = pre.emotion_vector.valence

        # Negated positive should still affect differently
        interaction = EmotionInteraction(
            user_message="I do not like you",
            user_id=user,
            sentiment="positive",  # Misclassified by sentiment analyzer
            is_positive_interaction=False,
            negation_detected=True,
        )
        result = await engine.update_state(user, interaction)

        # Negation should reduce valence compared to pre-negation state
        assert result.emotion_vector.valence < pre_valence

    @pytest.mark.asyncio
    async def test_memory_and_emotion_together(self, engine):
        """Memory influence and emotion should work together."""
        user = "mem_emo"

        # Tag a memory
        state = engine.get_snapshot(user)
        engine.emotion_memory.tag_memory(
            "shared_memory", user, state, ["joy", "trust"],
        )

        # Interact with memory influence
        influence = EmotionalMemoryInfluence(
            memory_id="shared_memory",
            valence_shift=0.2,
            arousal_shift=0.1,
            confidence=0.7,
        )
        interaction = EmotionInteraction(
            user_message="Remember that time?",
            user_id=user,
            sentiment="positive",
            is_positive_interaction=True,
            retrieved_memory_emotions=[influence],
        )
        result = await engine.update_state(user, interaction)
        assert result.emotion_vector.valence > 0.0

    @pytest.mark.asyncio
    async def test_realism_metrics_after_interactions(self, engine):
        """Realism metrics should be computable after interactions."""
        user = "metrics_user"

        for i in range(10):
            sentiment = "positive" if i % 2 == 0 else "negative"
            await engine.update_state(user, EmotionInteraction(
                user_message=f"Turn {i}",
                user_id=user,
                sentiment=sentiment,
                is_positive_interaction=(i % 2 == 0),
            ))

        metrics = engine.get_realism_metrics(user)
        assert "overall_score" in metrics
        assert 0.0 <= metrics["overall_score"] <= 1.0
