"""
Goal Orchestrator — Top-level coordinator for the Autonomous Goal & Life
Management Engine.

Integrates GoalEngine, MilestoneEngine, ProgressDetector, GoalDiscovery,
ReminderIntelligence, MotivationEngine, GoalPrediction, GoalAnalytics
and provides a unified interface for the BrainOrchestrator pipeline.

All operations are async and non-blocking.
"""

from __future__ import annotations

import logging
import time
from typing import Any, Dict, List, Optional

from brain.exceptions import (
    GoalAnalyticsError,
    GoalDiscoveryError,
    GoalError,
    GoalPredictionError,
    MilestoneError,
    MotivationError,
    ProgressDetectionError,
    ReminderError,
)
from brain.goal_analytics import GoalAnalyticsEngine
from brain.goal_discovery import GoalDiscovery
from brain.goal_engine import GoalEngine
from brain.goal_prediction import GoalPredictionEngine
from brain.interfaces import (
    BrainResponse,
    ConversationAnalysis,
    Goal,
    GoalAnalytics,
    GoalPrediction,
    GoalReminder,
    GoalStatus,
    MotivationState,
    ReminderReason,
)
from brain.milestone_engine import MilestoneEngine
from brain.motivation_engine import MotivationEngine
from brain.progress_detector import ProgressDetector
from brain.reminder_intelligence import ReminderIntelligence
from brain.relationship_engine import RelationshipEngine
from brain.timeline_engine import TimelineEngine

logger = logging.getLogger("nyra.brain.goal_orchestrator")


class GoalOrchestrator:
    """Coordinates all goal management subsystems."""

    def __init__(
        self,
        goal_engine: Optional[GoalEngine] = None,
        milestone_engine: Optional[MilestoneEngine] = None,
        progress_detector: Optional[ProgressDetector] = None,
        goal_discovery: Optional[GoalDiscovery] = None,
        reminder_engine: Optional[ReminderIntelligence] = None,
        motivation_engine: Optional[MotivationEngine] = None,
        goal_prediction: Optional[GoalPredictionEngine] = None,
        analytics_engine: Optional[GoalAnalyticsEngine] = None,
        relationship_engine: Optional[RelationshipEngine] = None,
        timeline_engine: Optional[TimelineEngine] = None,
    ) -> None:
        self._goal_engine = goal_engine or GoalEngine()
        self._milestone_engine = milestone_engine or MilestoneEngine()
        self._progress_detector = progress_detector or ProgressDetector()
        self._goal_discovery = goal_discovery or GoalDiscovery()
        self._reminder_engine = reminder_engine or ReminderIntelligence()
        self._motivation_engine = motivation_engine or MotivationEngine()
        self._goal_prediction = goal_prediction or GoalPredictionEngine()
        self._analytics = analytics_engine or GoalAnalyticsEngine()
        self._relationship_engine = relationship_engine
        self._timeline_engine = timeline_engine

    # ============================================================
    # Goal CRUD
    # ============================================================

    async def create_goal(self, goal: Goal) -> Goal:
        """Create a new goal with auto-generated milestones."""
        try:
            goal = await self._goal_engine.create_goal(goal)

            milestones = await self._milestone_engine.generate_milestones(goal)
            goal.milestones = milestones

            await self._goal_engine.update_goal(goal)

            state = await self._motivation_engine.get_or_create_state(goal.goal_id)
            state.motivation = max(0.5, goal.motivation_score)
            state.confidence = goal.confidence_score

            logger.info("Goal created: %s (milestones: %d)", goal.title, len(milestones))
            return goal
        except (GoalError, MilestoneError) as exc:
            logger.error("Goal creation failed: %s", exc)
            raise

    async def get_goal(self, goal_id: str) -> Optional[Goal]:
        """Get a goal by ID."""
        return await self._goal_engine.get_goal(goal_id)

    async def get_goals(self, user_id: str, status: Optional[str] = None) -> List[Goal]:
        """Get all goals for a user."""
        return await self._goal_engine.get_goals(user_id, status)

    async def get_active_goals(self, user_id: str) -> List[Goal]:
        """Get all active goals for a user."""
        return await self._goal_engine.get_active_goals(user_id)

    async def update_goal(self, goal: Goal) -> Goal:
        """Update an existing goal."""
        return await self._goal_engine.update_goal(goal)

    async def delete_goal(self, goal_id: str) -> bool:
        """Delete a goal."""
        return await self._goal_engine.delete_goal(goal_id)

    async def update_progress(self, goal_id: str, progress: float) -> Goal:
        """Update a goal's progress."""
        return await self._goal_engine.update_progress(goal_id, progress)

    async def complete_milestone(self, goal_id: str, milestone_id: str) -> Goal:
        """Complete a milestone within a goal."""
        return await self._goal_engine.complete_milestone(goal_id, milestone_id)

    async def add_milestone(self, goal_id: str, milestone: GoalMilestone) -> Goal:
        """Add a milestone to a goal."""
        return await self._goal_engine.add_milestone(goal_id, milestone)

    async def update_milestone_status(self, goal_id: str, milestone_id: str, status: str) -> Goal:
        """Update a milestone's status."""
        return await self._goal_engine.update_milestone_status(goal_id, milestone_id, status)

    # ============================================================
    # Progress Detection from Conversations
    # ============================================================

    async def process_conversation(
        self,
        user_id: str,
        conversation_analysis: ConversationAnalysis,
        response: Optional[BrainResponse] = None,
    ) -> Dict[str, Any]:
        """Process a conversation for goal management updates."""
        results: Dict[str, Any] = {}

        try:
            goals = await self._goal_engine.get_goals(user_id)
            active_goals = [g for g in goals if g.status not in (GoalStatus.COMPLETED.value, GoalStatus.ABANDONED.value, GoalStatus.ARCHIVED.value)]

            if active_goals:
                progress_results = await self._progress_detector.detect_progress(user_id, active_goals, conversation_analysis)
                results["progress"] = progress_results

                for updated_goal_id in progress_results.get("updated_goals", []):
                    goal = await self._goal_engine.get_goal(updated_goal_id)
                    if goal:
                        await self._goal_engine.update_goal(goal)

                motivation_updates = []
                for goal in active_goals:
                    try:
                        state = await self._motivation_engine.update_motivation(
                            goal.goal_id, conversation_analysis, response, goal
                        )
                        motivation_updates.append({
                            "goal_id": goal.goal_id,
                            "motivation": state.motivation,
                            "confidence": state.confidence,
                            "momentum": state.momentum,
                        })
                    except MotivationError as exc:
                        logger.debug("Motivation update failed for goal %s: %s", goal.goal_id, exc)

                if motivation_updates:
                    results["motivation"] = motivation_updates

            # Goal discovery
            discoveries = await self._goal_discovery.discover_goals(
                user_id, conversation_analysis, goals
            )
            results["discoveries"] = [d for d in discoveries]

            # Goal prediction
            predictions = await self._goal_prediction.analyze_conversation(
                user_id, conversation_analysis, [g.title for g in goals]
            )
            results["predictions"] = [p for p in predictions if p.confidence >= 0.6]

            # Reminder generation
            if active_goals:
                relationship = None
                if self._relationship_engine:
                    relationship = await self._relationship_engine.get_relationship(user_id)

                reminders = await self._reminder_engine.generate_reminders(
                    user_id, active_goals, conversation_analysis, response, relationship
                )
                results["reminders"] = reminders

            # Analytics
            try:
                analytics = await self._analytics.analyze(user_id, goals)
                results["analytics"] = {
                    "total_goals": analytics.total_goals,
                    "completion_rate": analytics.completion_rate,
                    "abandonment_rate": analytics.abandonment_rate,
                }
            except GoalAnalyticsError as exc:
                logger.debug("Analytics failed: %s", exc)

            return results
        except (GoalError, ProgressDetectionError, GoalDiscoveryError, GoalPredictionError, ReminderError, MotivationError) as exc:
            logger.error("Conversation processing failed: %s", exc)
            results["error"] = str(exc)
            return results

    # ============================================================
    # Motivation
    # ============================================================

    async def get_motivation(self, goal_id: str) -> MotivationState:
        """Get motivation state for a goal."""
        return await self._motivation_engine.get_motivation(goal_id)

    async def get_motivation_message(self, goal: Goal) -> str:
        """Get a dynamic encouragement message for a goal."""
        state = await self._motivation_engine.get_motivation(goal.goal_id)
        return await self._motivation_engine.get_encouragement_message(goal, state)

    # ============================================================
    # Analytics
    # ============================================================

    async def get_analytics(self, user_id: str, goals: Optional[List[Goal]] = None) -> GoalAnalytics:
        """Get analytics for a user."""
        if goals is None:
            goals = await self._goal_engine.get_goals(user_id)
        return await self._analytics.analyze(user_id, goals)

    async def get_category_performance(self, user_id: str) -> Dict[str, float]:
        """Get completion rates per category."""
        goals = await self._goal_engine.get_goals(user_id)
        return await self._analytics.get_category_performance(user_id, goals)

    async def predict_completion(self, goal: Goal) -> Dict[str, Any]:
        """Predict completion likelihood for a goal."""
        return await self._analytics.predict_completion(goal)

    async def get_abandonment_analysis(self, user_id: str) -> Dict[str, Any]:
        """Get abandonment analysis for a user."""
        goals = await self._goal_engine.get_goals(user_id)
        return await self._analytics.get_abandonment_analysis(user_id, goals)

    # ============================================================
    # Background Processing
    # ============================================================

    async def run_background_tasks(self, user_id: str) -> Dict[str, Any]:
        """Run periodic background tasks for a user."""
        results: Dict[str, Any] = {}

        try:
            goals = await self._goal_engine.get_goals(user_id)

            archived = await self._goal_engine.archive_completed_goals(user_id)
            results["goals_archived"] = archived

            stalled = await self._goal_engine.get_stalled_goals(user_id)
            results["stalled_goals"] = [
                {"goal_id": g.goal_id, "title": g.title, "days_since_interaction": (
                    (time.time() - g.last_interaction) / 86400 if g.last_interaction else 0
                )}
                for g in stalled
            ]

            overdue = await self._goal_engine.get_overdue_goals(user_id)
            results["overdue_goals"] = [
                {"goal_id": g.goal_id, "title": g.title, "deadline": g.deadline}
                for g in overdue
            ]

            recalc_count = await self._goal_engine.recalculate_all_progress(user_id)
            results["progress_recalculated"] = recalc_count

            if goals:
                merged = await self._goal_prediction.merge_duplicate_desires(user_id)
                results["desires_merged"] = merged

                predictions = await self._goal_prediction.get_predictions(user_id, min_confidence=0.7)
                results["high_confidence_predictions"] = len(predictions)

            results["analytics"] = await self._analytics.analyze(user_id, goals)

            return results
        except Exception as exc:
            logger.error("Background tasks failed for user %s: %s", user_id, exc)
            return {"error": str(exc)}

    async def get_goal_context(self, user_id: str) -> Dict[str, Any]:
        """Get comprehensive goal context for brain reasoning."""
        try:
            goals = await self._goal_engine.get_goals(user_id)
            active = [g for g in goals if g.status in ("active", "in_progress")]

            stalled = await self._goal_engine.get_stalled_goals(user_id)
            overdue = await self._goal_engine.get_overdue_goals(user_id)

            motivation_summary = await self._motivation_engine.get_motivation_summary(user_id)

            upcoming_milestones = []
            for goal in active:
                for milestone in goal.milestones:
                    if milestone.status in ("pending", "in_progress") and milestone.deadline:
                        try:
                            deadline = float(milestone.deadline)
                            if deadline > time.time():
                                upcoming_milestones.append({
                                    "goal_title": goal.title,
                                    "milestone_title": milestone.title,
                                    "deadline": milestone.deadline,
                                })
                        except (ValueError, TypeError):
                            pass

            return {
                "active_goals": len(active),
                "total_goals": len(goals),
                "stalled_count": len(stalled),
                "overdue_count": len(overdue),
                "upcoming_milestones": upcoming_milestones[:5],
                "motivation": motivation_summary,
                "goal_titles": [g.title for g in active[:5]],
            }
        except Exception as exc:
            logger.error("Goal context retrieval failed: %s", exc)
            return {}

    async def suggest_goal_from_context(
        self,
        user_id: str,
        conversation_analysis: ConversationAnalysis,
    ) -> Optional[Dict[str, Any]]:
        """Suggest creating a goal based on conversation context."""
        goals = await self._goal_engine.get_goals(user_id)

        should_suggest = await self._goal_discovery.should_suggest_goal(
            user_id, conversation_analysis, goals
        )
        if not should_suggest:
            return None

        discoveries = await self._goal_discovery.discover_goals(
            user_id, conversation_analysis, goals
        )
        if discoveries:
            best = max(discoveries, key=lambda d: d.confidence)
            return {
                "suggestion": best.suggested_title,
                "category": best.suggested_category,
                "confidence": best.confidence,
                "evidence_count": best.evidence_count,
            }
        return None

    # ============================================================
    # Persistence
    # ============================================================

    async def save_to_file(self, filepath: str) -> None:
        """Save goal state to a file."""
        await self._goal_engine.save_to_file(filepath)

    async def load_from_file(self, filepath: str) -> None:
        """Load goal state from a file."""
        await self._goal_engine.load_from_file(filepath)


from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from brain.interfaces import GoalMilestone  # noqa: F401