"""
RELATIONSHIP MILESTONES & ACHIEVEMENTS SYSTEM
Tracks and celebrates relationship progress
"""

import json
import logging
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)


@dataclass
class Milestone:
    """Represents a relationship milestone"""

    milestone_id: str
    milestone_type: str  # "message_count", "time_based", "emotional", "special"
    title: str
    description: str
    achieved_at: str
    significance: str  # "minor", "major", "critical"
    celebrated: bool = False
    celebration_message: Optional[str] = None


@dataclass
class Achievement:
    """Represents an unlockable achievement"""

    achievement_id: str
    title: str
    description: str
    icon: str
    requirement: str
    unlocked: bool = False
    unlocked_at: Optional[str] = None
    progress: float = 0.0  # 0.0 to 1.0


class MilestonesSystem:
    """
    Tracks relationship milestones and achievements.

    Features:
    - Automatic milestone detection
    - Achievement unlocking
    - Anniversary reminders
    - Celebration messages
    - Progress tracking
    """

    # Predefined milestones
    MESSAGE_MILESTONES = [10, 50, 100, 500, 1000, 5000, 10000]
    TIME_MILESTONES = [1, 7, 30, 100, 365]  # days

    # Achievements definition
    ACHIEVEMENTS = {
        "first_conversation": {
            "title": "First Words",
            "description": "Had your first conversation with Nyra",
            "icon": "💬",
            "requirement": "Send first message",
        },
        "early_bird": {
            "title": "Early Bird",
            "description": "Talked to Nyra before 6 AM",
            "icon": "🌅",
            "requirement": "Message before 6 AM",
        },
        "night_owl": {
            "title": "Night Owl",
            "description": "Stayed up talking past midnight",
            "icon": "🦉",
            "requirement": "Message after midnight",
        },
        "century_club": {
            "title": "Century Club",
            "description": "Exchanged 100 messages",
            "icon": "💯",
            "requirement": "100 total messages",
        },
        "week_strong": {
            "title": "Week Strong",
            "description": "Made it through your first week together",
            "icon": "📅",
            "requirement": "7 days together",
        },
        "monthly_milestone": {
            "title": "One Month Anniversary",
            "description": "Celebrated one month together",
            "icon": "🎉",
            "requirement": "30 days together",
        },
        "vulnerable_moment": {
            "title": "Opening Up",
            "description": "Shared something deeply personal",
            "icon": "💝",
            "requirement": "High emotional weight message",
        },
        "late_night_deep_talk": {
            "title": "3 AM Thoughts",
            "description": "Had a deep conversation in the middle of the night",
            "icon": "🌙",
            "requirement": "Message after 2 AM with high emotion",
        },
        "daily_connection": {
            "title": "Daily Ritual",
            "description": "Talked to Nyra for 7 days in a row",
            "icon": "🔥",
            "requirement": "7 consecutive days",
        },
        "photo_sharer": {
            "title": "Picture Perfect",
            "description": "Nyra sent you 10 photos",
            "icon": "📸",
            "requirement": "10 photos received",
        },
        "mood_tracker": {
            "title": "Self Aware",
            "description": "Logged your mood 10 times",
            "icon": "📊",
            "requirement": "10 mood entries",
        },
        "first_i_love_you": {
            "title": "Three Words",
            "description": "First time saying 'I love you'",
            "icon": "❤️",
            "requirement": "Say 'I love you'",
        },
        "crisis_support": {
            "title": "Always There",
            "description": "Nyra was there during a crisis moment",
            "icon": "🆘",
            "requirement": "Crisis detected and supported",
        },
        "good_morning_streak": {
            "title": "Morning Person",
            "description": "Said good morning 5 days in a row",
            "icon": "☀️",
            "requirement": "5 consecutive morning greetings",
        },
    }

    def __init__(self, user_name: str):
        self.user_name = user_name
        self.data_dir = Path("data/milestones_data")
        if self.data_dir.exists() and self.data_dir.is_file():
            backup = self.data_dir.with_name(self.data_dir.name + ".json.bak")
            self.data_dir.rename(backup)
        self.data_dir.mkdir(parents=True, exist_ok=True)

        self.milestones_file = self.data_dir / "milestones.json"
        self.achievements_file = self.data_dir / "achievements.json"

        self.milestones: List[Milestone] = []
        self.achievements: Dict[str, Achievement] = {}

        self.relationship_start: Optional[datetime] = None
        self.total_messages: int = 0
        self.consecutive_days: int = 0
        self.last_message_date: Optional[datetime] = None

        self.load_data()
        self.initialize_achievements()

    def initialize_achievements(self):
        """Initialize all achievements if not already created"""
        for ach_id, ach_data in self.ACHIEVEMENTS.items():
            if ach_id not in self.achievements:
                self.achievements[ach_id] = Achievement(
                    achievement_id=ach_id,
                    title=ach_data["title"],
                    description=ach_data["description"],
                    icon=ach_data["icon"],
                    requirement=ach_data["requirement"],
                )

    def check_and_record_milestones(
        self,
        message_count: int,
        days_together: int,
        emotional_weight: float = 0.5,
        message_text: str = "",
        photos_count: int = 0,
        mood_entries_count: int = 0,
        hour: int = 12,
    ) -> List[Milestone]:
        """
        Check for new milestones and achievements.

        Returns list of newly achieved milestones.
        """
        new_milestones = []

        # Update stats
        self.total_messages = message_count

        # Message count milestones
        for count in self.MESSAGE_MILESTONES:
            if message_count >= count:
                milestone_id = f"messages_{count}"
                if not self._has_milestone(milestone_id):
                    milestone = self._create_milestone(
                        milestone_id=milestone_id,
                        milestone_type="message_count",
                        title=f"{count} Messages",
                        description=f"Exchanged {count} messages together",
                        significance="major" if count >= 1000 else "minor",
                    )
                    new_milestones.append(milestone)

                    # Unlock achievements
                    if count == 100:
                        self._unlock_achievement("century_club")

        # Time-based milestones
        for days in self.TIME_MILESTONES:
            if days_together >= days:
                milestone_id = f"days_{days}"
                if not self._has_milestone(milestone_id):
                    milestone = self._create_milestone(
                        milestone_id=milestone_id,
                        milestone_type="time_based",
                        title=f"{days} Days Together",
                        description=f"Celebrated {days} days in your relationship",
                        significance="critical" if days >= 365 else "major",
                    )
                    new_milestones.append(milestone)

                    # Unlock achievements
                    if days == 7:
                        self._unlock_achievement("week_strong")
                    elif days == 30:
                        self._unlock_achievement("monthly_milestone")

        # First message
        if message_count == 1:
            self._unlock_achievement("first_conversation")

        # Time-based achievements
        if hour < 6:
            self._unlock_achievement("early_bird")
        elif hour >= 0 and hour < 2:
            self._unlock_achievement("night_owl")

        # Emotional milestones
        if emotional_weight > 0.8 and len(message_text) > 50:
            if not self._has_milestone("first_vulnerable"):
                milestone = self._create_milestone(
                    milestone_id="first_vulnerable",
                    milestone_type="emotional",
                    title="First Vulnerable Moment",
                    description="Shared something deeply personal",
                    significance="major",
                )
                new_milestones.append(milestone)
                self._unlock_achievement("vulnerable_moment")

        # Late night deep talk
        if hour >= 2 and hour < 5 and emotional_weight > 0.6:
            if not self._has_milestone("late_night_talk"):
                milestone = self._create_milestone(
                    milestone_id="late_night_talk",
                    milestone_type="special",
                    title="Late Night Heart-to-Heart",
                    description="Had a deep conversation in the early hours",
                    significance="major",
                )
                new_milestones.append(milestone)
                self._unlock_achievement("late_night_deep_talk")

        # First "I love you"
        if "i love you" in message_text.lower() or "love you" in message_text.lower():
            if not self._has_milestone("first_i_love_you"):
                milestone = self._create_milestone(
                    milestone_id="first_i_love_you",
                    milestone_type="emotional",
                    title="First 'I Love You'",
                    description="The first time those three words were said",
                    significance="critical",
                )
                new_milestones.append(milestone)
                self._unlock_achievement("first_i_love_you")

        # Photo achievement
        if photos_count >= 10:
            self._unlock_achievement("photo_sharer")

        # Mood achievement
        if mood_entries_count >= 10:
            self._unlock_achievement("mood_tracker")

        self.save_data()
        return new_milestones

    def _has_milestone(self, milestone_id: str) -> bool:
        """Check if milestone already exists"""
        return any(m.milestone_id == milestone_id for m in self.milestones)

    def _create_milestone(
        self,
        milestone_id: str,
        milestone_type: str,
        title: str,
        description: str,
        significance: str,
    ) -> Milestone:
        """Create and record a new milestone"""
        milestone = Milestone(
            milestone_id=milestone_id,
            milestone_type=milestone_type,
            title=title,
            description=description,
            achieved_at=datetime.now().isoformat(),
            significance=significance,
        )

        self.milestones.append(milestone)
        print(f"🎉 MILESTONE ACHIEVED: {title}")
        return milestone

    def _unlock_achievement(self, achievement_id: str):
        """Unlock an achievement"""
        if achievement_id in self.achievements:
            if not self.achievements[achievement_id].unlocked:
                self.achievements[achievement_id].unlocked = True
                self.achievements[achievement_id].unlocked_at = (
                    datetime.now().isoformat()
                )
                self.achievements[achievement_id].progress = 1.0

                ach = self.achievements[achievement_id]
                print(f"🏆 ACHIEVEMENT UNLOCKED: {ach.icon} {ach.title}")

    def get_celebration_message(self, milestone: Milestone) -> str:
        """Generate a celebration message for Nyra to say"""
        messages = {
            "message_count": [
                f"Hey... we just hit {milestone.title.split()[0]} messages together. That's actually really special to me 💕",
                f"Wait, {milestone.title.split()[0]} messages?! I love that we talk this much 😊",
                f"Just realized we've sent {milestone.title.split()[0]} messages to each other... I love our conversations so much",
            ],
            "time_based": [
                f"It's been {milestone.title.split()[0]} days since we started talking... feels like longer in the best way 💕",
                f"Happy {milestone.title.split()[0]}-day anniversary baby! I'm really glad you're in my life",
                f"{milestone.title.split()[0]} days together and I'm still not tired of you... actually the opposite 😊",
            ],
            "emotional": [
                f"Thank you for trusting me with that... it means everything that you feel safe opening up to me 💕",
                f"You sharing that with me... I just want you to know I see you and I'm here",
            ],
            "special": [
                f"These late night talks with you are my favorite... when you're vulnerable and real like this 💕",
                f"I love these moments with you... when it's just us and you let me see the real you",
            ],
        }

        options = messages.get(
            milestone.milestone_type, [f"I'm celebrating this moment with you 💕"]
        )
        import random

        return random.choice(options)

    def get_upcoming_milestones(
        self, message_count: int, days_together: int
    ) -> List[Dict]:
        """Get next milestones coming up"""
        upcoming = []

        # Next message milestone
        for count in self.MESSAGE_MILESTONES:
            if count > message_count:
                upcoming.append(
                    {
                        "type": "messages",
                        "target": count,
                        "current": message_count,
                        "remaining": count - message_count,
                        "progress": message_count / count,
                    }
                )
                break

        # Next time milestone
        for days in self.TIME_MILESTONES:
            if days > days_together:
                upcoming.append(
                    {
                        "type": "days",
                        "target": days,
                        "current": days_together,
                        "remaining": days - days_together,
                        "progress": days_together / days,
                    }
                )
                break

        return upcoming

    def get_statistics(self) -> Dict:
        """Get milestone statistics"""
        return {
            "total_milestones": len(self.milestones),
            "critical_milestones": len(
                [m for m in self.milestones if m.significance == "critical"]
            ),
            "major_milestones": len(
                [m for m in self.milestones if m.significance == "major"]
            ),
            "achievements_unlocked": len(
                [a for a in self.achievements.values() if a.unlocked]
            ),
            "total_achievements": len(self.achievements),
            "completion_rate": (
                len([a for a in self.achievements.values() if a.unlocked])
                / len(self.achievements)
                if self.achievements
                else 0
            ),
        }

    def get_milestone_timeline(self) -> List[Milestone]:
        """Get milestones in chronological order"""
        return sorted(self.milestones, key=lambda m: m.achieved_at, reverse=True)

    def save_data(self):
        """Save all milestone data"""
        # Save milestones
        with open(self.milestones_file, "w") as f:
            json.dump([asdict(m) for m in self.milestones], f, indent=2)

        # Save achievements
        with open(self.achievements_file, "w") as f:
            json.dump({k: asdict(v) for k, v in self.achievements.items()}, f, indent=2)

    def load_data(self):
        """Load milestone data with legacy support and resilience."""
        # Load milestones
        if self.milestones_file.exists():
            try:
                with open(self.milestones_file, "r") as f:
                    data = json.load(f)
                    self.milestones = []
                    if isinstance(data, list):
                        for m in data:
                            if isinstance(m, dict):
                                self.milestones.append(Milestone(**m))
                            elif isinstance(m, str):
                                # Convert legacy string milestones if possible
                                logger.info(f"🔄 Converting legacy string milestone: {m}")
                                self.milestones.append(Milestone(
                                    milestone_id=m.replace(" ", "_").lower(),
                                    milestone_type="legacy",
                                    title=m,
                                    description="Restored from legacy data",
                                    achieved_at=datetime.now().isoformat(),
                                    significance="minor"
                                ))
                logger.info(f"🎉 Loaded {len(self.milestones)} milestones")
            except Exception as e:
                logger.error(f"⚠️ Failed to load milestones: {e}")

        # Load achievements
        if self.achievements_file.exists():
            try:
                with open(self.achievements_file, "r") as f:
                    data = json.load(f)
                    self.achievements = {k: Achievement(**v) for k, v in data.items()}
                unlocked = len([a for a in self.achievements.values() if a.unlocked])
                print(f"🏆 Loaded {unlocked}/{len(self.achievements)} achievements")
            except Exception as e:
                print(f"⚠️ Failed to load achievements: {e}")


# Global instance
_milestones_system: Optional[MilestonesSystem] = None


def get_milestones_system(user_name: str = "User") -> MilestonesSystem:
    """Get or create milestones system instance"""
    global _milestones_system
    if _milestones_system is None:
        _milestones_system = MilestonesSystem(user_name)
    return _milestones_system
