"""
Motivation Engine — Tracks motivation, confidence, momentum, and burnout risk
for all user goals.

Tracks:
  - motivation
  - confidence
  - momentum
  - burnout risk
  - frustration
  - celebration opportunities

Adjusts encouragement dynamically based on conversation sentiment,
interaction frequency, and progress patterns.
"""

from __future__ import annotations

import logging
import time
from typing import Any, Dict, List, Optional

from brain.exceptions import MotivationError
from brain.interfaces import (
    BrainResponse,
    ConversationAnalysis,
    Goal,
    GoalStatus,
    MotivationState,
    Sentiment,
)

logger = logging.getLogger("nyra.brain.motivation_engine")


class MotivationEngine:
    """Tracks and updates motivation state for user goals."""

    def __init__(self) -> None:
        self._states: Dict[str, MotivationState] = {}
        self._state_history: Dict[str, List[Dict[str, Any]]] = {}

    async def get_or_create_state(self, goal_id: str) -> MotivationState:
        """Get motivation state for a goal, creating if needed."""
        if goal_id not in self._states:
            self._states[goal_id] = MotivationState(goal_id=goal_id)
        return self._states[goal_id]

    async def get_motivation(self, goal_id: str) -> MotivationState:
        """Get motivation state for a goal."""
        if goal_id not in self._states:
            return MotivationState(goal_id=goal_id)
        return self._states[goal_id]

    async def get_all_motivation(self, user_id: str) -> List[MotivationState]:
        """Get all motivation states for a user's goals."""
        return [s for s in self._states.values() if s.goal_id]

    async def update_motivation(
        self,
        goal_id: str,
        context: ConversationAnalysis,
        response: Optional[BrainResponse] = None,
        goal: Optional[Goal] = None,
    ) -> MotivationState:
        """Update motivation state based on conversation context."""
        try:
            state = await self.get_or_create_state(goal_id)
            now = time.time()
            old_values = dict(
                motivation=state.motivation,
                confidence=state.confidence,
                momentum=state.momentum,
                burnout_risk=state.burnout_risk,
                frustration=state.frustration,
            )

            message = context.user_message.lower() if context.user_message else ""

            # Update based on sentiment
            if context.sentiment == "very_positive":
                state.motivation = min(1.0, state.motivation + 0.08)
                state.confidence = min(1.0, state.confidence + 0.05)
            elif context.sentiment == "positive":
                state.motivation = min(1.0, state.motivation + 0.04)
                state.confidence = min(1.0, state.confidence + 0.02)
            elif context.sentiment == "very_negative":
                state.motivation = max(0.0, state.motivation - 0.1)
                state.frustration = min(1.0, state.frustration + 0.08)
            elif context.sentiment == "negative":
                state.motivation = max(0.0, state.motivation - 0.05)
                state.frustration = min(1.0, state.frustration + 0.05)

            # Update based on stress indicators
            if context.stress_indicators:
                state.burnout_risk = min(1.0, state.burnout_risk + 0.03 * len(context.stress_indicators))
                state.motivation = max(0.0, state.motivation - 0.02 * len(context.stress_indicators))

            # Update based on goal progress
            if goal:
                if goal.status == GoalStatus.COMPLETED.value:
                    state.motivation = min(1.0, state.motivation + 0.2)
                    state.confidence = min(1.0, state.confidence + 0.1)
                    state.momentum = max(0.0, state.momentum - 0.1)  # momentum resets on completion
                elif goal.progress_percentage > 0.5:
                    state.motivation = min(1.0, state.motivation + 0.05)
                    state.momentum = min(1.0, state.momentum + 0.03)
                elif goal.progress_percentage < 0.2 and goal.status == GoalStatus.ACTIVE.value:
                    state.motivation = max(0.0, state.motivation - 0.03)
                    state.momentum = max(0.0, state.momentum - 0.05)

            # Update based on stress indicators in message
            if context.stress_indicators:
                state.burnout_risk = min(1.0, state.burnout_risk + 0.02)

            # Recovery when user talks about goals
            if any(w in message for w in ["goal", "progress", "working on", "trying"]):
                state.motivation = min(1.0, state.motivation + 0.03)
            if any(w in message for w in ["struggling", "hard", "difficult", "can't"]):
                state.frustration = min(1.0, state.frustration + 0.05)
                state.burnout_risk = min(1.0, state.burnout_risk + 0.02)
            if any(w in message for w in ["doing great", "feeling good", "making progress"]):
                state.motivation = min(1.0, state.motivation + 0.05)
                state.frustration = max(0.0, state.frustration - 0.05)

            # Natural decay over time (motivation fades without interaction)
            days_since_update = state.last_update
            if days_since_update > 0:
                elapsed_days = (now - days_since_update) / 86400
                if elapsed_days > 1:
                    state.motivation = max(0.0, state.motivation - 0.005 * elapsed_days)
                    state.momentum = max(0.0, state.momentum - 0.003 * elapsed_days)

            # Burnout recovery
            if state.burnout_risk > 0.7 and state.frustration < 0.3:
                state.burnout_risk = min(1.0, state.burnout_risk - 0.05)

            # Momentum builds with consistency
            state.momentum = max(0.0, min(1.0, state.momentum + 0.02))

            state.last_update = now
            self._record_state_change(goal_id, old_values, state)

            logger.debug(
                "Motivation updated for goal %s: motivation=%.2f confidence=%.2f momentum=%.2f burnout=%.2f",
                goal_id,
                state.motivation,
                state.confidence,
                state.momentum,
                state.burnout_risk,
            )

            return state
        except Exception as exc:
            raise MotivationError(
                message=f"Motivation update failed: {exc}",
                module="motivation_engine",
                cause=exc,
            ) from exc

    def _record_state_change(
        self, goal_id: str, old_values: Dict[str, float], state: MotivationState
    ) -> None:
        """Record a state change for history tracking."""
        entry = {
            "timestamp": state.last_update,
            "old": old_values,
            "new": {
                "motivation": state.motivation,
                "confidence": state.confidence,
                "momentum": state.momentum,
                "burnout_risk": state.burnout_risk,
                "frustration": state.frustration,
            },
        }
        if goal_id not in self._state_history:
            self._state_history[goal_id] = []
        self._state_history[goal_id].append(entry)
        if len(self._state_history[goal_id]) > 100:
            self._state_history[goal_id] = self._state_history[goal_id][-100:]

    async def get_motivation_trends(self, goal_id: str) -> List[Dict[str, Any]]:
        """Get the history of motivation changes for a goal."""
        return self._state_history.get(goal_id, [])

    async def get_encouragement_message(
        self, goal: Goal, state: MotivationState
    ) -> str:
        """Generate a dynamic encouragement message based on current motivation state."""
        if state.burnout_risk > 0.7:
            return "I can see you're pushing hard on this. Maybe take a breather — rest is part of progress too."
        elif state.frustration > 0.6:
            return "I know this has been frustrating. Let's take it one step at a time — you've already made it this far."
        elif state.motivation < 0.3:
            return f"You've got this! '{goal.title}' is at {goal.progress_percentage * 100:.0f}% — small steps lead to big wins!"
        elif state.momentum < 0.2:
            return f"Consistent effort is the key. You're at {goal.progress_percentage * 100:.0f}% on '{goal.title}' — keep building that momentum!"
        elif goal.progress_percentage > 0.7:
            return f"You're doing great! '{goal.title}' is at {goal.progress_percentage * 100:.0f}% — the finish line is in sight!"
        elif state.motivation > 0.7:
            return f"Your energy is contagious! Keep pushing on '{goal.title}' — you're at {goal.progress_percentage * 100:.0f}%!"
        else:
            return f"Keep it up on '{goal.title}' — you're at {goal.progress_percentage * 100:.0f}% and I'm cheering you on!"

    async def get_burnout_risk(self, goal_id: str) -> float:
        """Get the current burnout risk for a goal."""
        state = await self.get_motivation(goal_id)
        return state.burnout_risk

    async def get_celebration_opportunities(self, user_id: str) -> List[str]:
        """Get goals that have celebration opportunities."""
        opportunities = []
        for state in self._states.values():
            if state.celebration_opportunities:
                opportunities.extend(state.celebration_opportunities)
        return opportunities

    async def add_celebration(self, goal_id: str, celebration: str) -> None:
        """Add a celebration opportunity for a goal."""
        state = await self.get_or_create_state(goal_id)
        if celebration not in state.celebration_opportunities:
            state.celebration_opportunities.append(celebration)

    async def get_motivation_summary(self, user_id: str) -> Dict[str, Any]:
        """Get a summary of motivation across all goals."""
        user_states = [s for s in self._states.values() if s.goal_id]
        if not user_states:
            return {"average_motivation": 0.5, "average_confidence": 0.5, "high_risk_count": 0}

        avg_motivation = sum(s.motivation for s in user_states) / len(user_states)
        avg_confidence = sum(s.confidence for s in user_states) / len(user_states)
        high_risk = sum(1 for s in user_states if s.burnout_risk > 0.7)

        return {
            "average_motivation": avg_motivation,
            "average_confidence": avg_confidence,
            "high_burnout_risk_count": high_risk,
            "total_tracked": len(user_states),
        }