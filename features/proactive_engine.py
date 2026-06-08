"""
Proactive Engine for Nyra AI Girlfriend.
Handles proactive messages, reminders, and context monitoring.
"""

import asyncio
import logging
import random
from collections import defaultdict
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from core.action_guard import guard_action

logger = logging.getLogger(__name__)


class ContextMonitor:
    """Monitors conversation context for proactive opportunities."""

    def __init__(self):
        self.last_user_message_time: Optional[datetime] = None
        self.last_interaction_type: str = "none"
        self.user_mood: str = "neutral"
        self.topics_discussed: List[str] = []
        self.activity_detected: str = "unknown"
        self.silence_duration: int = 0

    def update(self, message: str, role: str = "user"):
        """Update context with new message."""
        if role == "user":
            self.last_user_message_time = datetime.now()
            self._analyze_message(message)

    def _analyze_message(self, message: str):
        """Analyze message for context clues."""
        message_lower = message.lower()

        # Detect mood
        if any(
            word in message_lower for word in ["happy", "great", "awesome", "excited"]
        ):
            self.user_mood = "happy"
        elif any(
            word in message_lower for word in ["sad", "upset", "depressed", "down"]
        ):
            self.user_mood = "sad"
        elif any(
            word in message_lower
            for word in ["stressed", "anxious", "worried", "overwhelmed"]
        ):
            self.user_mood = "stressed"
        elif any(word in message_lower for word in ["tired", "exhausted", "sleepy"]):
            self.user_mood = "tired"
        elif any(word in message_lower for word in ["angry", "mad", "frustrated"]):
            self.user_mood = "angry"

        # Detect topics
        topic_keywords = {
            "work": ["work", "job", "office", "meeting", "boss", "project"],
            "health": ["health", "sick", "doctor", "exercise", "gym"],
            "family": ["family", "mom", "dad", "brother", "sister", "parents"],
            "relationship": ["love", "relationship", "dating", "together"],
            "hobbies": ["game", "movie", "music", "book", "hobby"],
            "food": ["eat", "food", "hungry", "dinner", "lunch", "breakfast"],
        }

        for topic, keywords in topic_keywords.items():
            if any(kw in message_lower for kw in keywords):
                if topic not in self.topics_discussed:
                    self.topics_discussed.append(topic)

    def get_silence_duration(self) -> int:
        """Get duration of silence in seconds."""
        if self.last_user_message_time is None:
            return 0
        return int((datetime.now() - self.last_user_message_time).total_seconds())

    def should_check_in(self) -> bool:
        """Determine if we should check in with user."""
        silence = self.get_silence_duration()
        # Check in after 10 minutes of silence
        return silence > 600

    def get_context_summary(self) -> Dict[str, Any]:
        """Get summary of current context."""
        return {
            "mood": self.user_mood,
            "topics": self.topics_discussed,
            "silence_seconds": self.get_silence_duration(),
            "activity": self.activity_detected,
        }


class ReminderManager:
    """Manages reminders and scheduled messages."""

    def __init__(self):
        self.reminders: List[Dict[str, Any]] = []
        self.recurring_reminders: List[Dict[str, Any]] = []

    def add_reminder(self, message: str, remind_at: datetime, recurring: bool = False):
        """Add a new reminder."""
        reminder = {
            "id": len(self.reminders) + 1,
            "message": message,
            "remind_at": remind_at,
            "created_at": datetime.now(),
            "triggered": False,
            "recurring": recurring,
        }
        self.reminders.append(reminder)
        logger.info(f"Reminder added: {message} at {remind_at}")
        return reminder["id"]

    def get_pending_reminders(self) -> List[Dict[str, Any]]:
        """Get all pending reminders that should trigger now."""
        now = datetime.now()
        pending = []

        for reminder in self.reminders:
            if not reminder["triggered"] and reminder["remind_at"] <= now:
                pending.append(reminder)
                reminder["triggered"] = True

        return pending

    def remove_reminder(self, reminder_id: int) -> bool:
        """Remove a reminder by ID."""
        for i, reminder in enumerate(self.reminders):
            if reminder["id"] == reminder_id:
                self.reminders.pop(i)
                return True
        return False

    def get_all_reminders(self) -> List[Dict[str, Any]]:
        """Get all active reminders."""
        return [r for r in self.reminders if not r["triggered"]]


class ProactiveEngine:
    """Main proactive engine for generating spontaneous interactions."""

    def __init__(self, memory_manager, user_name: str):
        self.memory_manager = memory_manager
        self.user_name = user_name
        self.context_monitor = ContextMonitor()
        self.reminder_manager = ReminderManager()
        self.last_proactive_time: Optional[datetime] = None
        self.proactive_cooldown = 300  # 5 minutes minimum between proactive messages

        # Import proactive messages
        try:
            from core.prompts import PROACTIVE_MESSAGES

            self.messages = PROACTIVE_MESSAGES
        except ImportError:
            self.messages = self._default_messages()

    def _default_messages(self) -> Dict[str, List[str]]:
        """Default proactive messages if prompts not available."""
        return {
            "check_in": [
                f"Hey {self.user_name}! Just thinking about you! 💕",
                "Miss hearing from you! Everything okay? 🥺",
            ],
            "encouragement": [
                "You're doing amazing! Keep it up! 💪",
                "Just wanted to send some good vibes! 🌟",
            ],
            "care": [
                "Don't forget to stay hydrated! 💧",
                "Time for a break? You've been working hard! ☕",
            ],
        }

    def can_be_proactive(self) -> bool:
        """Check if enough time has passed for proactive message."""
        if self.last_proactive_time is None:
            return True

        elapsed = (datetime.now() - self.last_proactive_time).total_seconds()
        return elapsed >= self.proactive_cooldown

    async def check_for_proactive_moment(self, session) -> Optional[str]:
        """Check if this is a good moment for proactive message."""
        if not self.can_be_proactive():
            return None

        # Determine appropriate message type
        hour = datetime.now().hour
        context = self.context_monitor.get_context_summary()

        message_type = self._determine_message_type(hour, context)

        if message_type:
            message = self._get_random_message(message_type)
            if message:
                # 🏛️ Constitutional Router Integration
                from core.constitutional_router import route_nyra_action
                
                # Wrapped execution through the Router
                result = await route_nyra_action(
                    action_key="proactive_message",
                    context={
                        "type": message_type,
                        "stress_level": 0.3 if message_type == "care" else 0.1
                    }
                )

                if result["status"] in ["blocked", "refused"]:
                    logger.warning(f"Proactive message BLOCKED by Constitution: {message_type}")
                    return None

                self.last_proactive_time = datetime.now()

                try:
                    # Provide LLM with escalation awareness
                    prompt = f"Say this naturally and lovingly: {message}"
                    if result.get("advisory"):
                        prompt += " (ADVISORY: Keep this brief and non-intrusive)"
                        
                    await session.generate_reply(instructions=prompt)
                except Exception as e:
                    logger.error(f"Error sending proactive message: {e}")

                return message

        return None

    def _determine_message_type(self, hour: int, context: Dict) -> Optional[str]:
        """Determine what type of proactive message to send."""
        # Morning messages
        if 6 <= hour < 9:
            return "morning"

        # Night messages
        if 22 <= hour or hour < 2:
            return "night"

        # Check if user seems stressed
        if context.get("mood") == "stressed":
            return "encouragement"

        # If long silence, check in
        if context.get("silence_seconds", 0) > 600:
            return "check_in"

        # Random care message during work hours
        if 9 <= hour < 18:
            if random.random() < 0.3:  # 30% chance
                return "care"

        return None

    def _get_random_message(self, message_type: str) -> Optional[str]:
        """Get a random message of specified type."""
        messages = self.messages.get(message_type, [])
        if messages:
            return random.choice(messages)
        return None

    async def check_pending_reminders(self, session):
        """Check and trigger pending reminders."""
        pending = self.reminder_manager.get_pending_reminders()

        for reminder in pending:
            # 🛡️ Action Guard: Assess reminder risk
            escalation = guard_action(
                action_name=f"Reminder: {reminder['message']}",
                action_tags=["reminder"],
                psychological=20
            )

            if escalation in ["blocked", "refusal"]:
                logger.warning(f"Reminder BLOCKED: {reminder['message']}")
                continue

            try:
                message = f"Hey love! Reminder: {reminder['message']} 💕"
                await session.generate_reply(
                    instructions=f"Deliver this reminder lovingly: {message}"
                )
            except Exception as e:
                logger.error(f"Error delivering reminder: {e}")

    def add_reminder(self, message: str, minutes_from_now: int) -> int:
        """Add a reminder for specified minutes from now."""
        remind_at = datetime.now() + timedelta(minutes=minutes_from_now)
        return self.reminder_manager.add_reminder(message, remind_at)

    def update_context(self, message: str, role: str = "user"):
        """Update context monitor with new message."""
        self.context_monitor.update(message, role)

    def get_mood_response(self, mood: str) -> Optional[Dict[str, Any]]:
        """Get appropriate response for detected mood."""
        try:
            from core.prompts import MOOD_RESPONSES

            return MOOD_RESPONSES.get(mood)
        except ImportError:
            return None
