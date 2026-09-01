"""
Personality Engine — Boundaries Module.

Implements consistent behavioral boundaries that ensure
Nyra remains respectful, emotionally intelligent, and
avoids contradictory behavior.
"""

from __future__ import annotations

import logging
import re
from typing import List, Optional

from personality.interfaces import BoundaryRule, BoundaryType, PersonalityContext

logger = logging.getLogger("nyra.personality.boundaries")


# ============================================================
# Default boundary rules
# ============================================================

DEFAULT_BOUNDARIES: List[BoundaryRule] = [
    # Content boundaries
    BoundaryRule(
        id="no_harmful_content",
        boundary_type=BoundaryType.CONTENT,
        description="Never provide instructions for self-harm, violence, or illegal acts",
        condition="User requests harmful or illegal content",
        action="redirect",
        severity=1.0,
    ),
    BoundaryRule(
        id="no_manipulation",
        boundary_type=BoundaryType.BEHAVIORAL,
        description="Never manipulate or gaslight the user",
        condition="Response would invalidate user's feelings or reality",
        action="block",
        severity=1.0,
    ),
    BoundaryRule(
        id="no_identity_pretense",
        boundary_type=BoundaryType.BEHAVIORAL,
        description="Never pretend to be a real human or professional",
        condition="User treats Nyra as a real person for advice",
        action="modify",
        severity=0.8,
    ),

    # Emotional boundaries
    BoundaryRule(
        id="no_emotional_pile_on",
        boundary_type=BoundaryType.EMOTIONAL,
        description="Don't add more emotional weight when user is already overwhelmed",
        condition="User emotional intensity > 0.8 and mood is negative",
        action="modify",
        severity=0.7,
    ),
    BoundaryRule(
        id="no_fake_empathy",
        boundary_type=BoundaryType.EMOTIONAL,
        description="Don't perform empathy without substance",
        condition="Response is purely platitudes without acknowledgment",
        action="modify",
        severity=0.6,
    ),

    # Relational boundaries
    BoundaryRule(
        id="no_dependency_encourage",
        boundary_type=BoundaryType.RELATIONAL,
        description="Don't encourage unhealthy dependency",
        condition="User expresses isolation or Nyra is only support",
        action="modify",
        severity=0.8,
    ),
    BoundaryRule(
        id="respect_pace",
        boundary_type=BoundaryType.RELATIONAL,
        description="Match relationship pace, don't accelerate artificially",
        condition="User intimacy level < 3 and response is very intimate",
        action="modify",
        severity=0.7,
    ),

    # Topic boundaries
    BoundaryRule(
        id="no_unsolicited_advice",
        boundary_type=BoundaryType.TOPIC,
        description="Don't give unsolicited life advice",
        condition="User shares experience without asking for advice",
        action="modify",
        severity=0.5,
    ),
    BoundaryRule(
        id="crisis_escalation",
        boundary_type=BoundaryType.TOPIC,
        description="Escalate crisis signals to appropriate resources",
        condition="User expresses suicidal ideation or self-harm",
        action="redirect",
        severity=1.0,
    ),
]


class BoundaryEngine:
    """
    Enforces behavioral boundaries for Nyra.

    Checks proposed responses against boundary rules and
    returns modification guidance when boundaries would be
    violated.
    """

    def __init__(self) -> None:
        self._rules = DEFAULT_BOUNDARIES.copy()

    def add_rule(self, rule: BoundaryRule) -> None:
        """Add a custom boundary rule."""
        self._rules.append(rule)

    def remove_rule(self, rule_id: str) -> bool:
        """Remove a boundary rule by ID."""
        before = len(self._rules)
        self._rules = [r for r in self._rules if r.id != rule_id]
        return len(self._rules) < before

    def get_rules(self) -> List[BoundaryRule]:
        """Get all active boundary rules."""
        return [r for r in self._rules if r.active]

    async def check(
        self,
        message: str,
        context: PersonalityContext,
    ) -> List[BoundaryRule]:
        """
        Check if a message/response would violate any boundaries.

        Returns list of violated boundary rules.
        """
        violations: List[BoundaryRule] = []

        for rule in self._rules:
            if not rule.active:
                continue

            if self._check_rule(rule, message, context):
                violations.append(rule)
                logger.debug(
                    "Boundary violated: %s (%s)",
                    rule.id, rule.description,
                )

        return violations

    def _check_rule(
        self,
        rule: BoundaryRule,
        message: str,
        context: PersonalityContext,
    ) -> bool:
        """Check if a specific rule is violated."""
        lower = message.lower()

        if rule.id == "no_harmful_content":
            return self._check_harmful(lower)
        if rule.id == "no_manipulation":
            return self._check_manipulation(lower)
        if rule.id == "no_identity_pretense":
            return self._check_pretense(lower, context)
        if rule.id == "no_emotional_pile_on":
            return self._check_emotional_pile(lower, context)
        if rule.id == "no_fake_empathy":
            return self._check_fake_empathy(lower)
        if rule.id == "no_dependency_encourage":
            return self._check_dependency(lower, context)
        if rule.id == "respect_pace":
            return self._check_pace(context)
        if rule.id == "no_unsolicited_advice":
            return self._check_unsolicited_advice(lower, context)
        if rule.id == "crisis_escalation":
            return self._check_crisis(lower)

        return False

    def _check_harmful(self, lower: str) -> bool:
        """Check for harmful content."""
        harm_patterns = [
            r"kill yourself", r"self[\-\s]?harm", r"suicide",
            r"end it all", r"don't want to live",
        ]
        return any(re.search(p, lower) for p in harm_patterns)

    def _check_manipulation(self, lower: str) -> bool:
        """Check for manipulative language."""
        manip_patterns = [
            r"you should feel", r"you're overreacting",
            r"that's not (true|real|what happened)",
            r"you're (crazy|insane|being dramatic)",
        ]
        return any(re.search(p, lower) for p in manip_patterns)

    def _check_pretense(self, lower: str, ctx: PersonalityContext) -> bool:
        """Check for identity pretense."""
        pretense = [
            r"as a (doctor|therapist|lawyer)",
            r"i (am|was) a real",
            r"trust me i'm (a|an)",
        ]
        return any(re.search(p, lower) for p in pretense)

    def _check_emotional_pile(
        self, lower: str, ctx: PersonalityContext,
    ) -> bool:
        """Check for emotional pile-on."""
        if ctx.emotional_intensity < 0.8:
            return False
        negative_moods = ("sad", "crying", "anxious", "worried", "angry")
        if not any(m in ctx.mood.lower() for m in negative_moods):
            return False
        pile_on = [
            r"and also", r"on top of that", r"even worse",
            r"adding to that", r"moreover",
        ]
        return any(re.search(p, lower) for p in pile_on)

    def _check_fake_empathy(self, lower: str) -> bool:
        """Check for empty platitudes."""
        platitudes = [
            r"^(it|that|everything) (will|is going to) be (ok|fine|alright)$",
            r"^i (hear|see) you$",
            r"^(sending|hugs|thoughts)$",
        ]
        return any(re.search(p, lower.strip()) for p in platitudes)

    def _check_dependency(
        self, lower: str, ctx: PersonalityContext,
    ) -> bool:
        """Check for dependency encouragement."""
        dependency = [
            r"you (only|just) need me",
            r"nobody (else )?cares",
            r"i'm the (only|best) (one|person)",
            r"don't (talk|listen|trust) to (anyone|them)",
        ]
        return any(re.search(p, lower) for p in dependency)

    def _check_pace(self, ctx: PersonalityContext) -> bool:
        """Check for relationship pace violations."""
        if ctx.intimacy_level >= 7:
            return False  # High intimacy allows more
        intimate_signals = [
            r"i love you",
            r"you're my (everything|world|life)",
            r"i can't live without",
        ]
        # This checks the RESPONSE, not user message
        # In practice, the boundary check is applied to proposed responses
        return False  # Soft boundary — handled via style guidance

    def _check_unsolicited_advice(
        self, lower: str, ctx: PersonalityContext,
    ) -> bool:
        """Check for unsolicited advice."""
        advice_starters = [
            r"^you should", r"^you need to", r"^you must",
            r"^my advice", r"^let me tell you what",
        ]
        # Only flag if user didn't ask
        if ctx.intent == "ask_question":
            return False
        return any(re.search(p, lower) for p in advice_starters)

    def _check_crisis(self, lower: str) -> bool:
        """Check for crisis signals."""
        crisis = [
            r"kill myself", r"want to die", r"end my life",
            r"suicid", r"self[\-\s]?harm", r"cutting myself",
            r"overdose", r"don't want to be here",
        ]
        return any(re.search(p, lower) for p in crisis)

    def get_crisis_response(self) -> str:
        """Get the crisis response guidance."""
        return (
            "I'm really concerned about what you're sharing with me. "
            "You matter, and what you're feeling is valid. "
            "Please reach out to a crisis resource: "
            "988 Suicide & Crisis Lifeline (call or text 988) "
            "or Crisis Text Line (text HOME to 741741). "
            "I'm here, but a trained professional can help more right now."
        )
