"""Comprehensive tests for the Progress Detector — pattern recognition and milestone-aware detection."""

from __future__ import annotations

import time
import uuid

import pytest

from brain.interfaces import (
    ConversationAnalysis,
    Goal,
    GoalCategory,
    GoalMilestone,
    GoalStatus,
    MilestoneStatus,
)
from brain.progress_detector import ProgressDetector


@pytest.fixture
def detector() -> ProgressDetector:
    return ProgressDetector()


@pytest.fixture
def learning_goal() -> Goal:
    return Goal(
        goal_id=str(uuid.uuid4()),
        user_id="user1",
        title="Learn Python Programming",
        category=GoalCategory.LEARNING.value,
        status=GoalStatus.ACTIVE.value,
        progress_percentage=0.2,
        last_interaction=time.time(),
    )


@pytest.fixture
def fitness_goal() -> Goal:
    return Goal(
        goal_id=str(uuid.uuid4()),
        user_id="user1",
        title="Lose Weight and Get Fit",
        category=GoalCategory.FITNESS.value,
        status=GoalStatus.ACTIVE.value,
        progress_percentage=0.3,
        last_interaction=time.time(),
    )


@pytest.fixture
def career_goal() -> Goal:
    return Goal(
        goal_id=str(uuid.uuid4()),
        user_id="user1",
        title="Get Promoted at Work",
        category=GoalCategory.CAREER.value,
        status=GoalStatus.ACTIVE.value,
        progress_percentage=0.1,
        last_interaction=time.time(),
    )


def _make_analysis(message: str, sentiment: str = "neutral") -> ConversationAnalysis:
    return ConversationAnalysis(
        user_message=message,
        user_id="user1",
        sentiment=sentiment,
    )


# ============================================================
# Pattern Detection Tests
# ============================================================


class TestPatternDetection:
    """Test various progress pattern detections."""

    async def test_finished_detection(self, detector: ProgressDetector, learning_goal: Goal) -> None:
        analysis = _make_analysis("I finished chapter 3 of the Python book")
        results = await detector.detect_progress("user1", [learning_goal], analysis)
        assert len(results["updated_goals"]) > 0

    async def test_completed_detection(self, detector: ProgressDetector, learning_goal: Goal) -> None:
        analysis = _make_analysis("I completed the first module")
        results = await detector.detect_progress("user1", [learning_goal], analysis)
        assert len(results["updated_goals"]) > 0

    async def test_done_detection(self, detector: ProgressDetector, learning_goal: Goal) -> None:
        analysis = _make_analysis("Done with the exercises!")
        results = await detector.detect_progress("user1", [learning_goal], analysis)
        assert len(results["updated_goals"]) > 0

    async def test_promotion_detection(self, detector: ProgressDetector, career_goal: Goal) -> None:
        analysis = _make_analysis("I finally got promoted!", sentiment="very_positive")
        results = await detector.detect_progress("user1", [career_goal], analysis)
        assert len(results["updated_goals"]) > 0

    async def test_launch_detection(self, detector: ProgressDetector) -> None:
        goal = Goal(goal_id="l1", user_id="user1", title="Launch Startup", category="career", status="active", progress_percentage=0.1)
        analysis = _make_analysis("I just launch my startup")
        results = await detector.detect_progress("user1", [goal], analysis)
        assert len(results["updated_goals"]) > 0

    async def test_weight_loss_detection(self, detector: ProgressDetector, fitness_goal: Goal) -> None:
        analysis = _make_analysis("I lost 5 kilograms this month")
        results = await detector.detect_progress("user1", [fitness_goal], analysis)
        assert len(results["updated_goals"]) > 0

    async def test_measurement_detection(self, detector: ProgressDetector, fitness_goal: Goal) -> None:
        analysis = _make_analysis("Down 10 pounds this week")
        results = await detector.detect_progress("user1", [fitness_goal], analysis)
        assert len(results["updated_goals"]) > 0

    async def test_started_detection(self, detector: ProgressDetector, learning_goal: Goal) -> None:
        analysis = _make_analysis("I started the new course")
        results = await detector.detect_progress("user1", [learning_goal], analysis)
        assert len(results["updated_goals"]) > 0

    async def test_improved_detection(self, detector: ProgressDetector, learning_goal: Goal) -> None:
        analysis = _make_analysis("I'm making progress on my skills")
        results = await detector.detect_progress("user1", [learning_goal], analysis)
        assert len(results["updated_goals"]) > 0

    async def test_milestone_reached_detection(self, detector: ProgressDetector, learning_goal: Goal) -> None:
        analysis = _make_analysis("I reached a major milestone in my learning")
        results = await detector.detect_progress("user1", [learning_goal], analysis)
        assert len(results["updated_goals"]) > 0

    async def test_streak_detection(self, detector: ProgressDetector, fitness_goal: Goal) -> None:
        analysis = _make_analysis("I maintained my streak 30 days of exercising")
        results = await detector.detect_progress("user1", [fitness_goal], analysis)
        assert len(results["updated_goals"]) > 0

    async def test_halfway_detection(self, detector: ProgressDetector, learning_goal: Goal) -> None:
        analysis = _make_analysis("I'm halfway through the course")
        results = await detector.detect_progress("user1", [learning_goal], analysis)
        assert len(results["updated_goals"]) > 0

    async def test_near_completion_detection(self, detector: ProgressDetector, learning_goal: Goal) -> None:
        analysis = _make_analysis("Almost done with the final project")
        results = await detector.detect_progress("user1", [learning_goal], analysis)
        assert len(results["updated_goals"]) > 0

    async def test_savings_detection(self, detector: ProgressDetector) -> None:
        goal = Goal(goal_id="s1", user_id="user1", title="Save Money", category="financial", status="active", progress_percentage=0.2)
        analysis = _make_analysis("Saved 500 dollars this month")
        results = await detector.detect_progress("user1", [goal], analysis)
        assert len(results["updated_goals"]) > 0

    async def test_exercise_detection(self, detector: ProgressDetector, fitness_goal: Goal) -> None:
        analysis = _make_analysis("I ran 5 kilometers today")
        results = await detector.detect_progress("user1", [fitness_goal], analysis)
        assert len(results["updated_goals"]) > 0

    async def test_meditation_detection(self, detector: ProgressDetector) -> None:
        goal = Goal(goal_id="m1", user_id="user1", title="Meditate Daily", category="habit", status="active", progress_percentage=0.1)
        analysis = _make_analysis("I meditated for 20 minutes this morning")
        results = await detector.detect_progress("user1", [goal], analysis)
        assert len(results["updated_goals"]) > 0


# ============================================================
# Goal Mention Tests
# ============================================================


class TestGoalMention:
    """Test goal mention detection."""

    async def test_goal_mentioned(self, detector: ProgressDetector, learning_goal: Goal) -> None:
        analysis = _make_analysis("How is my Python programming going today?")
        mentioned = await detector.check_goal_mention(analysis, [learning_goal])
        assert learning_goal.goal_id in mentioned

    async def test_goal_not_mentioned(self, detector: ProgressDetector, learning_goal: Goal) -> None:
        analysis = _make_analysis("What's the weather like today outside now?")
        mentioned = await detector.check_goal_mention(analysis, [learning_goal])
        assert learning_goal.goal_id not in mentioned


# ============================================================
# Milestone-Aware Detection Tests
# ============================================================


class TestMilestoneAwareDetection:
    """Test milestone-aware progress detection."""

    async def test_detect_milestone_completion(self, detector: ProgressDetector) -> None:
        goal = Goal(goal_id="ma1", user_id="user1", title="Learn Python", category="learning", status="active", progress_percentage=0.0)
        m1 = GoalMilestone(milestone_id="m1", title="basics section", status=MilestoneStatus.PENDING.value, progress_contribution=0.3)
        goal.milestones = [m1]
        analysis = _make_analysis("I completed the basics section")
        results = await detector.detect_milestone_progress("user1", [goal], analysis)
        assert len(results["completed_milestones"]) > 0

    async def test_no_milestone_completion(self, detector: ProgressDetector) -> None:
        goal = Goal(goal_id="ma2", user_id="user1", title="Learn Python", category="learning", status="active")
        m1 = GoalMilestone(milestone_id="m1", title="Advanced topics", status=MilestoneStatus.PENDING.value)
        goal.milestones = [m1]
        analysis = _make_analysis("The weather is nice today outside")
        results = await detector.detect_milestone_progress("user1", [goal], analysis)
        assert len(results["completed_milestones"]) == 0

    async def test_milestone_completion_updates_goal(self, detector: ProgressDetector) -> None:
        goal = Goal(goal_id="ma3", user_id="user1", title="Learn Python", category="learning", status="active", progress_percentage=0.0)
        m1 = GoalMilestone(milestone_id="m1", title="basics section", status=MilestoneStatus.PENDING.value, progress_contribution=0.5)
        m2 = GoalMilestone(milestone_id="m2", title="Advanced topics", status=MilestoneStatus.PENDING.value, progress_contribution=0.5)
        goal.milestones = [m1, m2]
        analysis = _make_analysis("I completed the basics section")
        results = await detector.detect_milestone_progress("user1", [goal], analysis)
        assert len(results["updated_goals"]) > 0
        assert goal.progress_percentage > 0.0


# ============================================================
# Edge Cases
# ============================================================


class TestEdgeCases:
    """Test edge cases and error handling."""

    async def test_empty_message(self, detector: ProgressDetector, learning_goal: Goal) -> None:
        analysis = _make_analysis("")
        results = await detector.detect_progress("user1", [learning_goal], analysis)
        assert results["updated_goals"] == []

    async def test_completed_goal_not_updated(self, detector: ProgressDetector) -> None:
        goal = Goal(goal_id="e1", user_id="user1", title="Done Goal", status=GoalStatus.COMPLETED.value)
        analysis = _make_analysis("I finished the goal")
        results = await detector.detect_progress("user1", [goal], analysis)
        assert goal.goal_id not in results["updated_goals"]

    async def test_abandoned_goal_not_updated(self, detector: ProgressDetector) -> None:
        goal = Goal(goal_id="e2", user_id="user1", title="Abandoned Goal", status=GoalStatus.ABANDONED.value)
        analysis = _make_analysis("I finished something")
        results = await detector.detect_progress("user1", [goal], analysis)
        assert goal.goal_id not in results["updated_goals"]

    async def test_progress_clamped_at_100(self, detector: ProgressDetector) -> None:
        goal = Goal(goal_id="e3", user_id="user1", title="Almost Done", status="active", progress_percentage=0.95)
        analysis = _make_analysis("I completed the final chapter")
        results = await detector.detect_progress("user1", [goal], analysis)
        assert goal.progress_percentage <= 1.0

    async def test_auto_complete_at_100(self, detector: ProgressDetector) -> None:
        goal = Goal(goal_id="e4", user_id="user1", title="Almost Done", status="active", progress_percentage=0.99)
        analysis = _make_analysis("I completed everything!")
        await detector.detect_progress("user1", [goal], analysis)
        assert goal.status == GoalStatus.COMPLETED.value
