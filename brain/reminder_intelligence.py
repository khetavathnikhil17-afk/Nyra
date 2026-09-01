"""
Reminder Intelligence — Generates contextual, non-spam goal reminders.

Reminders consider:
  - time (deadlines, intervals)
  - emotion (user's current emotional state)
  - stress (stress indicators from conversation)
  - recent conversations
  - priority (goal priority)
  - relationship state (comfort, trust levels)
  - daily routine (detected routines)
"""

from __future__ import annotations

import logging
import time
import uuid
from typing import Any, Dict, List, Optional

from brain.exceptions import ReminderError
from brain.interfaces import (
    BrainResponse,
    ConversationAnalysis,
    Goal,
    GoalReminder,
    GoalStatus,
    ReminderReason,
)

logger = logging.getLogger("nyra.brain.reminder_intelligence")


class ReminderIntelligence:
    """Generates contextual reminders for user goals."""

    def __init__(self) -> None:
        self._reminders: Dict[str, List[GoalReminder]] = {}
        self._user_reminder_log: Dict[str, List[Dict[str, Any]]] = {}

    async def generate_reminders(
        self,
        user_id: str,
        goals: List[Goal],
        conversation_analysis: ConversationAnalysis,
        response: Optional[BrainResponse] = None,
        relationship_metrics: Optional[Any] = None,
        routine_keywords: Optional[List[str]] = None,
    ) -> List[GoalReminder]:
        """Generate contextual reminders for a user's active goals."""
        try:
            reminders: List[GoalReminder] = []
            now = time.time()

            for goal in goals:
                if goal.status in (GoalStatus.COMPLETED.value, GoalStatus.ABANDONED.value, GoalStatus.ARCHIVED.value):
                    continue

                # Skip if too many reminders recently sent for this goal
                if self._too_many_recent(user_id, goal.goal_id):
                    continue

                # Check for milestone due
                milestone_reminder = self._check_milestone_due(user_id, goal)
                if milestone_reminder:
                    reminders.append(milestone_reminder)
                    continue

                # Check for progress check needed
                progress_reminder = self._check_progress_needed(
                    user_id, goal, conversation_analysis, relationship_metrics
                )
                if progress_reminder:
                    reminders.append(progress_reminder)
                    continue

                # Check for motivation needed
                motivation_reminder = self._check_motivation_reminder(
                    user_id, goal, conversation_analysis
                )
                if motivation_reminder:
                    reminders.append(motivation_reminder)
                    continue

                # Check for abandonment warning
                abandonment_reminder = self._check_abandonment(
                    user_id, goal, conversation_analysis
                )
                if abandonment_reminder:
                    reminders.append(abandonment_reminder)

            for reminder in reminders:
                reminder.sent = True
                reminder.scheduled_for = now
                self._log_reminder(user_id, reminder)

            return reminders
        except Exception as exc:
            raise ReminderError(
                message=f"Reminder generation failed: {exc}",
                module="reminder_intelligence",
                cause=exc,
            ) from exc

    def _too_many_recent(self, user_id: str, goal_id: str, hours: float = 24.0) -> bool:
        """Check if too many reminders were sent recently for a goal."""
        recent = self._user_reminder_log.get(f"{user_id}:{goal_id}", [])
        now = time.time()
        recent_count = sum(1 for r in recent if now - r.get("timestamp", 0) < hours * 3600)
        return recent_count >= 2

    def _check_milestone_due(
        self, user_id: str, goal: Goal
    ) -> Optional[GoalReminder]:
        """Check if a milestone is due."""
        now = time.time()
        for milestone in goal.milestones:
            if milestone.deadline and not milestone.completed_at:
                try:
                    deadline = float(milestone.deadline)
                    if now >= deadline:
                        return GoalReminder(
                            reminder_id=str(uuid.uuid4()),
                            user_id=user_id,
                            goal_id=goal.goal_id,
                            title=f"Milestone due: {milestone.title}",
                            message=f"You have a milestone due for your goal '{goal.title}': {milestone.title}. Time to tackle it!",
                            reason=ReminderReason.MILESTONE_DUE.value,
                            scheduled_for=now,
                            priority=self._calculate_priority(goal, "milestone_due"),
                            context={"milestone_id": milestone.milestone_id},
                        )
                except (ValueError, TypeError):
                    pass
        return None

    def _check_progress_needed(
        self,
        user_id: str,
        goal: Goal,
        conversation_analysis: ConversationAnalysis,
        relationship_metrics: Optional[Any],
    ) -> Optional[GoalReminder]:
        """Check if a progress check is needed."""
        now = time.time()
        days_since_interaction = (now - goal.last_interaction) / 86400 if goal.last_interaction else float("inf")

        # Check weekly for active goals with low progress
        if (
            goal.status == GoalStatus.IN_PROGRESS.value
            and goal.progress_percentage < 0.3
            and days_since_interaction >= 7
        ):
            comfort = getattr(relationship_metrics, "comfort", 0.5) if relationship_metrics else 0.5
            message = self._build_progress_message(goal, conversation_analysis, comfort)
            return GoalReminder(
                reminder_id=str(uuid.uuid4()),
                user_id=user_id,
                goal_id=goal.goal_id,
                title=f"Progress check: {goal.title}",
                message=message,
                reason=ReminderReason.PROGRESS_CHECK.value,
                scheduled_for=now,
                priority=self._calculate_priority(goal, "progress_check"),
                context={"progress": goal.progress_percentage},
            )
        return None

    def _build_progress_message(
        self,
        goal: Goal,
        conversation_analysis: ConversationAnalysis,
        comfort: float,
    ) -> str:
        """Build a personalized progress check message based on relationship stage."""
        if comfort < 0.3:
            return f"I noticed you haven't made much progress on '{goal.title}' recently. Would you like to talk about what's getting in the way?"
        elif comfort < 0.7:
            return f"Just checking in on your goal '{goal.title}'. You're at {goal.progress_percentage * 100:.0f}% — how can I help you move forward?"
        else:
            return f"Hey! How's your goal '{goal.title}' coming along? You're at {goal.progress_percentage * 100:.0f}% and I'm excited to see you reach the finish line!"

    def _check_motivation_reminder(
        self,
        user_id: str,
        goal: Goal,
        conversation_analysis: ConversationAnalysis,
    ) -> Optional[GoalReminder]:
        """Check if a motivation boost is needed."""
        now = time.time()
        sentiment = conversation_analysis.sentiment if conversation_analysis.sentiment else "neutral"

        if goal.motivation_score < 0.3 and now - goal.last_interaction > 86400:
            message = "I know you've been working hard on this — let's keep going!"
            if "negative" in sentiment or "very_negative" in str(sentiment):
                message = "I know it's tough right now, but your goal '{title}' matters. One step at a time."
            return GoalReminder(
                reminder_id=str(uuid.uuid4()),
                user_id=user_id,
                goal_id=goal.goal_id,
                title=f"Need motivation for: {goal.title}",
                message=message.format(title=goal.title) if "{title}" in message else message,
                reason=ReminderReason.MOTIVATION.value,
                scheduled_for=now,
                priority=self._calculate_priority(goal, "motivation"),
            )
        return None

    def _check_abandonment(
        self,
        user_id: str,
        goal: Goal,
        conversation_analysis: ConversationAnalysis,
    ) -> Optional[GoalReminder]:
        """Check if a goal is at risk of abandonment."""
        now = time.time()
        days_since = (now - goal.last_interaction) / 86400 if goal.last_interaction else float("inf")

        if days_since >= 14 and goal.status == GoalStatus.IN_PROGRESS.value:
            return GoalReminder(
                reminder_id=str(uuid.uuid4()),
                user_id=user_id,
                goal_id=goal.goal_id,
                title=f"Goal check-in: {goal.title}",
                message=f"It's been a while since we talked about your goal '{goal.title}'. Everything okay? I'm here if you want to pick it back up or adjust course.",
                reason=ReminderReason.ABANDONMENT_WARNING.value,
                scheduled_for=now,
                priority=self._calculate_priority(goal, "abandonment_warning"),
            )
        return None

    def _calculate_priority(
        self, goal: Goal, reason: str
    ) -> float:
        """Calculate reminder priority based on goal priority, emotional importance, and reason."""
        base = (goal.priority / 5.0) * 0.4 + goal.emotional_importance * 0.3 + (1 - goal.progress_percentage) * 0.3

        reason_multipliers = {
            "milestone_due": 1.2,
            "progress_check": 0.8,
            "motivation": 0.7,
            "abandonment_warning": 1.0,
            "celebration": 1.1,
        }
        return min(1.0, base * reason_multipliers.get(reason, 1.0))

    def _log_reminder(self, user_id: str, reminder: GoalReminder) -> None:
        """Log a reminder for spam prevention."""
        key = f"{user_id}:{reminder.goal_id}"
        if key not in self._user_reminder_log:
            self._user_reminder_log[key] = []
        self._user_reminder_log[key].append({
            "timestamp": reminder.scheduled_for,
            "reason": reminder.reason,
            "message": reminder.message,
        })
        # Keep only last 50 entries per goal
        if len(self._user_reminder_log[key]) > 50:
            self._user_reminder_log[key] = self._user_reminder_log[key][-50:]

    async def get_pending_reminders(self, user_id: str) -> List[GoalReminder]:
        """Get all unsent reminders for a user."""
        return [r for r in self._reminders.get(user_id, []) if not r.sent]

    async def mark_reminder_sent(self, reminder_id: str) -> bool:
        """Mark a reminder as sent."""
        for user_id, user_reminders in self._reminders.items():
            for reminder in user_reminders:
                if reminder.reminder_id == reminder_id:
                    reminder.sent = True
                    return True
        return False

    async def get_reminder(self, reminder_id: str) -> Optional[GoalReminder]:
        """Get a specific reminder by ID."""
        for user_id, user_reminders in self._reminders.items():
            for reminder in user_reminders:
                if reminder.reminder_id == reminder_id:
                    return reminder
        return None

    async def generate_celebration(
        self, user_id: str, goal: Goal
    ) -> Optional[GoalReminder]:
        """Generate a celebration reminder when a goal is completed."""
        if goal.status == GoalStatus.COMPLETED.value and goal.completed_at:
            return GoalReminder(
                reminder_id=str(uuid.uuid4()),
                user_id=user_id,
                goal_id=goal.goal_id,
                title=f"Congratulations on completing: {goal.title}!",
                message=f"You did it! '{goal.title}' is complete. I'm so proud of your dedication!",
                reason=ReminderReason.CELEBRATION.value,
                scheduled_for=time.time(),
                priority=0.9,
            )
        return None

    async def get_all_reminders(self, user_id: str) -> List[GoalReminder]:
        """Get all reminders (sent and unsent) for a user."""
        return self._reminders.get(user_id, [])

    async def clear_history(self, user_id: str, days: float = 7.0) -> int:
        """Clear reminder history older than the specified number of days."""
        now = time.time()
        cutoff = now - (days * 86400)
        cleared = 0
        keys_to_remove = [
            k for k, v in self._user_reminder_log.items()
            if all(r.get("timestamp", 0) < cutoff for r in v)
        ]
        for k in keys_to_remove:
            del self._user_reminder_log[k]
            cleared += 1
        return cleared