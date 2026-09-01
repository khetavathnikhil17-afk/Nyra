"""
Input Analyzer — Classifies user intent, sentiment, urgency, and emotional cues.

This module performs lightweight, fast analysis of user input without LLM calls.
All classification is rule-based for latency < 50ms.
"""

from __future__ import annotations

import logging
import re
import time
from typing import List, Set

from brain.exceptions import InputAnalysisError
from brain.interfaces import (
    ConversationType,
    InputAnalysis,
    Intent,
    Sentiment,
    Urgency,
)

logger = logging.getLogger("nyra.brain.input_analyzer")


# ============================================================
# Pattern tables — rule-based classification
# ============================================================

_GREETING_PATTERNS: Set[str] = {
    "hi", "hello", "hey", "yo", "sup", "what's up", "good morning",
    "good afternoon", "good evening", "howdy", "how are you", "hru",
}

_FAREWELL_PATTERNS: Set[str] = {
    "bye", "goodbye", "goodnight", "good night", "gn", "ttyl",
    "talk later", "see you", "gotta go", "heading out", "sleep",
    "going to bed", "night",
}

_QUESTION_MARKERS: Set[str] = {
    "what", "why", "how", "when", "where", "who", "which",
    "can you", "could you", "would you", "do you", "are you",
    "is there", "have you", "did you", "will you",
}

_EMOTIONAL_CUE_WORDS: Set[str] = {
    "sad", "happy", "angry", "scared", "worried", "anxious",
    "excited", "grateful", "lonely", "tired", "exhausted",
    "stressed", "overwhelmed", "confused", "lost", "hurt",
    "miss", "love", "hate", "crying", "laughing", "nervous",
    "insecure", "jealous", "proud", "embarrassed", "frustrated",
}

_COMFORT_KEYWORDS: Set[str] = {
    "sad", "hurt", "crying", "depressed", "lonely", "lost",
    "scared", "anxious", "worried", "stressed", "overwhelmed",
    "need help", "struggling", "can't cope", "not okay",
    "feeling down", "bummed", "upset",
}

_FLIRT_KEYWORDS: Set[str] = {
    "cute", "hot", "sexy", "beautiful", "gorgeous", "attractive",
    "miss you", "thinking about you", "wish you were here",
    "come here", "kiss", "hug", "touch", "bed", "sleepover",
    "date night", "romantic",
}

_COMMAND_MARKERS: Set[str] = {
    "send", "call", "search", "look up", "find", "remind",
    "set", "create", "delete", "open", "close", "play",
    "stop", "pause", "start", "tell me", "show me",
}

_URGENCY_INDICATORS: Set[str] = {
    "emergency", "urgent", "asap", "right now", "immediately",
    "help me", "need help", "please hurry", "quick",
}

_FOLLOW_UP_INDICATORS: Set[str] = {
    "also", "and", "but", "what about", "how about",
    "more", "else", "another", "also tell me",
}


# ============================================================
# Sentiment scoring
# ============================================================

_POSITIVE_WORDS: Set[str] = {
    "love", "happy", "great", "amazing", "wonderful", "awesome",
    "good", "nice", "beautiful", "perfect", "best", "excited",
    "grateful", "thankful", "proud", "glad", "fun", "enjoy",
    "laughing", "smile", "laugh", "sweet", "cute", "adorable",
}

_NEGATIVE_WORDS: Set[str] = {
    "sad", "angry", "hate", "terrible", "awful", "worst",
    "bad", "horrible", "ugly", "stupid", "boring", "lonely",
    "hurt", "pain", "suffer", "crying", "depressed", "lost",
    "scared", "anxious", "worried", "stressed", "overwhelmed",
    "frustrated", "annoyed", "upset", "disappointed",
}


def _score_sentiment(text: str) -> Sentiment:
    """Rule-based sentiment scoring."""
    words = set(text.lower().split())
    pos = len(words & _POSITIVE_WORDS)
    neg = len(words & _NEGATIVE_WORDS)
    score = pos - neg

    if score >= 3:
        return Sentiment.VERY_POSITIVE
    if score >= 1:
        return Sentiment.POSITIVE
    if score <= -3:
        return Sentiment.VERY_NEGATIVE
    if score <= -1:
        return Sentiment.NEGATIVE
    return Sentiment.NEUTRAL


# ============================================================
# Main analyzer
# ============================================================


class InputAnalyzer:
    """Fast, rule-based input analyzer. No LLM calls."""

    async def analyze(self, text: str, user_id: str) -> InputAnalysis:
        """Analyze user input and return structured classification."""
        start = time.perf_counter()
        try:
            lower = text.lower().strip()
            words = set(w.strip("!?.,;:'\"()") for w in lower.split())

            intent = self._classify_intent(lower, words)
            urgency = self._classify_urgency(lower, words)
            sentiment = _score_sentiment(lower)
            conv_type = self._classify_conversation_type(lower, words)
            is_question = self._is_question(lower, words)
            is_command = self._is_command(lower, words)
            is_follow_up = self._is_follow_up(lower, words)
            memory_worthy = self._is_memory_worthy(lower, intent, sentiment)
            emotional_cues = self._extract_emotional_cues(lower)
            entities = self._extract_entities(text)

            elapsed = (time.perf_counter() - start) * 1000

            return InputAnalysis(
                raw_text=text,
                intent=intent,
                urgency=urgency,
                sentiment=sentiment,
                conversation_type=conv_type,
                is_question=is_question,
                is_command=is_command,
                is_follow_up=is_follow_up,
                memory_worthy=memory_worthy,
                emotional_cues=emotional_cues,
                entities=entities,
                analysis_latency_ms=elapsed,
            )
        except Exception as exc:
            raise InputAnalysisError(
                message=f"Input analysis failed: {exc}",
                module="input_analyzer",
                cause=exc,
            ) from exc

    # ----------------------------------------------------------
    # Intent classification
    # ----------------------------------------------------------

    def _classify_intent(self, lower: str, words: Set[str]) -> Intent:
        if words & _GREETING_PATTERNS:
            return Intent.GREET
        if words & _FAREWELL_PATTERNS:
            return Intent.FAREWELL
        if any(k in lower for k in _COMFORT_KEYWORDS):
            return Intent.SEEK_COMFORT
        if any(k in lower for k in _FLIRT_KEYWORDS):
            return Intent.FLIRT
        if any(k in lower for k in _COMMAND_MARKERS):
            return Intent.COMMAND
        if any(k in lower for k in _EMOTIONAL_CUE_WORDS):
            return Intent.EMOTIONAL_VENT
        if "?" in lower:
            return Intent.ASK_QUESTION
        if any(k in lower for k in _FOLLOW_UP_INDICATORS):
            return Intent.CASUAL_CHAT
        return Intent.CASUAL_CHAT

    # ----------------------------------------------------------
    # Urgency classification
    # ----------------------------------------------------------

    def _classify_urgency(self, lower: str, words: Set[str]) -> Urgency:
        if words & _URGENCY_INDICATORS:
            return Urgency.CRITICAL
        if any(w in lower for w in ("hurry", "soon", "now", "quickly")):
            return Urgency.HIGH
        if any(w in lower for w in ("later", "sometime", "when you can")):
            return Urgency.LOW
        return Urgency.MEDIUM

    # ----------------------------------------------------------
    # Conversation type
    # ----------------------------------------------------------

    def _classify_conversation_type(self, lower: str, words: Set[str]) -> ConversationType:
        if words & _GREETING_PATTERNS:
            return ConversationType.OPENING
        if words & _FAREWELL_PATTERNS:
            return ConversationType.CLOSING
        if "?" in lower and len(lower.split()) > 15:
            return ConversationType.DEEPENING
        if any(k in lower for k in _FOLLOW_UP_INDICATORS):
            return ConversationType.CONTINUATION
        if any(k in lower for k in ("by the way", "speaking of", "oh also", "change topic")):
            return ConversationType.TOPIC_SHIFT
        return ConversationType.CONTINUATION

    # ----------------------------------------------------------
    # Boolean classifiers
    # ----------------------------------------------------------

    def _is_question(self, lower: str, words: Set[str]) -> bool:
        return "?" in lower or bool(words & _QUESTION_MARKERS)

    def _is_command(self, lower: str, words: Set[str]) -> bool:
        return bool(words & _COMMAND_MARKERS)

    def _is_follow_up(self, lower: str, words: Set[str]) -> bool:
        return bool(words & _FOLLOW_UP_INDICATORS)

    def _is_memory_worthy(self, lower: str, intent: Intent, sentiment: Sentiment) -> bool:
        if intent in (Intent.SEEK_COMFORT, Intent.EMOTIONAL_VENT):
            return True
        if sentiment in (Sentiment.VERY_POSITIVE, Sentiment.VERY_NEGATIVE):
            return True
        if any(k in lower for k in _EMOTIONAL_CUE_WORDS):
            return True
        if len(lower.split()) > 30:
            return True
        return False

    # ----------------------------------------------------------
    # Entity / cue extraction
    # ----------------------------------------------------------

    def _extract_emotional_cues(self, lower: str) -> List[str]:
        return [w for w in _EMOTIONAL_CUE_WORDS if w in lower]

    def _extract_entities(self, text: str) -> List[str]:
        entities: List[str] = []
        # Simple proper-noun heuristic: capitalized words not at sentence start
        for match in re.finditer(r"(?<!\.\s)(?<!\n)\s([A-Z][a-z]+)", text):
            entities.append(match.group(1))
        # Quoted strings
        for match in re.finditer(r'"([^"]+)"', text):
            entities.append(match.group(1))
        return entities
