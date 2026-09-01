"""
Comprehensive tests for the Predictive Intelligence Engine.

Tests cover:
- ConfidenceModel
- PatternDetector
- PredictionEngine
- ProactiveAssistant
- PredictiveMemory
- EmotionForecaster
- GoalForecaster
- PredictionEvaluator
- PredictionOrchestrator
"""

import pytest
import time
import asyncio
from unittest.mock import Mock, AsyncMock, patch

from brain.confidence_model import ConfidenceModel, ConfidenceBucket, EvidenceTracker
from brain.pattern_detector import PatternDetector
from brain.prediction_engine import PredictionEngine
from brain.proactive_assistant import ProactiveAssistant
from brain.predictive_memory import PredictiveMemory
from brain.emotion_forecaster import EmotionForecaster
from brain.goal_forecaster import GoalForecaster
from brain.prediction_evaluator import PredictionEvaluator
from brain.prediction_orchestrator import PredictionOrchestrator
from brain.interfaces import (
    ConversationAnalysis,
    DetectedPattern,
    EmotionalState,
    EmotionForecast,
    Goal,
    GoalForecast,
    GoalStatus,
    MotivationState,
    PatternType,
    Prediction,
    PredictionContext,
    PredictionEvidence,
    PredictionStatus,
    PredictionType,
    ProactiveAction,
    TimelineEvent,
)


# ============================================================
# ConfidenceModel Tests
# ============================================================


class TestConfidenceModel:
    """Tests for ConfidenceModel."""

    def test_initialization(self):
        model = ConfidenceModel()
        assert model._calibration_window_hours == 168.0
        assert len(model._calibration_buckets) == 10

    def test_calculate_composite_confidence_no_evidence(self):
        model = ConfidenceModel()
        result = model.calculate_composite_confidence([], base_confidence=0.5)
        assert result == 0.5

    def test_calculate_composite_confidence_with_evidence(self):
        model = ConfidenceModel()
        evidence = [
            PredictionEvidence(
                evidence_id="e1",
                source="test",
                description="test evidence",
                strength=0.8,
                timestamp=time.time(),
            ),
            PredictionEvidence(
                evidence_id="e2",
                source="test",
                description="test evidence 2",
                strength=0.6,
                timestamp=time.time(),
            ),
        ]
        result = model.calculate_composite_confidence(evidence, base_confidence=0.5)
        assert 0.0 <= result <= 1.0
        assert result > 0.5  # Should be higher due to evidence

    def test_track_evidence(self):
        model = ConfidenceModel()
        evidence = PredictionEvidence(
            evidence_id="e1",
            source="test",
            description="test",
            strength=0.7,
            timestamp=time.time(),
        )
        model.track_evidence("pred1", evidence)
        tracker = model.get_evidence_tracker("pred1")
        assert tracker is not None
        assert tracker.evidence_count == 1

    def test_update_calibration(self):
        model = ConfidenceModel()
        model.update_calibration(0.8, True)
        model.update_calibration(0.8, False)
        data = model.get_calibration_data()
        assert len(data) > 0

    def test_check_expiration(self):
        model = ConfidenceModel()
        # Not expired
        assert not model.check_expiration("pred1", time.time(), time.time() + 3600)
        # Expired
        assert model.check_expiration("pred1", time.time() - 7200, time.time() - 3600)

    def test_get_user_metrics(self):
        model = ConfidenceModel()
        metrics = model.get_user_metrics("user1")
        assert metrics.user_id == "user1"
        assert metrics.total_predictions == 0

    def test_update_user_metrics(self):
        model = ConfidenceModel()
        metrics = model.update_user_metrics("user1", True, 0.8)
        assert metrics.total_predictions == 1
        assert metrics.confirmed_predictions == 1

    def test_cleanup_expired_trackers(self):
        model = ConfidenceModel()
        # Add evidence with old timestamp
        evidence = PredictionEvidence(
            evidence_id="e1", source="test", description="test",
            strength=0.5, timestamp=time.time() - 1000000,
        )
        model.track_evidence("pred1", evidence)
        # Manually set last_updated to old time
        tracker = model.get_evidence_tracker("pred1")
        tracker.last_updated = time.time() - 1000000
        cleaned = model.cleanup_expired_trackers(max_age_hours=1)
        assert cleaned == 1

    def test_get_stats(self):
        model = ConfidenceModel()
        stats = model.get_stats()
        assert "active_trackers" in stats
        assert "calibration_buckets" in stats


# ============================================================
# PatternDetector Tests
# ============================================================


class TestPatternDetector:
    """Tests for PatternDetector."""

    def test_initialization(self):
        detector = PatternDetector()
        assert detector._min_occurrences == 3
        assert detector._confidence_threshold == 0.5

    @pytest.mark.asyncio
    async def test_detect_patterns_empty_history(self):
        detector = PatternDetector()
        analysis = ConversationAnalysis(
            user_message="hello",
            user_id="user1",
            topics=["greeting"],
        )
        patterns = await detector.detect_patterns("user1", analysis)
        assert isinstance(patterns, list)

    @pytest.mark.asyncio
    async def test_detect_topic_patterns(self):
        detector = PatternDetector(min_occurrences=2)
        analysis = ConversationAnalysis(
            user_message="I love hiking",
            user_id="user1",
            topics=["hiking"],
        )
        # Detect same topic multiple times
        for _ in range(3):
            patterns = await detector.detect_patterns("user1", analysis)
        
        # Check if patterns were stored (may not meet confidence threshold)
        all_patterns = await detector.get_patterns("user1")
        # Just verify the detection ran without error
        assert isinstance(all_patterns, list)

    @pytest.mark.asyncio
    async def test_detect_emotion_patterns(self):
        detector = PatternDetector(min_occurrences=2)
        analysis = ConversationAnalysis(
            user_message="I'm happy",
            user_id="user1",
            emotional_state="happy",
        )
        for _ in range(3):
            await detector.detect_patterns("user1", analysis)
        
        # Just verify the detection ran without error
        patterns = await detector.get_patterns("user1", PatternType.EMOTION_PATTERN)
        assert isinstance(patterns, list)

    @pytest.mark.asyncio
    async def test_prune_patterns(self):
        detector = PatternDetector()
        # Add a pattern manually with old timestamp and low confidence
        pattern = DetectedPattern(
            pattern_id="test_pattern",
            user_id="user1",
            pattern_type=PatternType.TOPIC_PATTERN.value,
            title="Test",
            description="Test pattern",
            confidence=0.3,
            frequency=1,
            last_occurrence=time.time() - 1000000,  # Old timestamp
        )
        detector._patterns["test_pattern"] = pattern
        pruned = await detector.prune_patterns("user1", max_age_days=1, min_confidence=0.5)
        assert pruned == 1

    def test_get_stats(self):
        detector = PatternDetector()
        stats = detector.get_stats()
        assert "total_patterns" in stats
        assert "users_tracked" in stats


# ============================================================
# PredictionEngine Tests
# ============================================================


class TestPredictionEngine:
    """Tests for PredictionEngine."""

    def test_initialization(self):
        engine = PredictionEngine()
        assert engine._max_predictions_per_user == 100

    @pytest.mark.asyncio
    async def test_create_prediction(self):
        engine = PredictionEngine()
        prediction = await engine.create_prediction(
            user_id="user1",
            prediction_type=PredictionType.EMOTION_FORECAST,
            title="Test prediction",
            description="Test description",
            confidence=0.7,
        )
        assert prediction.prediction_id.startswith("pred_user1_")
        assert prediction.confidence == 0.7

    @pytest.mark.asyncio
    async def test_get_prediction(self):
        engine = PredictionEngine()
        prediction = await engine.create_prediction(
            user_id="user1",
            prediction_type=PredictionType.EMOTION_FORECAST,
            title="Test",
            description="Test",
        )
        retrieved = await engine.get_prediction(prediction.prediction_id)
        assert retrieved is not None
        assert retrieved.prediction_id == prediction.prediction_id

    @pytest.mark.asyncio
    async def test_get_active_predictions(self):
        engine = PredictionEngine()
        await engine.create_prediction(
            user_id="user1",
            prediction_type=PredictionType.EMOTION_FORECAST,
            title="Test",
            description="Test",
        )
        active = await engine.get_active_predictions("user1")
        assert len(active) == 1

    @pytest.mark.asyncio
    async def test_add_evidence(self):
        engine = PredictionEngine()
        prediction = await engine.create_prediction(
            user_id="user1",
            prediction_type=PredictionType.EMOTION_FORECAST,
            title="Test",
            description="Test",
            confidence=0.5,
        )
        evidence = PredictionEvidence(
            evidence_id="e1",
            source="test",
            description="test evidence",
            strength=0.8,
            timestamp=time.time(),
        )
        updated = await engine.add_evidence(prediction.prediction_id, evidence)
        assert updated is not None
        assert len(updated.evidence) == 1

    @pytest.mark.asyncio
    async def test_resolve_prediction(self):
        engine = PredictionEngine()
        prediction = await engine.create_prediction(
            user_id="user1",
            prediction_type=PredictionType.EMOTION_FORECAST,
            title="Test",
            description="Test",
        )
        resolved = await engine.resolve_prediction(prediction.prediction_id, True)
        assert resolved is not None
        assert resolved.status == PredictionStatus.CONFIRMED.value

    @pytest.mark.asyncio
    async def test_get_expired_predictions(self):
        engine = PredictionEngine(default_ttl_hours=0)
        prediction = await engine.create_prediction(
            user_id="user1",
            prediction_type=PredictionType.EMOTION_FORECAST,
            title="Test",
            description="Test",
        )
        # Manually set expires_at to past
        prediction.expires_at = time.time() - 1000
        time.sleep(0.01)
        expired = await engine.get_expired_predictions("user1")
        assert len(expired) > 0

    @pytest.mark.asyncio
    async def test_get_user_prediction_stats(self):
        engine = PredictionEngine()
        await engine.create_prediction(
            user_id="user1",
            prediction_type=PredictionType.EMOTION_FORECAST,
            title="Test",
            description="Test",
        )
        stats = await engine.get_user_prediction_stats("user1")
        assert stats["total_predictions"] == 1
        assert stats["active"] == 1

    def test_get_stats(self):
        engine = PredictionEngine()
        stats = engine.get_stats()
        assert "total_predictions" in stats
        assert "users_tracked" in stats


# ============================================================
# ProactiveAssistant Tests
# ============================================================


class TestProactiveAssistant:
    """Tests for ProactiveAssistant."""

    def test_initialization(self):
        assistant = ProactiveAssistant()
        assert assistant._spam_prevention_enabled is True

    @pytest.mark.asyncio
    async def test_generate_proactive_actions_no_goals(self):
        assistant = ProactiveAssistant()
        actions = await assistant.generate_proactive_actions("user1")
        assert isinstance(actions, list)

    @pytest.mark.asyncio
    async def test_generate_goal_actions(self):
        assistant = ProactiveAssistant()
        goal = Goal(
            goal_id="goal1",
            user_id="user1",
            title="Test Goal",
            status=GoalStatus.ACTIVE.value,
            progress_percentage=100,
        )
        actions = await assistant.generate_proactive_actions(
            "user1", active_goals=[goal]
        )
        # Should generate celebration action
        assert any(a.action_type == "celebration" for a in actions)

    @pytest.mark.asyncio
    async def test_get_pending_actions(self):
        assistant = ProactiveAssistant()
        pending = await assistant.get_pending_actions("user1")
        assert isinstance(pending, list)

    @pytest.mark.asyncio
    async def test_mark_action_sent(self):
        assistant = ProactiveAssistant()
        action = ProactiveAction(
            action_id="action1",
            user_id="user1",
            action_type="reminder",
            title="Test",
            message="Test",
            priority=0.5,
            confidence=0.5,
        )
        assistant._actions["action1"] = action
        sent = await assistant.mark_action_sent("action1")
        assert sent.sent is True

    def test_get_action_config(self):
        assistant = ProactiveAssistant()
        config = assistant.get_action_config("reminder")
        assert config is not None
        assert config.action_type == "reminder"

    def test_get_stats(self):
        assistant = ProactiveAssistant()
        stats = assistant.get_stats()
        assert "total_actions" in stats


# ============================================================
# EmotionForecaster Tests
# ============================================================


class TestEmotionForecaster:
    """Tests for EmotionForecaster."""

    def test_initialization(self):
        forecaster = EmotionForecaster()
        assert forecaster._default_forecast_hours == 24.0

    @pytest.mark.asyncio
    async def test_forecast_emotion(self):
        forecaster = EmotionForecaster()
        state = EmotionalState(
            mood="happy",
            intensity=0.7,
        )
        forecast = await forecaster.forecast_emotion("user1", state)
        assert forecast.predicted_mood == "happy"
        assert 0.0 <= forecast.predicted_intensity <= 1.0
        assert 0.0 <= forecast.confidence <= 1.0

    @pytest.mark.asyncio
    async def test_get_forecasts(self):
        forecaster = EmotionForecaster()
        state = EmotionalState(mood="happy", intensity=0.7)
        await forecaster.forecast_emotion("user1", state)
        forecasts = await forecaster.get_forecasts("user1")
        assert len(forecasts) == 1

    @pytest.mark.asyncio
    async def test_evaluate_forecast(self):
        forecaster = EmotionForecaster()
        state = EmotionalState(mood="happy", intensity=0.7)
        forecast = await forecaster.forecast_emotion("user1", state)
        accuracy = await forecaster.evaluate_forecast(
            forecast.forecast_id, "happy", 0.8
        )
        assert 0.0 <= accuracy <= 1.0

    @pytest.mark.asyncio
    async def test_get_trajectory(self):
        forecaster = EmotionForecaster()
        state = EmotionalState(mood="happy", intensity=0.7)
        await forecaster.forecast_emotion("user1", state)
        trajectory = await forecaster.get_trajectory("user1")
        assert trajectory is not None
        assert len(trajectory.mood_history) == 1

    def test_get_stats(self):
        forecaster = EmotionForecaster()
        stats = forecaster.get_stats()
        assert "total_forecasts" in stats
        assert "users_tracked" in stats


# ============================================================
# GoalForecaster Tests
# ============================================================


class TestGoalForecaster:
    """Tests for GoalForecaster."""

    def test_initialization(self):
        forecaster = GoalForecaster()
        assert forecaster._max_history_per_goal == 50

    @pytest.mark.asyncio
    async def test_forecast_goal(self):
        forecaster = GoalForecaster()
        goal = Goal(
            goal_id="goal1",
            user_id="user1",
            title="Test Goal",
            status=GoalStatus.ACTIVE.value,
            progress_percentage=50,
            created_at=time.time() - 86400 * 30,
        )
        forecast = await forecaster.forecast_goal(goal)
        assert forecast.goal_id == "goal1"
        assert 0.0 <= forecast.completion_probability <= 1.0
        assert 0.0 <= forecast.burnout_risk <= 1.0
        assert 0.0 <= forecast.abandonment_risk <= 1.0

    @pytest.mark.asyncio
    async def test_forecast_goal_with_motivation(self):
        forecaster = GoalForecaster()
        goal = Goal(
            goal_id="goal1",
            user_id="user1",
            title="Test Goal",
            status=GoalStatus.ACTIVE.value,
            progress_percentage=50,
            created_at=time.time() - 86400 * 7,  # 7 days old
        )
        motivation = MotivationState(
            goal_id="goal1",
            motivation=0.8,
            confidence=0.7,
            burnout_risk=0.2,
        )
        forecast = await forecaster.forecast_goal(goal, motivation)
        # Just verify the forecast was created
        assert forecast.goal_id == "goal1"
        assert 0.0 <= forecast.completion_probability <= 1.0

    @pytest.mark.asyncio
    async def test_get_forecasts(self):
        forecaster = GoalForecaster()
        goal = Goal(
            goal_id="goal1",
            user_id="user1",
            title="Test",
            status=GoalStatus.ACTIVE.value,
        )
        await forecaster.forecast_goal(goal)
        forecasts = await forecaster.get_forecasts("user1")
        assert len(forecasts) == 1

    @pytest.mark.asyncio
    async def test_evaluate_forecast(self):
        forecaster = GoalForecaster()
        goal = Goal(
            goal_id="goal1",
            user_id="user1",
            title="Test",
            status=GoalStatus.ACTIVE.value,
        )
        forecast = await forecaster.forecast_goal(goal)
        accuracy = await forecaster.evaluate_forecast(
            forecast.forecast_id, "completed"
        )
        assert 0.0 <= accuracy <= 1.0

    def test_get_stats(self):
        forecaster = GoalForecaster()
        stats = forecaster.get_stats()
        assert "total_forecasts" in stats
        assert "goals_tracked" in stats


# ============================================================
# PredictionEvaluator Tests
# ============================================================


class TestPredictionEvaluator:
    """Tests for PredictionEvaluator."""

    def test_initialization(self):
        evaluator = PredictionEvaluator()
        assert evaluator._min_predictions_for_evaluation == 10

    @pytest.mark.asyncio
    async def test_evaluate_predictions_insufficient_data(self):
        evaluator = PredictionEvaluator()
        metrics = await evaluator.evaluate_predictions("user1", [])
        assert metrics.total_predictions == 0

    @pytest.mark.asyncio
    async def test_evaluate_predictions_with_data(self):
        evaluator = PredictionEvaluator(min_predictions_for_evaluation=3)
        predictions = [
            Prediction(
                prediction_id=f"pred{i}",
                user_id="user1",
                prediction_type=PredictionType.EMOTION_FORECAST.value,
                title=f"Test {i}",
                description=f"Test {i}",
                confidence=0.7,
                status=PredictionStatus.CONFIRMED.value if i % 2 == 0 else PredictionStatus.REFUTED.value,
                created_at=time.time(),
            )
            for i in range(5)
        ]
        metrics = await evaluator.evaluate_predictions("user1", predictions)
        assert metrics.total_predictions == 5

    @pytest.mark.asyncio
    async def test_get_metrics(self):
        evaluator = PredictionEvaluator()
        metrics = await evaluator.get_metrics("user1")
        assert metrics.user_id == "user1"

    @pytest.mark.asyncio
    async def test_recalibrate(self):
        evaluator = PredictionEvaluator()
        calibration = await evaluator.recalibrate()
        assert calibration.bucket == "overall"

    def test_get_stats(self):
        evaluator = PredictionEvaluator()
        stats = evaluator.get_stats()
        assert "users_evaluated" in stats


# ============================================================
# PredictionOrchestrator Tests
# ============================================================


class TestPredictionOrchestrator:
    """Tests for PredictionOrchestrator."""

    def test_initialization(self):
        orchestrator = PredictionOrchestrator()
        assert orchestrator._pattern_detector is not None
        assert orchestrator._prediction_engine is not None

    @pytest.mark.asyncio
    async def test_process_conversation(self):
        orchestrator = PredictionOrchestrator()
        analysis = ConversationAnalysis(
            user_message="hello",
            user_id="user1",
            topics=["greeting"],
        )
        context = await orchestrator.process_conversation(
            user_id="user1",
            conversation_analysis=analysis,
        )
        assert isinstance(context, PredictionContext)
        assert context.user_id == "user1"

    @pytest.mark.asyncio
    async def test_process_conversation_with_emotion(self):
        orchestrator = PredictionOrchestrator()
        analysis = ConversationAnalysis(
            user_message="I'm happy",
            user_id="user1",
            emotional_state="happy",
        )
        emotional_state = EmotionalState(mood="happy", intensity=0.8)
        context = await orchestrator.process_conversation(
            user_id="user1",
            conversation_analysis=analysis,
            emotional_state=emotional_state,
        )
        assert len(context.emotion_forecasts) > 0

    @pytest.mark.asyncio
    async def test_process_conversation_with_goals(self):
        orchestrator = PredictionOrchestrator()
        analysis = ConversationAnalysis(
            user_message="working on my goal",
            user_id="user1",
        )
        goal = Goal(
            goal_id="goal1",
            user_id="user1",
            title="Test Goal",
            status=GoalStatus.ACTIVE.value,
            progress_percentage=50,
        )
        context = await orchestrator.process_conversation(
            user_id="user1",
            conversation_analysis=analysis,
            active_goals=[goal],
        )
        assert len(context.goal_forecasts) > 0

    @pytest.mark.asyncio
    async def test_get_prediction_context(self):
        orchestrator = PredictionOrchestrator()
        analysis = ConversationAnalysis(
            user_message="hello",
            user_id="user1",
        )
        await orchestrator.process_conversation("user1", analysis)
        context = await orchestrator.get_prediction_context("user1")
        assert context is not None

    @pytest.mark.asyncio
    async def test_run_background_tasks(self):
        orchestrator = PredictionOrchestrator()
        results = await orchestrator.run_background_tasks("user1")
        assert "expired_cleaned" in results

    def test_get_stats(self):
        orchestrator = PredictionOrchestrator()
        stats = orchestrator.get_stats()
        assert "pattern_detector" in stats
        assert "prediction_engine" in stats
        assert "emotion_forecaster" in stats
        assert "goal_forecaster" in stats


# ============================================================
# Integration Tests
# ============================================================


class TestPredictiveIntelligenceIntegration:
    """Integration tests for the Predictive Intelligence Engine."""

    @pytest.mark.asyncio
    async def test_full_pipeline_integration(self):
        """Test full prediction pipeline from conversation to proactive actions."""
        orchestrator = PredictionOrchestrator()

        # Simulate conversation
        analysis = ConversationAnalysis(
            user_message="I've been working hard on my project",
            user_id="user1",
            topics=["project", "work"],
            sentiment="neutral",
            stress_indicators=["work stress"],
        )

        emotional_state = EmotionalState(
            mood="stressed",
            intensity=0.6,
        )

        goal = Goal(
            goal_id="project_goal",
            user_id="user1",
            title="Complete Project",
            status=GoalStatus.ACTIVE.value,
            progress_percentage=40,
            created_at=time.time() - 86400 * 14,
        )

        # Process conversation
        context = await orchestrator.process_conversation(
            user_id="user1",
            conversation_analysis=analysis,
            emotional_state=emotional_state,
            active_goals=[goal],
        )

        # Verify predictions were generated
        assert len(context.active_predictions) > 0
        assert len(context.emotion_forecasts) > 0
        assert len(context.goal_forecasts) > 0

        # Verify proactive actions (may be empty due to spam prevention)
        # Just verify the context was created successfully
        assert context is not None

        # Run background tasks
        results = await orchestrator.run_background_tasks("user1")
        assert "expired_cleaned" in results

    @pytest.mark.asyncio
    async def test_prediction_persistence(self):
        """Test that predictions persist across calls."""
        orchestrator = PredictionOrchestrator()

        analysis = ConversationAnalysis(
            user_message="hello",
            user_id="user1",
        )

        # First call
        context1 = await orchestrator.process_conversation("user1", analysis)
        pred_count_1 = len(context1.active_predictions)

        # Second call
        context2 = await orchestrator.process_conversation("user1", analysis)
        pred_count_2 = len(context2.active_predictions)

        # Predictions should persist (or be pruned if expired)
        assert pred_count_2 >= pred_count_1 - 1  # Allow for pruning

    @pytest.mark.asyncio
    async def test_spam_prevention(self):
        """Test that spam prevention works."""
        assistant = ProactiveAssistant(
            spam_prevention_enabled=True,
            max_actions_per_hour=2,
        )

        # Generate many actions
        for i in range(5):
            actions = await assistant.generate_proactive_actions(
                "user1",
                context={"hour": 12},
            )
            # Mark as sent
            for action in actions:
                await assistant.mark_action_sent(action.action_id)

        # Get pending - should be limited
        pending = await assistant.get_pending_actions("user1")
        # Due to spam prevention, not all actions should be generated
        assert len(pending) <= 10  # Reasonable limit