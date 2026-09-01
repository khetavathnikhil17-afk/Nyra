"""
Personality Engine — Adaptation Module.

Handles gradual adaptation of Nyra's behavior based on
relationship history, user preferences, communication style,
and interaction frequency.

Core identity never drifts — only behavioral expression adapts.
"""

from __future__ import annotations

import logging
import time
from typing import Any, Dict, Optional

from personality.interfaces import AdaptationProfile

logger = logging.getLogger("nyra.personality.adaptation")

# Maximum drift from baseline for any adaptation area
MAX_ADAPTATION_DRIFT = 0.3

# Adaptation cooldown (seconds) — how often adaptation occurs
ADAPTATION_COOLDOWN = 3600  # 1 hour


class AdaptationEngine:
    """
    Manages gradual behavioral adaptation.

    Adapts communication style, humor appropriateness,
    depth preference, emotional openness, topic comfort,
    formality, and pace based on interaction history.

    CRITICAL: Core personality traits are NEVER adapted.
    Only behavioral expression adapts.
    """

    def __init__(self) -> None:
        self._profiles: Dict[str, AdaptationProfile] = {}

    def get_profile(self, user_id: str) -> AdaptationProfile:
        """Get or create adaptation profile for a user."""
        if user_id not in self._profiles:
            self._profiles[user_id] = AdaptationProfile(user_id=user_id)
        return self._profiles[user_id]

    async def record_interaction(
        self,
        user_id: str,
        user_message: str,
        context: Optional[Dict[str, Any]] = None,
    ) -> AdaptationProfile:
        """
        Record an interaction and update adaptation profile.

        This is called after each exchange to gradually
        adjust behavioral parameters.
        """
        profile = self.get_profile(user_id)
        ctx = context or {}
        now = time.time()

        # Cooldown check
        if now - profile.last_adaptation < ADAPTATION_COOLDOWN:
            profile.total_interactions += 1
            return profile

        rate = profile.adaptation_rate
        lower = user_message.lower()

        # Adapt communication style
        style_delta = self._compute_style_delta(lower, ctx)
        for key, delta in style_delta.items():
            current = profile.style_offsets.get(key, 0.0)
            new_val = max(-MAX_ADAPTATION_DRIFT,
                          min(MAX_ADAPTATION_DRIFT, current + delta * rate))
            profile.style_offsets[key] = new_val

        # Adapt humor appropriateness
        humor_delta = self._compute_humor_delta(lower, ctx)
        profile.humor_adjustment = max(
            -MAX_ADAPTATION_DRIFT,
            min(MAX_ADAPTATION_DRIFT,
                profile.humor_adjustment + humor_delta * rate),
        )

        # Adapt depth preference
        depth_delta = self._compute_depth_delta(lower, ctx)
        profile.depth_adjustment = max(
            -MAX_ADAPTATION_DRIFT,
            min(MAX_ADAPTATION_DRIFT,
                profile.depth_adjustment + depth_delta * rate),
        )

        # Adapt formality
        formality_delta = self._compute_formality_delta(lower, ctx)
        profile.formality_adjustment = max(
            -MAX_ADAPTATION_DRIFT,
            min(MAX_ADAPTATION_DRIFT,
                profile.formality_adjustment + formality_delta * rate),
        )

        # Adapt pace
        pace_delta = self._compute_pace_delta(lower, ctx)
        profile.pace_adjustment = max(
            -MAX_ADAPTATION_DRIFT,
            min(MAX_ADAPTATION_DRIFT,
                profile.pace_adjustment + pace_delta * rate),
        )

        profile.total_interactions += 1
        profile.last_adaptation = now

        # Increase adaptation rate slowly (cap at 0.1)
        profile.adaptation_rate = min(0.1, rate + 0.001)

        return profile

    def get_style_offsets(self, user_id: str) -> Dict[str, float]:
        """Get accumulated style offsets for a user."""
        profile = self.get_profile(user_id)
        offsets = dict(profile.style_offsets)
        offsets["formality"] = profile.formality_adjustment
        offsets["pace"] = profile.pace_adjustment
        offsets["depth"] = profile.depth_adjustment
        return offsets

    def get_humor_adjustment(self, user_id: str) -> float:
        """Get humor adjustment for a user."""
        return self.get_profile(user_id).humor_adjustment

    # ----------------------------------------------------------
    # Delta computation
    # ----------------------------------------------------------

    def _compute_style_delta(
        self,
        lower: str,
        ctx: Dict[str, Any],
    ) -> Dict[str, float]:
        """Compute style adaptation delta."""
        deltas: Dict[str, float] = {}

        # User's message length signals preferred response length
        word_count = len(lower.split())
        if word_count > 30:
            deltas["length"] = 0.05  # User writes long → adapt longer
        elif word_count < 5:
            deltas["length"] = -0.05  # User writes short → adapt shorter

        # Formality signals
        formal_indicators = {"please", "thank you", "would you", "could you",
                             "i would like", "i appreciate"}
        informal_indicators = {"hey", "lol", "haha", "gonna", "wanna",
                               "bruh", "ngl", "fr"}
        if any(w in lower for w in formal_indicators):
            deltas["formality"] = 0.05
        if any(w in lower for w in informal_indicators):
            deltas["formality"] = -0.05

        return deltas

    def _compute_humor_delta(
        self,
        lower: str,
        ctx: Dict[str, Any],
    ) -> float:
        """Compute humor adaptation delta."""
        # User sends jokes/humor → increase humor
        humor_signals = {"lol", "haha", "lmao", "😂", "🤣", "funny",
                         "joke", "hilarious"}
        if any(w in lower for w in humor_signals):
            return 0.1

        # User is serious → decrease humor
        serious_signals = {"serious", "important", "need help", "crisis",
                           "emergency", "please help"}
        if any(w in lower for w in serious_signals):
            return -0.1

        return 0.0

    def _compute_depth_delta(
        self,
        lower: str,
        ctx: Dict[str, Any],
    ) -> float:
        """Compute depth preference delta."""
        # User asks deep questions → increase depth
        deep_signals = {"why", "how does", "explain", "meaning",
                        "purpose", "philosophy", "think about"}
        if any(w in lower for w in deep_signals):
            return 0.08

        # User is casual → decrease depth
        casual_signals = {"idk", "whatever", "sure", "ok", "k",
                          "nm", "hbu"}
        if any(w in lower for w in casual_signals):
            return -0.05

        return 0.0

    def _compute_formality_delta(
        self,
        lower: str,
        ctx: Dict[str, Any],
    ) -> float:
        """Compute formality adaptation delta."""
        # Already handled in style delta
        return 0.0

    def _compute_pace_delta(
        self,
        lower: str,
        ctx: Dict[str, Any],
    ) -> float:
        """Compute pace adaptation delta."""
        # User sends rapid messages → adapt faster pace
        if ctx.get("time_between_messages", 10) < 2:
            return 0.05

        # User takes time → adapt slower pace
        if ctx.get("time_between_messages", 10) > 30:
            return -0.05

        return 0.0

    # ----------------------------------------------------------
    # Serialization
    # ----------------------------------------------------------

    def to_dict(self, user_id: str) -> Dict[str, Any]:
        """Serialize adaptation profile."""
        return self.get_profile(user_id).to_dict()

    def from_dict(self, data: Dict[str, Any]) -> None:
        """Deserialize adaptation profile."""
        profile = AdaptationProfile.from_dict(data)
        if profile.user_id:
            self._profiles[profile.user_id] = profile
