"""
Progress Detector — Automatically detects goal progress from conversations.

Recognizes patterns like:
  "I finished chapter 3."
  "I finally got promoted."
  "I lost 5 kilograms."
  "My startup launched."

Updates goals automatically when progress is mentioned.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Dict, List, Optional

from brain.exceptions import ProgressDetectionError
from brain.interfaces import ConversationAnalysis, Goal, GoalStatus, MilestoneStatus

logger = logging.getLogger("nyra.brain.progress_detector")


class ProgressDetector:
    """Detects and applies progress mentions from conversations to goals."""

    def __init__(self) -> None:
        self._progress_patterns = self._build_patterns()

    def _build_patterns(self) -> List[tuple]:
        """Build regex patterns for progress detection."""
        return [
            (re.compile(r"\bfinished\b|\bcompleted\b|\bdone\b|\bfinish\b|\bcompletion\b", re.I), "completed"),
            (re.compile(r"\blost\b|\bloss\b|\bdown\b.*\b\d+\s*(kg|kilograms|pounds?|lbs?|lb)\b", re.I), "weight_loss"),
            (re.compile(r"\bgained\b|\bgain.*\bmuscle\b", re.I), "muscle_gain"),
            (re.compile(r"\bpromoted\b|\bpromotion\b|\bgot promoted\b|\breceived a title\b", re.I), "promotion"),
            (re.compile(r"\blaunc(h|ed)\b|\blaunching\b", re.I), "launch"),
            (re.compile(r"\bchapter\s+(\d+)\b.*(finished|completed|done)", re.I), "chapter"),
            (re.compile(r"\b(\d+)\s*(kg|kilograms|pounds?|lbs?|lb)\b", re.I), "measurement"),
            (re.compile(r"\bpassed\b|\bscore\b|\bexam\b|\btest\b", re.I), "achievement"),
            (re.compile(r"\bstarted\b|\bbeginning\b|\bbeginning to\b", re.I), "started"),
            (re.compile(r"\bimproved\b|\bbetter\b|\bprogress\b|\bmaking progress\b", re.I), "progress"),
            (re.compile(r"\breached\b|\bhit\b|\bachieved\b|\bmilestone\b", re.I), "milestone"),
            (re.compile(r"\bfirst\b.*(done|completed|finished|achieved)", re.I), "first_achievement"),
            (re.compile(r"\bweek\s+(\d+)\b.*(complete|done|finished)", re.I), "weekly_progress"),
            (re.compile(r"\bmonth\s+(\d+)\b.*(complete|done|finished)", re.I), "monthly_progress"),
            (re.compile(r"\bday\s+(\d+)\b.*(complete|done|finished)", re.I), "daily_progress"),
            (re.compile(r"\b(habit|routine)\s+(done|completed|maintained)", re.I), "habit_maintenance"),
            (re.compile(r"\bstreak\b.*\b(\d+)\b", re.I), "streak"),
            (re.compile(r"\bnew\b.*(personal best|record|highest|most)", re.I), "personal_best"),
            (re.compile(r"\b(half|50%|halfway)\b", re.I), "halfway"),
            (re.compile(r"\b(almost|nearly|close to)\s+(done|finished|complete)", re.I), "near_completion"),
            (re.compile(r"\bsaved\b.*\b(\d+)\b", re.I), "savings_progress"),
            (re.compile(r"\bearned\b.*\b(\d+)\b", re.I), "earning_progress"),
            (re.compile(r"\bwrote\b|\bwriting\b", re.I), "creative_progress"),
            (re.compile(r"\bread\b|\breadin?g\b", re.I), "learning_progress"),
            (re.compile(r"\bpracticed?\b|\bpractice\b", re.I), "practice_progress"),
            (re.compile(r"\bbuilt\b|\bbuilding\b", re.I), "building_progress"),
            (re.compile(r"\bran\b|\brunning\b|\bwalked?\b|\bwalking\b", re.I), "exercise_progress"),
            (re.compile(r"\bmeditated?\b|\bmeditation\b", re.I), "meditation_progress"),
        ]

    async def detect_progress(
        self,
        user_id: str,
        goals: List[Goal],
        conversation_analysis: ConversationAnalysis,
    ) -> Dict[str, Any]:
        """Detect progress mentions in a conversation and update goals."""
        try:
            results: Dict[str, Any] = {"updated_goals": [], "progress_applied": []}
            message = conversation_analysis.user_message.lower()
            if not message:
                return results

            for goal in goals:
                if goal.status in (GoalStatus.COMPLETED.value, GoalStatus.ABANDONED.value, GoalStatus.ARCHIVED.value):
                    continue

                progress_change = self._match_progress(message, goal)
                if progress_change is not None:
                    old_progress = goal.progress_percentage
                    new_progress = min(1.0, goal.progress_percentage + progress_change)

                    if new_progress > old_progress:
                        goal.progress_percentage = new_progress
                        goal.last_interaction = __import__("time").time()
                        if new_progress >= 1.0:
                            goal.status = GoalStatus.COMPLETED.value
                            goal.completed_at = __import__("time").time()

                        results["updated_goals"].append(goal.goal_id)
                        results["progress_applied"].append({
                            "goal_id": goal.goal_id,
                            "old_progress": old_progress,
                            "new_progress": new_progress,
                            "trigger": "progress_detection",
                        })
                        logger.debug(
                            "Progress detected for goal %s: %.2f -> %.2f",
                            goal.goal_id,
                            old_progress,
                            new_progress,
                        )

            return results
        except Exception as exc:
            raise ProgressDetectionError(
                message=f"Progress detection failed: {exc}",
                module="progress_detector",
                cause=exc,
            ) from exc

    def _match_progress(self, message: str, goal: Goal) -> Optional[float]:
        """Match message against progress patterns and return progress delta."""
        for pattern, label in self._progress_patterns:
            if pattern.search(message):
                return self._calculate_progress_delta(label, message, goal)
        return None

    def _calculate_progress_delta(
        self, label: str, message: str, goal: Goal
    ) -> float:
        """Calculate the progress delta for a matched pattern."""
        goal_title = goal.title.lower()
        message_lower = message.lower()

        if label == "chapter":
            return 0.1
        elif label == "weight_loss":
            if "weight" in goal_title or "fitness" in goal_title or "kg" in goal_title:
                return 0.1
        elif label == "muscle_gain":
            if "muscle" in goal_title or "fitness" in goal_title or "strength" in goal_title:
                return 0.1
        elif label == "promotion":
            if "career" in goal_title or "job" in goal_title or "promotion" in goal_title:
                return 0.3
        elif label == "launch":
            if "launch" in goal_title or "startup" in goal_title or "project" in goal_title:
                return 0.25
        elif label == "measurement":
            if any(w in goal_title for w in ["weight", "fitness", "lose", "gain"]):
                return 0.05
        elif label == "achievement":
            if any(w in goal_title for w in ["learn", "study", "test", "exam", "skill"]):
                return 0.05
        elif label == "started":
            if goal.progress_percentage < 0.1:
                return 0.1
        elif label == "progress":
            return 0.05
        elif label == "milestone":
            return 0.1
        elif label == "completed":
            if any(w in message_lower for w in ["finished", "completed", "done"]):
                if any(w in goal_title for w in ["chapter", "module", "lesson", "week", "step"]):
                    return 0.1
                if any(w in goal_title for w in ["all", "complete", "finish"]):
                    return 0.5

        return 0.02

    async def check_goal_mention(
        self,
        conversation_analysis: ConversationAnalysis,
        goals: List[Goal],
    ) -> List[str]:
        """Check if any goal is mentioned in the conversation."""
        mentioned: List[str] = []
        message = conversation_analysis.user_message.lower()

        for goal in goals:
            goal_title_words = set(re.findall(r"\w+", goal.title.lower()))
            message_words = set(re.findall(r"\w+", message))
            overlap = goal_title_words & message_words
            if len(overlap) >= 2:
                mentioned.append(goal.goal_id)

        return mentioned

    async def detect_milestone_progress(
        self,
        user_id: str,
        goals: List[Goal],
        conversation_analysis: ConversationAnalysis,
    ) -> Dict[str, Any]:
        """Detect if any milestones are mentioned as completed in the conversation."""
        results: Dict[str, Any] = {"completed_milestones": [], "updated_goals": []}
        message = conversation_analysis.user_message.lower()
        if not message:
            return results

        import time as _time

        for goal in goals:
            if goal.status in (GoalStatus.COMPLETED.value, GoalStatus.ABANDONED.value, GoalStatus.ARCHIVED.value):
                continue
            for milestone in goal.milestones:
                if milestone.status in (MilestoneStatus.COMPLETED.value, MilestoneStatus.SKIPPED.value):
                    continue
                milestone_words = set(re.findall(r"\w+", milestone.title.lower()))
                message_words = set(re.findall(r"\w+", message))
                overlap = milestone_words & message_words
                if len(overlap) >= 2 or any(
                    kw in message
                    for kw in ["milestone", "step", "phase", "stage"]
                    if kw in milestone.title.lower()
                ):
                    completion_keywords = ["finished", "completed", "done", "achieved", "reached", "passed"]
                    if any(kw in message for kw in completion_keywords):
                        milestone.status = MilestoneStatus.COMPLETED.value
                        milestone.completed_at = str(_time.time())
                        goal.progress_percentage = self._recalculate_goal_progress(goal)
                        goal.last_interaction = _time.time()
                        if goal.progress_percentage >= 1.0 and goal.status != GoalStatus.COMPLETED.value:
                            goal.status = GoalStatus.COMPLETED.value
                            goal.completed_at = _time.time()
                        results["completed_milestones"].append({
                            "milestone_id": milestone.milestone_id,
                            "title": milestone.title,
                            "goal_id": goal.goal_id,
                        })
                        if goal.goal_id not in results["updated_goals"]:
                            results["updated_goals"].append(goal.goal_id)

        return results

    def _recalculate_goal_progress(self, goal: Goal) -> float:
        """Recalculate goal progress from milestone statuses."""
        if not goal.milestones:
            return goal.progress_percentage
        total_weight = 0.0
        completed_weight = 0.0
        for m in goal.milestones:
            weight = m.progress_contribution if m.progress_contribution > 0 else (1.0 / len(goal.milestones))
            total_weight += weight
            if m.status == MilestoneStatus.COMPLETED.value:
                completed_weight += weight
        if total_weight > 0:
            return completed_weight / total_weight
        return goal.progress_percentage