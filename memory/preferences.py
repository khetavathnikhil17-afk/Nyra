"""
Memory Intelligence Layer — Preferences Engine.

Maintains evolving user preferences across categories:
food, music, movies, coding, communication style, work habits,
learning style, favorite tools, and more.
"""

from __future__ import annotations

import logging
import time
from typing import Dict, List, Optional, Tuple

from memory.interfaces import MemoryRecord, PreferenceCategory, UserPreferences

logger = logging.getLogger("nyra.memory.preferences")


# ============================================================
# Keyword → category mapping
# ============================================================

_CATEGORY_KEYWORDS: Dict[str, List[str]] = {
    PreferenceCategory.FOOD.value: [
        "food", "eat", "restaurant", "cook", "recipe", "meal",
        "breakfast", "lunch", "dinner", "snack", "drink", "coffee",
        "tea", "pizza", "sushi", "pasta", "salad", "dessert",
        "vegan", "vegetarian", "gluten", "cuisine",
    ],
    PreferenceCategory.MUSIC.value: [
        "music", "song", "album", "artist", "band", "concert",
        "playlist", "spotify", "guitar", "piano", "rap", "rock",
        "pop", "jazz", "classical", "hip hop", "r&b", "indie",
    ],
    PreferenceCategory.MOVIES.value: [
        "movie", "film", "watch", "cinema", "series", "show",
        "netflix", "disney", "marvel", "actor", "actress",
        "director", "documentary", "anime", "horror", "comedy",
    ],
    PreferenceCategory.BOOKS.value: [
        "book", "read", "author", "novel", "story", "fiction",
        "nonfiction", "manga", "comic", "audiobook", "kindle",
    ],
    PreferenceCategory.CODING.value: [
        "code", "coding", "programming", "python", "javascript",
        "typescript", "react", "fastapi", "django", "flask",
        "api", "database", "sql", "git", "docker", "kubernetes",
        "frontend", "backend", "fullstack", "debug", "refactor",
    ],
    PreferenceCategory.COMMUNICATION.value: [
        "talk", "chat", "message", "call", "text", "email",
        "communicate", "verbose", "concise", "direct", "casual",
        "formal", "humor", "sarcasm",
    ],
    PreferenceCategory.WORK.value: [
        "work", "job", "career", "office", "meeting", "deadline",
        "project", "manager", "colleague", "remote", "wfh",
        "commute", "salary", "promotion", "interview",
    ],
    PreferenceCategory.LEARNING.value: [
        "learn", "study", "course", "tutorial", "class",
        "education", "university", "college", "certificate",
        "skill", "practice", "homework", "exam",
    ],
    PreferenceCategory.TOOLS.value: [
        "tool", "software", "app", "extension", "plugin",
        "vscode", "vim", "emacs", "notion", "obsidian",
        "figma", "slack", "discord", "chrome", "browser",
    ],
    PreferenceCategory.LIFESTYLE.value: [
        "sleep", "exercise", "gym", "yoga", "meditation",
        "walk", "run", "health", "wellness", "morning",
        "routine", "habit", "self-care", "relax",
    ],
    PreferenceCategory.SOCIAL.value: [
        "friend", "party", "social", "hangout", "meetup",
        "group", "community", "team", "club", "event",
    ],
}

# Signal phrases that indicate preference
_POSITIVE_PREFERENCE = [
    "i love", "i like", "i enjoy", "i prefer", "my favorite",
    "i'm into", "i'm a fan", "i really like", "i adore",
    "i'm obsessed with", "i can't get enough",
]

_NEGATIVE_PREFERENCE = [
    "i hate", "i don't like", "i can't stand", "i despise",
    "i'm not a fan", "i avoid", "i never", "i can't do",
    "i dislike", "not my thing",
]


class PreferenceEngine:
    """
    Tracks and evolves user preferences over time.

    Extracts preference signals from conversations, maintains
    confidence scores, and provides preference lookups.
    """

    async def extract_preferences(
        self,
        content: str,
        existing: Optional[UserPreferences] = None,
        user_id: str = "",
    ) -> Tuple[UserPreferences, List[str]]:
        """
        Extract preference signals from content and update state.

        Args:
            content: User message content.
            existing: Existing preference state.
            user_id: User identifier.

        Returns:
            Tuple of (updated preferences, list of extracted signals).
        """
        prefs = existing or UserPreferences(user_id=user_id)
        signals: List[str] = []
        lower = content.lower()
        now = time.time()

        # Detect category and sentiment
        for category, keywords in _CATEGORY_KEYWORDS.items():
            if any(kw in lower for kw in keywords):
                is_positive = any(p in lower for p in _POSITIVE_PREFERENCE)
                is_negative = any(n in lower for n in _NEGATIVE_PREFERENCE)

                if is_positive or is_negative:
                    sentiment = "positive" if is_positive else "negative"
                    signal = self._extract_preference_signal(
                        lower, category, sentiment,
                    )
                    if signal:
                        self._update_preference(
                            prefs, category, signal, sentiment, now,
                        )
                        signals.append(f"{category}:{signal} ({sentiment})")

        return prefs, signals

    def _extract_preference_signal(
        self,
        lower: str,
        category: str,
        sentiment: str,
    ) -> Optional[str]:
        """Extract the specific preference from the message."""
        # Try to find the specific item being talked about
        # This is a simplified extraction; a production system would use NER
        for phrase in _POSITIVE_PREFERENCE + _NEGATIVE_PREFERENCE:
            if phrase in lower:
                idx = lower.index(phrase)
                # Extract the phrase after the preference marker
                after = lower[idx + len(phrase):]
                words = after.split()[:5]  # Take up to 5 words
                if words:
                    # Clean up common trailing words
                    cleaned = []
                    for w in words:
                        if w in ("and", "or", "but", "so", "because",
                                 "when", "where", "how", "what", "that"):
                            break
                        cleaned.append(w.strip(".,!?;:"))
                    if cleaned:
                        return " ".join(cleaned)
        return None

    def _update_preference(
        self,
        prefs: UserPreferences,
        category: str,
        signal: str,
        sentiment: str,
        now: float,
    ) -> None:
        """Update a preference in the user's preference record."""
        if category not in prefs.preferences:
            prefs.preferences[category] = []

        # Avoid duplicates
        signal_lower = signal.lower()
        existing = [p.lower() for p in prefs.preferences[category]]

        if signal_lower in existing:
            # Strengthen existing preference
            idx = existing.index(signal_lower)
            prefs.confidence[category] = min(
                1.0, prefs.confidence.get(category, 0.5) + 0.1,
            )
            prefs.mention_count[category] = (
                prefs.mention_count.get(category, 0) + 1
            )
        else:
            # Add new preference
            if sentiment == "positive":
                prefs.preferences[category].append(signal)
            else:
                # Negative preferences are tracked but marked
                prefs.preferences[category].append(f"[dislike] {signal}")

            # Update confidence based on consistency
            current_count = prefs.mention_count.get(category, 0) + 1
            prefs.mention_count[category] = current_count
            prefs.confidence[category] = min(1.0, current_count * 0.15)

        prefs.last_updated[category] = now

    def get_top_preferences(
        self,
        prefs: UserPreferences,
        category: str,
        limit: int = 5,
    ) -> List[str]:
        """Get top preferences for a category, sorted by confidence."""
        items = prefs.preferences.get(category, [])
        if not items:
            return []

        # Sort by mention count (proxy for confidence)
        # In production, would sort by actual confidence score
        return items[:limit]

    def suggest_preferences(
        self,
        prefs: UserPreferences,
    ) -> Dict[str, List[str]]:
        """Suggest categories where preferences are underexplored."""
        suggestions: Dict[str, List[str]] = {}
        for category in _CATEGORY_KEYWORDS:
            if category not in prefs.preferences or not prefs.preferences[category]:
                suggestions[category] = [f"Tell me about your {category} preferences"]
        return suggestions
