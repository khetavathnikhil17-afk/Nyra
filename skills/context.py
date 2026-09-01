"""
Skills Framework — Skill Context.

Provides context information to skills during execution,
wrapping brain pipeline data into a skill-friendly format.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class SkillContext:
    """
    Context provided to skills during execution.

    Wraps brain pipeline data into a format skills can use
    without depending on brain internals.
    """
    user_id: str = ""
    user_message: str = ""
    conversation_history: List[Dict[str, str]] = field(default_factory=list)
    emotional_state: Dict[str, Any] = field(default_factory=dict)
    user_preferences: Dict[str, Any] = field(default_factory=dict)
    memories: List[Dict[str, Any]] = field(default_factory=list)
    tool_outputs: Dict[str, Any] = field(default_factory=dict)
    session_id: str = ""
    timestamp: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "user_id": self.user_id,
            "user_message": self.user_message,
            "conversation_history": self.conversation_history,
            "emotional_state": self.emotional_state,
            "user_preferences": self.user_preferences,
            "memories": self.memories,
            "tool_outputs": self.tool_outputs,
            "session_id": self.session_id,
            "timestamp": self.timestamp,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SkillContext":
        return cls(
            user_id=data.get("user_id", ""),
            user_message=data.get("user_message", ""),
            conversation_history=data.get("conversation_history", []),
            emotional_state=data.get("emotional_state", {}),
            user_preferences=data.get("user_preferences", {}),
            memories=data.get("memories", []),
            tool_outputs=data.get("tool_outputs", {}),
            session_id=data.get("session_id", ""),
            timestamp=data.get("timestamp", 0.0),
        )

    @classmethod
    def from_brain_context(cls, brain_context: Any) -> "SkillContext":
        """
        Build a SkillContext from a brain.interfaces.Context object.

        Uses duck-typing to avoid hard dependency on brain module.
        """
        user_id = getattr(brain_context, "user_id", "")
        user_message = getattr(brain_context, "user_message", "")

        # Extract conversation history
        history = []
        raw_history = getattr(brain_context, "conversation_history", [])
        for turn in raw_history:
            history.append({
                "role": getattr(turn, "role", "unknown"),
                "content": getattr(turn, "content", ""),
            })

        # Extract emotional state
        emotional_state = {}
        raw_emotion = getattr(brain_context, "emotional_state", None)
        if raw_emotion:
            emotional_state = {
                "mood": getattr(raw_emotion, "mood", "neutral"),
                "intensity": getattr(raw_emotion, "intensity", 0.5),
            }

        # Extract user profile
        user_preferences = {}
        raw_profile = getattr(brain_context, "user_profile", None)
        if raw_profile:
            user_preferences = {
                "name": getattr(raw_profile, "name", ""),
                "relationship_days": getattr(raw_profile, "relationship_days", 0),
                "intimacy_level": getattr(raw_profile, "intimacy_level", 0),
            }

        # Extract memories
        memories = []
        raw_memories = getattr(brain_context, "memories", [])
        for mem in raw_memories:
            memories.append({
                "content": getattr(mem, "content", ""),
                "category": getattr(mem, "category", ""),
                "importance": getattr(mem, "importance", 0.0),
            })

        # Extract tool outputs
        tool_outputs = getattr(brain_context, "tool_outputs", {})

        return cls(
            user_id=user_id,
            user_message=user_message,
            conversation_history=history,
            emotional_state=emotional_state,
            user_preferences=user_preferences,
            memories=memories,
            tool_outputs=tool_outputs,
        )
