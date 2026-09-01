"""
Proactive Assistant — Generates and manages proactive actions.

Handles reminders, celebrations, encouragements, and follow-ups
with spam prevention and frequency capping.
"""

from __future__ import annotations

import logging
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from brain.exceptions import ProactiveAssistanceError
from brain.interfaces import (
    Goal,
    GoalReminder,
    MotivationState,
    Prediction,
    ProactiveAction,
    ReminderReason,
)

logger = logging.getLogger("nyra.brain.proactive_assistant")


@dataclass
class SpamPrevention:
    """Spam prevention state for a user."""

    user_id: str = ""
    last_action_time: float = 0.0
    action_count_last_hour: int = 0
    action_count_last_day: int = 0
    action_count_last_week: int = 0
    hourly_limit: int = 3
    daily_limit: int = 10
    weekly_limit: int = 30
    cooldown_minutes: int = 30


@dataclass
class ActionTypeConfig:
    """Configuration for an action type."""

    action_type: str = ""
    priority_weight: float = 1.0
    confidence_threshold: float = 0.5
    cooldown_minutes: int = 60
    max_per_day: int = 5
    enabled: bool = True


class ProactiveAssistant:
    """
    Generates and manages proactive actions.

    Handles reminders, celebrations, encouragements, and follow-ups
    with spam prevention and frequency capping.
    """

    def __init__(
        self,
        spam_prevention_enabled: bool = True,
        default_cooldown_minutes: int = 30,
        max_actions_per_hour: int = 3,
        max_actions_per_day: int = 10,
    ) -> None:
        """
        Initialize the ProactiveAssistant.

        Args:
            spam_prevention_enabled: Whether to enable spam prevention
            default_cooldown_minutes: Default cooldown between actions
            max_actions_per_hour: Maximum actions per hour
            max_actions_per_day: Maximum actions per day
        """
        self._spam_prevention_enabled = spam_prevention_enabled
        self._default_cooldown_minutes = default_cooldown_minutes
        self._max_actions_per_hour = max_actions_per_hour
        self._max_actions_per_day = max_actions_per_day

        self._actions: Dict[str, ProactiveAction] = {}
        self._user_actions: Dict[str, List[str]] = {}
        self._spam_prevention: Dict[str, SpamPrevention] = {}
        self._action_configs: Dict[str, ActionTypeConfig] = {}

        self._initialize_action_configs()
        logger.info(
            "ProactiveAssistant initialized (spam_prevention=%s, cooldown=%dm)",
            spam_prevention_enabled,
            default_cooldown_minutes,
        )

    def _initialize_action_configs(self) -> None:
        """Initialize action type configurations."""
        self._action_configs = {
            "reminder": ActionTypeConfig(
                action_type="reminder",
                priority_weight=1.0,
                confidence_threshold=0.6,
                cooldown_minutes=60,
                max_per_day=3,
            ),
            "celebration": ActionTypeConfig(
                action_type="celebration",
                priority_weight=1.2,
                confidence_threshold=0.7,
                cooldown_minutes=30,
                max_per_day=5,
            ),
            "encouragement": ActionTypeConfig(
                action_type="encouragement",
                priority_weight=0.8,
                confidence_threshold=0.5,
                cooldown_minutes=120,
                max_per_day=3,
            ),
            "follow_up": ActionTypeConfig(
                action_type="follow_up",
                priority_weight=0.9,
                confidence_threshold=0.5,
                cooldown_minutes=60,
                max_per_day=4,
            ),
            "check_in": ActionTypeConfig(
                action_type="check_in",
                priority_weight=0.7,
                confidence_threshold=0.4,
                cooldown_minutes=180,
                max_per_day=2,
            ),
            "suggestion": ActionTypeConfig(
                action_type="suggestion",
                priority_weight=0.6,
                confidence_threshold=0.5,
                cooldown_minutes=120,
                max_per_day=3,
            ),
        }

    async def generate_proactive_actions(
        self,
        user_id: str,
        active_goals: Optional[List[Goal]] = None,
        motivation_states: Optional[List[MotivationState]] = None,
        active_predictions: Optional[List[Prediction]] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> List[ProactiveAction]:
        """
        Generate proactive actions based on current state.

        Args:
            user_id: The user identifier
            active_goals: Current active goals
            motivation_states: Current motivation states
            active_predictions: Current active predictions
            context: Additional context

        Returns:
            List of generated proactive actions
        """
        try:
            actions: List[ProactiveAction] = []

            # Generate goal-based actions
            if active_goals:
                goal_actions = await self._generate_goal_actions(
                    user_id, active_goals, motivation_states
                )
                actions.extend(goal_actions)

            # Generate prediction-based actions
            if active_predictions:
                prediction_actions = await self._generate_prediction_actions(
                    user_id, active_predictions
                )
                actions.extend(prediction_actions)

            # Generate context-based actions
            if context:
                context_actions = await self._generate_context_actions(
                    user_id, context
                )
                actions.extend(context_actions)

            # Apply spam prevention
            if self._spam_prevention_enabled:
                actions = await self._apply_spam_prevention(user_id, actions)

            # Sort by priority
            actions.sort(key=lambda a: a.priority, reverse=True)

            # Store actions
            for action in actions:
                self._actions[action.action_id] = action
                if user_id not in self._user_actions:
                    self._user_actions[user_id] = []
                self._user_actions[user_id].append(action.action_id)

            logger.info(
                "Generated %d proactive actions for user %s", len(actions), user_id
            )
            return actions

        except Exception as e:
            logger.error("Failed to generate proactive actions: %s", e)
            raise ProactiveAssistanceError(
                f"Failed to generate proactive actions: {e}",
                module="proactive_assistant",
                cause=e,
            )

    async def _generate_goal_actions(
        self,
        user_id: str,
        goals: List[Goal],
        motivation_states: Optional[List[MotivationState]] = None,
    ) -> List[ProactiveAction]:
        """Generate actions based on goals."""
        actions: List[ProactiveAction] = []
        current_time = time.time()

        # Create motivation lookup
        motivation_map = {}
        if motivation_states:
            motivation_map = {m.goal_id: m for m in motivation_states}

        for goal in goals:
            # Check for milestone reminders
            if goal.deadline:
                try:
                    deadline_ts = float(goal.deadline)
                    days_until = (deadline_ts - current_time) / 86400
                    if 0 < days_until <= 3:
                        action = ProactiveAction(
                            action_id=f"action_{user_id}_{uuid.uuid4().hex[:8]}",
                            user_id=user_id,
                            action_type="reminder",
                            title=f"Goal deadline approaching: {goal.title}",
                            message=f"Your goal '{goal.title}' is due in {days_until:.1f} days.",
                            priority=0.8,
                            confidence=0.7,
                            created_at=current_time,
                        )
                        actions.append(action)
                except (ValueError, TypeError):
                    pass

            # Check for stalled goals
            if goal.last_interaction > 0:
                hours_since = (current_time - goal.last_interaction) / 3600
                if hours_since > 168:  # 7 days
                    action = ProactiveAction(
                        action_id=f"action_{user_id}_{uuid.uuid4().hex[:8]}",
                        user_id=user_id,
                        action_type="encouragement",
                        title=f"Goal needs attention: {goal.title}",
                        message=f"It's been a while since you worked on '{goal.title}'. Need any help?",
                        priority=0.6,
                        confidence=0.5,
                        created_at=current_time,
                    )
                    actions.append(action)

            # Check for completion celebrations
            if goal.progress_percentage >= 100:
                action = ProactiveAction(
                    action_id=f"action_{user_id}_{uuid.uuid4().hex[:8]}",
                    user_id=user_id,
                    action_type="celebration",
                    title=f"Goal completed: {goal.title}",
                    message=f"Congratulations! You've completed '{goal.title}'!",
                    priority=0.9,
                    confidence=0.9,
                    created_at=current_time,
                )
                actions.append(action)

            # Check for burnout risk
            motivation = motivation_map.get(goal.goal_id)
            if motivation and motivation.burnout_risk > 0.7:
                action = ProactiveAction(
                    action_id=f"action_{user_id}_{uuid.uuid4().hex[:8]}",
                    user_id=user_id,
                    action_type="check_in",
                    title=f"Burnout risk detected: {goal.title}",
                    message=f"You seem to be burning out on '{goal.title}'. Want to take a break?",
                    priority=0.7,
                    confidence=0.6,
                    created_at=current_time,
                )
                actions.append(action)

        return actions

    async def _generate_prediction_actions(
        self,
        user_id: str,
        predictions: List[Prediction],
    ) -> List[ProactiveAction]:
        """Generate actions based on predictions."""
        actions: List[ProactiveAction] = []
        current_time = time.time()

        for prediction in predictions:
            if prediction.confidence < 0.6:
                continue

            # Generate action based on prediction type
            if prediction.prediction_type == "need_prediction":
                action = ProactiveAction(
                    action_id=f"action_{user_id}_{uuid.uuid4().hex[:8]}",
                    user_id=user_id,
                    action_type="suggestion",
                    title=f"Predicted need: {prediction.title}",
                    message=prediction.description,
                    priority=prediction.confidence * 0.8,
                    confidence=prediction.confidence,
                    related_prediction_id=prediction.prediction_id,
                    created_at=current_time,
                )
                actions.append(action)

            elif prediction.prediction_type == "mood_prediction":
                action = ProactiveAction(
                    action_id=f"action_{user_id}_{uuid.uuid4().hex[:8]}",
                    user_id=user_id,
                    action_type="check_in",
                    title=f"Mood forecast: {prediction.title}",
                    message=prediction.description,
                    priority=prediction.confidence * 0.6,
                    confidence=prediction.confidence,
                    related_prediction_id=prediction.prediction_id,
                    created_at=current_time,
                )
                actions.append(action)

        return actions

    async def _generate_context_actions(
        self,
        user_id: str,
        context: Dict[str, Any],
    ) -> List[ProactiveAction]:
        """Generate actions based on context."""
        actions: List[ProactiveAction] = []
        current_time = time.time()

        # Check for time-based triggers
        hour = context.get("hour", datetime.now().hour)
        if 22 <= hour or hour < 6:
            # Late night/early morning
            if context.get("user_active", False):
                action = ProactiveAction(
                    action_id=f"action_{user_id}_{uuid.uuid4().hex[:8]}",
                    user_id=user_id,
                    action_type="check_in",
                    title="Late night check-in",
                    message="It's getting late. Remember to rest!",
                    priority=0.4,
                    confidence=0.3,
                    created_at=current_time,
                )
                actions.append(action)

        # Check for stress indicators
        stress_level = context.get("stress_level", 0.0)
        if stress_level > 0.7:
            action = ProactiveAction(
                action_id=f"action_{user_id}_{uuid.uuid4().hex[:8]}",
                user_id=user_id,
                action_type="encouragement",
                title="Stress support",
                message="I notice things seem stressful. Want to talk about it?",
                priority=0.7,
                confidence=0.6,
                created_at=current_time,
            )
            actions.append(action)

        return actions

    async def _apply_spam_prevention(
        self,
        user_id: str,
        actions: List[ProactiveAction],
    ) -> List[ProactiveAction]:
        """Apply spam prevention to filter actions."""
        if not actions:
            return actions

        # Get or create spam prevention state
        if user_id not in self._spam_prevention:
            self._spam_prevention[user_id] = SpamPrevention(user_id=user_id)

        spam_state = self._spam_prevention[user_id]
        current_time = time.time()

        # Update counters
        hour_ago = current_time - 3600
        day_ago = current_time - 86400

        # Count recent actions
        user_action_ids = self._user_actions.get(user_id, [])
        recent_actions = [
            self._actions[aid]
            for aid in user_action_ids
            if aid in self._actions
        ]

        spam_state.action_count_last_hour = sum(
            1 for a in recent_actions
            if a.created_at >= hour_ago
        )
        spam_state.action_count_last_day = sum(
            1 for a in recent_actions
            if a.created_at >= day_ago
        )

        # Check cooldown
        time_since_last = current_time - spam_state.last_action_time
        cooldown_seconds = spam_state.cooldown_minutes * 60

        filtered_actions = []
        for action in actions:
            # Check hourly limit
            if spam_state.action_count_last_hour >= spam_state.hourly_limit:
                logger.debug("Skipping action due to hourly limit")
                continue

            # Check daily limit
            if spam_state.action_count_last_day >= spam_state.daily_limit:
                logger.debug("Skipping action due to daily limit")
                continue

            # Check cooldown
            if time_since_last < cooldown_seconds:
                logger.debug("Skipping action due to cooldown")
                continue

            # Check action type config
            config = self._action_configs.get(action.action_type)
            if config and not config.enabled:
                continue

            filtered_actions.append(action)

        # Update last action time if any actions remain
        if filtered_actions:
            spam_state.last_action_time = current_time

        return filtered_actions

    async def get_pending_actions(self, user_id: str) -> List[ProactiveAction]:
        """Get pending (unsent) actions for a user."""
        user_action_ids = self._user_actions.get(user_id, [])
        pending = []

        for action_id in user_action_ids:
            action = self._actions.get(action_id)
            if action and not action.sent:
                pending.append(action)

        return sorted(pending, key=lambda a: a.priority, reverse=True)

    async def mark_action_sent(self, action_id: str) -> Optional[ProactiveAction]:
        """Mark an action as sent."""
        action = self._actions.get(action_id)
        if not action:
            return None

        action.sent = True
        action.metadata["sent_at"] = time.time()

        logger.info("Marked action %s as sent", action_id)
        return action

    async def get_action_history(
        self,
        user_id: str,
        action_type: Optional[str] = None,
        limit: int = 50,
    ) -> List[ProactiveAction]:
        """Get action history for a user."""
        user_action_ids = self._user_actions.get(user_id, [])
        history = []

        for action_id in user_action_ids:
            action = self._actions.get(action_id)
            if action:
                if action_type is None or action.action_type == action_type:
                    history.append(action)

        return sorted(history, key=lambda a: a.created_at, reverse=True)[:limit]

    async def cancel_action(self, action_id: str) -> bool:
        """Cancel a pending action."""
        action = self._actions.get(action_id)
        if not action or action.sent:
            return False

        action.metadata["cancelled"] = True
        action.metadata["cancelled_at"] = time.time()

        return True

    def get_action_config(self, action_type: str) -> Optional[ActionTypeConfig]:
        """Get configuration for an action type."""
        return self._action_configs.get(action_type)

    def update_action_config(
        self,
        action_type: str,
        config: ActionTypeConfig,
    ) -> None:
        """Update configuration for an action type."""
        self._action_configs[action_type] = config

    def get_spam_prevention_state(self, user_id: str) -> Optional[SpamPrevention]:
        """Get spam prevention state for a user."""
        return self._spam_prevention.get(user_id)

    def get_stats(self) -> Dict[str, Any]:
        """Get proactive assistant statistics."""
        return {
            "total_actions": len(self._actions),
            "users_tracked": len(self._user_actions),
            "action_types": len(self._action_configs),
            "spam_prevention_users": len(self._spam_prevention),
        }


# Need datetime for context actions
from datetime import datetime