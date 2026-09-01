"""
Personal History — Maintains structured personal history for users.

Tracks favorite foods, music, movies, books, places, career, education,
family, pets, hobbies, health preferences, routines, goals, dreams, projects.

Automatically merges duplicate information.
"""

from __future__ import annotations

import logging
import time
from typing import Any, Dict, List

from brain.exceptions import ReflectionError
from brain.interfaces import (
    ConversationAnalysis,
    PersonalHistory,
)

logger = logging.getLogger("nyra.brain.personal_history")

_HISTORY_CATEGORIES = {
    "food": "favorite_foods",
    "music": "favorite_music",
    "movie": "favorite_movies",
    "book": "favorite_books",
    "place": "favorite_places",
    "hobby": "hobbies",
    "health": "health_preferences",
    "goal": "goals",
    "dream": "dreams",
}


class PersonalHistoryEngine:
    """Maintains structured personal history for users."""

    def __init__(self) -> None:
        self._histories: Dict[str, PersonalHistory] = {}

    async def update_history(
        self,
        user_id: str,
        conversation_analysis: ConversationAnalysis,
    ) -> PersonalHistory:
        """Update personal history from a conversation analysis."""
        try:
            history = self._histories.get(
                user_id,
                PersonalHistory(user_id=user_id),
            )

            self._update_favorites(history, conversation_analysis)
            self._update_career(history, conversation_analysis)
            self._update_education(history, conversation_analysis)
            self._update_family(history, conversation_analysis)
            self._update_pets(history, conversation_analysis)
            self._update_hobbies(history, conversation_analysis)
            self._update_health_preferences(history, conversation_analysis)
            self._update_routines(history, conversation_analysis)
            self._update_goals(history, conversation_analysis)
            self._update_dreams(history, conversation_analysis)
            self._update_projects(history, conversation_analysis)

            history.last_updated = time.time()

            self._histories[user_id] = history

            return history

        except Exception as exc:
            raise ReflectionError(
                message=f"Personal history update failed: {exc}",
                module="personal_history",
                cause=exc,
            ) from exc

    async def get_history(self, user_id: str) -> PersonalHistory:
        """Get personal history for a user."""
        return self._histories.get(
            user_id,
            PersonalHistory(user_id=user_id),
        )

    async def get_preference(self, user_id: str, category: str) -> List[str]:
        """Get a specific preference category for a user."""
        history = await self.get_history(user_id)

        attr_map = {
            "food": "favorite_foods",
            "music": "favorite_music",
            "movies": "favorite_movies",
            "books": "favorite_books",
            "places": "favorite_places",
            "hobbies": "hobbies",
            "health": "health_preferences",
            "goals": "goals",
            "dreams": "dreams",
        }
        attr = attr_map.get(category, "")
        value = getattr(history, attr, []) if attr else []
        if isinstance(value, list) and value and isinstance(value[0], dict):
            return [str(v) for v in value]
        return [str(v) for v in value] if isinstance(value, list) else []

    async def reset_history(self, user_id: str) -> None:
        """Reset personal history for a user."""
        self._histories.pop(user_id, None)

    # ----------------------------------------------------------
    # Category updates
    # ----------------------------------------------------------

    def _update_favorites(
        self,
        history: PersonalHistory,
        analysis: ConversationAnalysis,
    ) -> None:
        msg_lower = analysis.user_message.lower() if analysis.user_message else ""

        for item in analysis.entities:
            item_lower = item.lower()

            if any(kw in msg_lower for kw in ["love", "favorite", "like"]):
                if "food" in msg_lower or "eat" in msg_lower:
                    self._add_unique(history.favorite_foods, item)
                elif "music" in msg_lower or "song" in msg_lower or "band" in msg_lower:
                    self._add_unique(history.favorite_music, item)
                elif "movie" in msg_lower or "film" in msg_lower:
                    self._add_unique(history.favorite_movies, item)
                elif "book" in msg_lower or "read" in msg_lower:
                    self._add_unique(history.favorite_books, item)
                elif "place" in msg_lower or "visit" in msg_lower or "location" in msg_lower:
                    self._add_unique(history.favorite_places, item)

    def _update_career(
        self,
        history: PersonalHistory,
        analysis: ConversationAnalysis,
    ) -> None:
        msg_lower = analysis.user_message.lower() if analysis.user_message else ""

        if "job" in msg_lower or "work" in msg_lower or "career" in msg_lower:
            for entity in analysis.entities:
                history.career = {
                    "current_role": entity,
                    "updated_at": time.time(),
                    **history.career,
                }

    def _update_education(
        self,
        history: PersonalHistory,
        analysis: ConversationAnalysis,
    ) -> None:
        msg_lower = analysis.user_message.lower() if analysis.user_message else ""

        if "school" in msg_lower or "university" in msg_lower or "college" in msg_lower:
            entry = {
                "entity": ", ".join(analysis.entities) if analysis.entities else "",
                "timestamp": time.time(),
            }
            self._add_unique_dict(history.education, entry, key="entity")

    def _update_family(
        self,
        history: PersonalHistory,
        analysis: ConversationAnalysis,
    ) -> None:
        msg_lower = analysis.user_message.lower() if analysis.user_message else ""

        if "family" in msg_lower or "parent" in msg_lower or "child" in msg_lower or "sibling" in msg_lower:
            for entity in analysis.entities:
                entry = {"name": entity, "timestamp": time.time()}
                self._add_unique_dict(history.family, entry, key="name")

    def _update_pets(
        self,
        history: PersonalHistory,
        analysis: ConversationAnalysis,
    ) -> None:
        msg_lower = analysis.user_message.lower() if analysis.user_message else ""

        if "pet" in msg_lower or "dog" in msg_lower or "cat" in msg_lower:
            for entity in analysis.entities:
                entry = {"name": entity, "timestamp": time.time()}
                self._add_unique_dict(history.pets, entry, key="name")

    def _update_hobbies(
        self,
        history: PersonalHistory,
        analysis: ConversationAnalysis,
    ) -> None:
        for kw in analysis.timeline_keywords:
            if kw in ("hobby", "learn", "study", "code", "paint", "draw", "write", "read"):
                if kw not in history.hobbies:
                    history.hobbies.append(kw)

    def _update_health_preferences(
        self,
        history: PersonalHistory,
        analysis: ConversationAnalysis,
    ) -> None:
        msg_lower = analysis.user_message.lower() if analysis.user_message else ""

        if "diet" in msg_lower or "allerg" in msg_lower or "exercise" in msg_lower or "sleep" in msg_lower:
            for kw in ["diet", "allergy", "exercise", "sleep"]:
                if kw in msg_lower and kw not in history.health_preferences:
                    history.health_preferences.append(kw)

    def _update_routines(
        self,
        history: PersonalHistory,
        analysis: ConversationAnalysis,
    ) -> None:
        msg_lower = analysis.user_message.lower() if analysis.user_message else ""

        routine_keywords = ["morning", "evening", "daily", "weekly", "everyday", "every day"]
        for kw in routine_keywords:
            if kw in msg_lower:
                routine = f"{kw} routine"
                if routine not in history.daily_routines:
                    history.daily_routines.append(routine)

    def _update_goals(
        self,
        history: PersonalHistory,
        analysis: ConversationAnalysis,
    ) -> None:
        for goal in analysis.goals_mentioned:
            entry = {"goal": goal, "timestamp": time.time()}
            self._add_unique_dict(history.goals, entry, key="goal")

    def _update_dreams(
        self,
        history: PersonalHistory,
        analysis: ConversationAnalysis,
    ) -> None:
        for dream in analysis.entities:
            entry = {"dream": dream, "timestamp": time.time()}
            self._add_unique_dict(history.dreams, entry, key="dream")

    def _update_projects(
        self,
        history: PersonalHistory,
        analysis: ConversationAnalysis,
    ) -> None:
        for project in analysis.goals_mentioned:
            entry = {"project": project, "timestamp": time.time()}
            self._add_unique_dict(history.projects, entry, key="project")

    # ----------------------------------------------------------
    # Helpers
    # ----------------------------------------------------------

    def _add_unique(self, lst: List[str], item: str) -> None:
        """Add item to list if not already present."""
        if item not in lst:
            lst.append(item)

    def _add_unique_dict(
        self,
        lst: List[Dict[str, Any]],
        entry: Dict[str, Any],
        key: str = "name",
    ) -> None:
        """Add dict to list if key not already present."""
        if not any(e.get(key) == entry.get(key) for e in lst):
            lst.append(entry)
            if len(lst) > 20:
                lst.pop(0)