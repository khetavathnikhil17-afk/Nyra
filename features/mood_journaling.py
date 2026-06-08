"""
MOOD JOURNALING SYSTEM
Tracks user's emotional patterns and mental health over time
"""

import json
import os
import statistics
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Tuple


@dataclass
class MoodEntry:
    """Represents a single mood entry"""

    entry_id: str
    timestamp: str
    mood_score: float  # -1.0 (very negative) to 1.0 (very positive)
    mood_label: str  # happy, sad, anxious, excited, etc.
    intensity: float  # 0.0 to 1.0
    triggers: List[str]  # What caused this mood
    context: Optional[str]  # User's description
    detected_from: str  # "message", "explicit", "tone"
    message_sample: Optional[str]  # Sample of what they said


@dataclass
class MoodPattern:
    """Represents a detected mood pattern"""

    pattern_type: str  # "time_based", "trigger_based", "cyclical"
    description: str
    confidence: float  # 0.0 to 1.0
    evidence: List[str]
    suggestion: Optional[str]


class MoodJournalingSystem:
    """
    Tracks and analyzes user's emotional patterns.

    Features:
    - Automatic mood detection from messages
    - Manual mood logging
    - Trend analysis
    - Pattern recognition
    - Trigger identification
    - Mental health insights
    """

    # Mood keywords for detection
    MOOD_KEYWORDS = {
        "happy": {
            "score": 0.7,
            "keywords": [
                "happy",
                "great",
                "amazing",
                "awesome",
                "excited",
                "love",
                "perfect",
                "wonderful",
                "fantastic",
                "excellent",
            ],
        },
        "content": {
            "score": 0.5,
            "keywords": [
                "good",
                "fine",
                "okay",
                "alright",
                "nice",
                "pleasant",
                "comfortable",
                "satisfied",
            ],
        },
        "excited": {
            "score": 0.8,
            "keywords": [
                "excited",
                "pumped",
                "can't wait",
                "amazing",
                "incredible",
                "awesome",
            ],
        },
        "calm": {
            "score": 0.3,
            "keywords": ["calm", "peaceful", "relaxed", "chill", "tranquil", "serene"],
        },
        "sad": {
            "score": -0.6,
            "keywords": [
                "sad",
                "down",
                "depressed",
                "unhappy",
                "miserable",
                "crying",
                "tears",
                "heartbroken",
            ],
        },
        "anxious": {
            "score": -0.5,
            "keywords": [
                "anxious",
                "worried",
                "nervous",
                "stressed",
                "anxiety",
                "panic",
                "afraid",
                "scared",
            ],
        },
        "angry": {
            "score": -0.7,
            "keywords": [
                "angry",
                "mad",
                "furious",
                "pissed",
                "irritated",
                "annoyed",
                "frustrated",
            ],
        },
        "tired": {
            "score": -0.3,
            "keywords": [
                "tired",
                "exhausted",
                "drained",
                "sleepy",
                "fatigued",
                "worn out",
            ],
        },
        "lonely": {
            "score": -0.6,
            "keywords": [
                "lonely",
                "alone",
                "isolated",
                "abandoned",
                "empty",
                "miss you",
            ],
        },
        "confused": {
            "score": -0.2,
            "keywords": [
                "confused",
                "lost",
                "uncertain",
                "don't know",
                "unclear",
                "puzzled",
            ],
        },
        "grateful": {
            "score": 0.6,
            "keywords": [
                "grateful",
                "thankful",
                "appreciate",
                "blessed",
                "lucky",
                "fortunate",
            ],
        },
        "hopeful": {
            "score": 0.5,
            "keywords": [
                "hopeful",
                "optimistic",
                "looking forward",
                "hope",
                "positive",
            ],
        },
    }

    def __init__(self, user_name: str, journal_dir: str = "data/mood_journal"):
        self.user_name = user_name
        self.journal_dir = Path(journal_dir)
        if self.journal_dir.exists() and self.journal_dir.is_file():
            # Emergency: Back up the file and remove it so a directory can be created
            backup = self.journal_dir.with_suffix(".json.bak")
            self.journal_dir.rename(backup)
            
        self.journal_dir.mkdir(parents=True, exist_ok=True)

        self.entries_file = self.journal_dir / "mood_entries.json"
        self.patterns_file = self.journal_dir / "mood_patterns.json"

        self.entries: List[MoodEntry] = []
        self.patterns: List[MoodPattern] = []

        self.load_entries()

    def detect_mood_from_text(self, text: str) -> Tuple[str, float, float]:
        """
        Detect mood from text message.

        Returns:
            (mood_label, mood_score, intensity)
        """
        text_lower = text.lower()

        # Count keyword matches for each mood
        mood_scores = {}
        for mood, data in self.MOOD_KEYWORDS.items():
            matches = sum(1 for keyword in data["keywords"] if keyword in text_lower)
            if matches > 0:
                mood_scores[mood] = (data["score"], matches)

        if not mood_scores:
            return "neutral", 0.0, 0.3

        # Get dominant mood
        dominant_mood = max(mood_scores.items(), key=lambda x: x[1][1])
        mood_label = dominant_mood[0]
        mood_score = dominant_mood[1][0]
        intensity = min(
            1.0, dominant_mood[1][1] * 0.3
        )  # More matches = higher intensity

        return mood_label, mood_score, intensity

    def log_mood(
        self,
        mood_score: Optional[float] = None,
        mood_label: Optional[str] = None,
        intensity: float = 0.5,
        triggers: Optional[List[str]] = None,
        context: Optional[str] = None,
        detected_from: str = "explicit",
        message_sample: Optional[str] = None,
        auto_detect_text: Optional[str] = None,
    ) -> str:
        """
        Log a mood entry.

        Args:
            mood_score: -1.0 to 1.0 (optional if auto_detect_text provided)
            mood_label: happy, sad, etc. (optional if auto_detect_text provided)
            intensity: 0.0 to 1.0
            triggers: List of what caused the mood
            context: User's description
            detected_from: "message", "explicit", "tone"
            message_sample: Sample of user's message
            auto_detect_text: Text to auto-detect mood from

        Returns:
            entry_id
        """
        timestamp = datetime.now().isoformat()

        # Auto-detect mood if text provided
        if auto_detect_text and (mood_score is None or mood_label is None):
            detected_label, detected_score, detected_intensity = (
                self.detect_mood_from_text(auto_detect_text)
            )
            if mood_label is None:
                mood_label = detected_label
            if mood_score is None:
                mood_score = detected_score
            if intensity == 0.5:  # Default not changed
                intensity = detected_intensity
            if message_sample is None:
                message_sample = auto_detect_text[:100]

        # Defaults
        if mood_score is None:
            mood_score = 0.0
        if mood_label is None:
            mood_label = "neutral"

        entry_id = f"mood_{datetime.now().strftime('%Y%m%d%H%M%S')}"

        entry = MoodEntry(
            entry_id=entry_id,
            timestamp=timestamp,
            mood_score=mood_score,
            mood_label=mood_label,
            intensity=intensity,
            triggers=triggers or [],
            context=context,
            detected_from=detected_from,
            message_sample=message_sample,
        )

        self.entries.append(entry)
        self.save_entries()

        print(
            f"📝 Mood logged: {mood_label} ({mood_score:+.2f}, intensity {intensity:.2f})"
        )
        return entry_id

    def get_mood_trend(self, days: int = 7) -> Dict:
        """Get mood trend over last N days"""
        cutoff = datetime.now() - timedelta(days=days)

        recent_entries = [
            e for e in self.entries if datetime.fromisoformat(e.timestamp) >= cutoff
        ]

        if not recent_entries:
            return {
                "average_score": 0.0,
                "trend": "no_data",
                "dominant_mood": "unknown",
                "mood_distribution": {},
            }

        scores = [e.mood_score for e in recent_entries]
        moods = [e.mood_label for e in recent_entries]

        avg_score = statistics.mean(scores)

        # Determine trend
        if len(scores) > 1:
            first_half_avg = statistics.mean(scores[: len(scores) // 2])
            second_half_avg = statistics.mean(scores[len(scores) // 2 :])

            if second_half_avg > first_half_avg + 0.2:
                trend = "improving"
            elif second_half_avg < first_half_avg - 0.2:
                trend = "declining"
            else:
                trend = "stable"
        else:
            trend = "insufficient_data"

        mood_counts = Counter(moods)

        return {
            "average_score": round(avg_score, 2),
            "trend": trend,
            "dominant_mood": (
                mood_counts.most_common(1)[0][0] if mood_counts else "unknown"
            ),
            "mood_distribution": dict(mood_counts),
            "entries_count": len(recent_entries),
        }

    def detect_patterns(self) -> List[MoodPattern]:
        """Detect patterns in mood data"""
        patterns = []

        if len(self.entries) < 7:
            return patterns

        # Pattern 1: Time-based patterns (e.g., sad on Mondays)
        day_moods = defaultdict(list)
        for entry in self.entries[-30:]:  # Last 30 entries
            dt = datetime.fromisoformat(entry.timestamp)
            day_name = dt.strftime("%A")
            day_moods[day_name].append(entry.mood_score)

        for day, scores in day_moods.items():
            if len(scores) >= 3:
                avg_score = statistics.mean(scores)
                if avg_score < -0.4:
                    patterns.append(
                        MoodPattern(
                            pattern_type="time_based",
                            description=f"You tend to feel down on {day}s",
                            confidence=min(1.0, len(scores) / 5),
                            evidence=[f"Average mood on {day}s: {avg_score:.2f}"],
                            suggestion=f"Consider planning something uplifting for {day}s",
                        )
                    )
                elif avg_score > 0.4:
                    patterns.append(
                        MoodPattern(
                            pattern_type="time_based",
                            description=f"You tend to feel good on {day}s",
                            confidence=min(1.0, len(scores) / 5),
                            evidence=[f"Average mood on {day}s: {avg_score:.2f}"],
                            suggestion=None,
                        )
                    )

        # Pattern 2: Trigger-based patterns
        trigger_moods = defaultdict(list)
        for entry in self.entries[-50:]:
            for trigger in entry.triggers:
                trigger_moods[trigger].append(entry.mood_score)

        for trigger, scores in trigger_moods.items():
            if len(scores) >= 3:
                avg_score = statistics.mean(scores)
                if avg_score < -0.4:
                    patterns.append(
                        MoodPattern(
                            pattern_type="trigger_based",
                            description=f"'{trigger}' tends to bring your mood down",
                            confidence=min(1.0, len(scores) / 5),
                            evidence=[
                                f"Average mood after '{trigger}': {avg_score:.2f}"
                            ],
                            suggestion=f"Consider strategies to cope with {trigger}",
                        )
                    )

        # Pattern 3: Cyclical patterns (weekly cycles)
        if len(self.entries) >= 14:
            recent_scores = [e.mood_score for e in self.entries[-14:]]
            week1_avg = statistics.mean(recent_scores[:7])
            week2_avg = statistics.mean(recent_scores[7:])

            if abs(week1_avg - week2_avg) > 0.5:
                patterns.append(
                    MoodPattern(
                        pattern_type="cyclical",
                        description="Your mood shows weekly fluctuation",
                        confidence=0.6,
                        evidence=[f"Week 1: {week1_avg:.2f}, Week 2: {week2_avg:.2f}"],
                        suggestion="Track what differs between good and bad weeks",
                    )
                )

        self.patterns = patterns
        self.save_patterns()

        return patterns

    def get_mood_report(self, days: int = 7) -> str:
        """Generate a mood report"""
        trend = self.get_mood_trend(days)
        patterns = self.detect_patterns()

        lines = []
        lines.append("=" * 60)
        lines.append(f"MOOD REPORT - Last {days} Days")
        lines.append("=" * 60)
        lines.append("")

        # Overall trend
        lines.append("📊 **Overall Mood:**")

        score = trend["average_score"]
        if score > 0.5:
            mood_desc = "Very Positive 😊"
        elif score > 0.2:
            mood_desc = "Positive 🙂"
        elif score > -0.2:
            mood_desc = "Neutral 😐"
        elif score > -0.5:
            mood_desc = "Negative 😔"
        else:
            mood_desc = "Very Negative 😢"

        lines.append(f"   Score: {score:+.2f} ({mood_desc})")
        lines.append(f"   Trend: {trend['trend'].replace('_', ' ').title()}")
        lines.append(f"   Dominant Mood: {trend['dominant_mood'].title()}")
        lines.append("")

        # Mood distribution
        if trend["mood_distribution"]:
            lines.append("🎭 **Mood Breakdown:**")
            for mood, count in sorted(
                trend["mood_distribution"].items(), key=lambda x: x[1], reverse=True
            ):
                percentage = (count / trend["entries_count"]) * 100
                lines.append(f"   {mood.title()}: {percentage:.0f}% ({count} times)")
            lines.append("")

        # Patterns
        if patterns:
            lines.append("🔍 **Patterns Detected:**")
            for pattern in patterns[:5]:
                confidence_str = f"({pattern.confidence*100:.0f}% confident)"
                lines.append(f"   • {pattern.description} {confidence_str}")
                if pattern.suggestion:
                    lines.append(f"     💡 {pattern.suggestion}")
            lines.append("")

        # Recommendations
        lines.append("💡 **Recommendations:**")
        if score < -0.3:
            lines.append("   • Your mood has been lower than usual")
            lines.append("   • Consider talking to someone about how you're feeling")
            lines.append("   • Prioritize self-care activities")
        elif trend["trend"] == "declining":
            lines.append("   • Your mood has been declining recently")
            lines.append("   • Try to identify what changed")
            lines.append("   • Reach out for support if needed")
        else:
            lines.append("   • Your emotional health looks stable")
            lines.append("   • Keep doing what you're doing")

        lines.append("")
        lines.append("=" * 60)

        return "\n".join(lines)

    def get_triggers_summary(self) -> Dict[str, List[float]]:
        """Get summary of mood triggers"""
        trigger_scores = defaultdict(list)

        for entry in self.entries:
            for trigger in entry.triggers:
                trigger_scores[trigger].append(entry.mood_score)

        # Calculate average for each trigger
        trigger_averages = {
            trigger: statistics.mean(scores)
            for trigger, scores in trigger_scores.items()
            if len(scores) >= 2
        }

        return trigger_averages

    def save_entries(self):
        """Save all mood entries"""
        data = {
            "user_name": self.user_name,
            "last_updated": datetime.now().isoformat(),
            "entries": [asdict(e) for e in self.entries],
        }

        with open(self.entries_file, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    def save_patterns(self):
        """Save detected patterns"""
        data = {
            "user_name": self.user_name,
            "last_updated": datetime.now().isoformat(),
            "patterns": [asdict(p) for p in self.patterns],
        }

        with open(self.patterns_file, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    def load_entries(self):
        """Load mood entries from file"""
        if not self.entries_file.exists():
            return

        try:
            with open(self.entries_file, "r", encoding="utf-8") as f:
                data = json.load(f)

            self.entries = [MoodEntry(**e) for e in data.get("entries", [])]

            print(f"📝 Loaded {len(self.entries)} mood entries")

        except Exception as e:
            print(f"⚠️ Failed to load mood entries: {e}")


# Global instance
_mood_journal: Optional[MoodJournalingSystem] = None


def get_mood_journal(user_name: str = "User") -> MoodJournalingSystem:
    """Get or create mood journal instance"""
    global _mood_journal
    if _mood_journal is None:
        _mood_journal = MoodJournalingSystem(user_name)
    return _mood_journal


def auto_log_mood_from_message(text: str, user_name: str = "User") -> Optional[str]:
    """Auto-detect and log mood from user message"""
    try:
        journal = get_mood_journal(user_name)

        # Only log if message has emotional content
        if len(text.split()) < 3:
            return None

        entry_id = journal.log_mood(auto_detect_text=text, detected_from="message")

        return entry_id

    except Exception as e:
        print(f"⚠️ Failed to auto-log mood: {e}")

    return None
