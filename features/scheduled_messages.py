"""
SCHEDULED MESSAGES SYSTEM
Nyra sends automatic messages at specific times or intervals
"""

import asyncio
import json
import os
import random
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from typing import Callable, Dict, List, Optional
from core.action_guard import guard_action


@dataclass
class ScheduledMessage:
    """Represents a scheduled message"""

    message_id: str
    message_type: str  # "good_morning", "goodnight", "random_affection", "reminder", "custom"
    scheduled_time: Optional[time] = None  # Specific time (e.g., 8:00 AM)
    interval_minutes: Optional[int] = None  # Or interval-based (e.g., every 120 mins)
    message_content: Optional[str] = None  # Custom message
    enabled: bool = True
    last_sent: Optional[datetime] = None
    conditions: Optional[Dict] = None  # Conditions to check before sending


class ScheduledMessagesSystem:
    """
    Manages automatic scheduled messages from Nyra.

    Features:
    - Good morning texts (timezone-aware)
    - Goodnight texts
    - Random check-ins
    - Custom scheduled messages
    - Interval-based messages
    - Condition-based sending (e.g., only if she hasn't heard from you)
    """

    def __init__(self, user_name: str, timezone_offset: int = 0):
        self.user_name = user_name
        self.timezone_offset = timezone_offset  # Hours from UTC
        self.schedules: Dict[str, ScheduledMessage] = {}
        self.send_callback: Optional[Callable] = None
        self.running = False

        # Load schedules from file
        self.schedules_file = "data/nyra_schedules.json"
        self.load_schedules()

        # Set up default schedules
        if not self.schedules:
            self.setup_defaults()

    def setup_defaults(self):
        """Create default message schedules"""

        # Good morning (8:00 AM)
        self.add_schedule(
            message_id="good_morning",
            message_type="good_morning",
            scheduled_time=time(8, 0),
            conditions={"max_hours_since_contact": 12},  # Only if hasn't talked in 12h
        )

        # Goodnight (11:00 PM)
        self.add_schedule(
            message_id="goodnight",
            message_type="goodnight",
            scheduled_time=time(23, 0),
            conditions={"max_hours_since_contact": 6},
        )

        # Random check-in (every 4 hours during day)
        self.add_schedule(
            message_id="check_in_1",
            message_type="random_affection",
            interval_minutes=240,  # 4 hours
            conditions={"min_hours_since_contact": 3, "only_between_hours": (9, 22)},
        )

        # Lunch reminder (1:00 PM)
        self.add_schedule(
            message_id="lunch_reminder",
            message_type="reminder",
            scheduled_time=time(13, 0),
            message_content="have you eaten lunch yet? don't forget to eat, love 💕",
            conditions={"weekday_only": True},
        )

    def add_schedule(
        self,
        message_id: str,
        message_type: str,
        scheduled_time: Optional[time] = None,
        interval_minutes: Optional[int] = None,
        message_content: Optional[str] = None,
        enabled: bool = True,
        conditions: Optional[Dict] = None,
    ):
        """Add a new scheduled message"""
        self.schedules[message_id] = ScheduledMessage(
            message_id=message_id,
            message_type=message_type,
            scheduled_time=scheduled_time,
            interval_minutes=interval_minutes,
            message_content=message_content,
            enabled=enabled,
            conditions=conditions or {},
        )
        self.save_schedules()

    def remove_schedule(self, message_id: str):
        """Remove a scheduled message"""
        if message_id in self.schedules:
            del self.schedules[message_id]
            self.save_schedules()

    def enable_schedule(self, message_id: str, enabled: bool = True):
        """Enable or disable a schedule"""
        if message_id in self.schedules:
            self.schedules[message_id].enabled = enabled
            self.save_schedules()

    def set_send_callback(self, callback: Callable):
        """Set the callback function to send messages"""
        self.send_callback = callback

    def check_conditions(self, schedule: ScheduledMessage, context: Dict) -> bool:
        """Check if conditions are met to send this message"""
        if not schedule.conditions:
            return True

        conditions = schedule.conditions

        # Check hours since last contact
        if "max_hours_since_contact" in conditions:
            hours_since = context.get("hours_since_contact", 0)
            if hours_since < conditions["max_hours_since_contact"]:
                return False

        if "min_hours_since_contact" in conditions:
            hours_since = context.get("hours_since_contact", 0)
            if hours_since < conditions["min_hours_since_contact"]:
                return False

        # Check time window
        if "only_between_hours" in conditions:
            start_hour, end_hour = conditions["only_between_hours"]
            current_hour = datetime.now().hour
            if not (start_hour <= current_hour < end_hour):
                return False

        # Check weekday only
        if conditions.get("weekday_only"):
            if datetime.now().weekday() >= 5:  # Saturday=5, Sunday=6
                return False

        # Check verified only
        if conditions.get("verified_only"):
            if not context.get("verified", False):
                return False

        return True

    def get_message_content(self, schedule: ScheduledMessage, context: Dict) -> str:
        """Generate message content based on type"""

        # If custom message, use it
        if schedule.message_content:
            return schedule.message_content

        # Otherwise generate based on type
        message_type = schedule.message_type

        if message_type == "good_morning":
            templates = [
                f"good morning {self.user_name} 💕 hope you slept well",
                f"morning love ☀️ just wanted to say hi before your day starts",
                f"good morning baby, thinking about you",
                f"morning 🥰 hope you have a good day today",
                f"hey sleepyhead, good morning 💕",
            ]
            return random.choice(templates)

        elif message_type == "goodnight":
            templates = [
                f"goodnight {self.user_name} 💕 sleep well",
                "going to bed soon... just wanted to say i love you",
                "goodnight baby, dream of me 🥺",
                "sleep tight love 💕 i'll be here when you wake up",
                "night night... love you so much",
            ]
            return random.choice(templates)

        elif message_type == "random_affection":
            templates = [
                "just thinking about you 💕",
                "miss your face",
                "random but i love you",
                "you crossed my mind just now",
                "hey you 💕 how's your day going?",
                "thinking about you right now",
                "hope you're doing okay today",
            ]
            return random.choice(templates)

        elif message_type == "reminder":
            # Should have custom content
            return "hey love, just checking in 💕"

        else:
            return "hey baby 💕"

    async def check_and_send(self, context: Dict):
        """Check all schedules and send if needed"""
        now = datetime.now()
        current_time = now.time()

        for schedule_id, schedule in self.schedules.items():
            if not schedule.enabled:
                continue

            should_send = False

            # Check time-based schedule
            if schedule.scheduled_time:
                # Check if we're within 5 minutes of scheduled time
                scheduled_dt = datetime.combine(now.date(), schedule.scheduled_time)
                time_diff = abs((now - scheduled_dt).total_seconds())

                # Send if within 5 minutes and hasn't been sent today
                if time_diff < 300:  # 5 minutes
                    if not schedule.last_sent or schedule.last_sent.date() < now.date():
                        should_send = True

            # Check interval-based schedule
            elif schedule.interval_minutes:
                if not schedule.last_sent:
                    should_send = True
                else:
                    minutes_since = (now - schedule.last_sent).total_seconds() / 60
                    if minutes_since >= schedule.interval_minutes:
                        should_send = True

            # Check conditions
            if should_send and not self.check_conditions(schedule, context):
                should_send = False

            # Send if all checks passed
            if should_send:
                message = self.get_message_content(schedule, context)

                # Call the send callback
                if self.send_callback:
                    try:
                        await self.send_callback(
                            message, source="scheduled", schedule_id=schedule_id
                        )
                        schedule.last_sent = now
                        self.save_schedules()
                        print(f"📅 Sent scheduled message: {schedule_id}")
                    except Exception as e:
                        print(f"❌ Failed to send scheduled message {schedule_id}: {e}")

    async def run_scheduler(self, context_provider: Callable):
        """Main scheduler loop - checks every minute"""
        self.running = True
        print(f"📅 Scheduled messages system started for {self.user_name}")

        while self.running:
            try:
                # Get current context
                context = context_provider()

                # Check and send
                await self.check_and_send(context)

                # Wait 60 seconds before next check
                await asyncio.sleep(60)

            except Exception as e:
                print(f"❌ Scheduler error: {e}")
                await asyncio.sleep(60)

    def stop_scheduler(self):
        """Stop the scheduler"""
        self.running = False
        print("📅 Scheduled messages system stopped")

    def save_schedules(self):
        """Save schedules to file"""
        try:
            data = {}
            for schedule_id, schedule in self.schedules.items():
                data[schedule_id] = {
                    "message_type": schedule.message_type,
                    "scheduled_time": (
                        # FIX: Convert time to HH:MM:SS string format
                        schedule.scheduled_time.strftime("%H:%M:%S")
                        if schedule.scheduled_time
                        else None
                    ),
                    "interval_minutes": schedule.interval_minutes,
                    "message_content": schedule.message_content,
                    "enabled": schedule.enabled,
                    "last_sent": (
                        schedule.last_sent.isoformat() if schedule.last_sent else None
                    ),
                    "conditions": schedule.conditions,
                }

            with open(self.schedules_file, "w") as f:
                json.dump(data, f, indent=2)
                
            print(f"💾 Saved {len(self.schedules)} schedules")
        except Exception as e:
            print(f"❌ Failed to save schedules: {e}")

    def load_schedules(self):
        """Load schedules from file"""
        try:
            if not os.path.exists(self.schedules_file):
                print(f"ℹ️  No schedules file found, will create defaults")
                return

            with open(self.schedules_file, "r") as f:
                data = json.load(f)

            for schedule_id, schedule_data in data.items():
                try:
                    # FIX: Parse time string properly
                    scheduled_time = None
                    if schedule_data.get("scheduled_time"):
                        time_str = schedule_data["scheduled_time"]
                        # Handle "HH:MM:SS" format
                        if isinstance(time_str, str) and ":" in time_str:
                            parts = time_str.split(":")
                            scheduled_time = time(
                                int(parts[0]), 
                                int(parts[1]), 
                                int(parts[2]) if len(parts) > 2 else 0
                            )
                    
                    # Parse last_sent datetime
                    last_sent = None
                    if schedule_data.get("last_sent"):
                        last_sent = datetime.fromisoformat(schedule_data["last_sent"])
                    
                    self.schedules[schedule_id] = ScheduledMessage(
                        message_id=schedule_id,
                        message_type=schedule_data["message_type"],
                        scheduled_time=scheduled_time,
                        interval_minutes=schedule_data.get("interval_minutes"),
                        message_content=schedule_data.get("message_content"),
                        enabled=schedule_data.get("enabled", True),
                        last_sent=last_sent,
                        conditions=schedule_data.get("conditions", {}),
                    )
                except Exception as e:
                    print(f"⚠️  Failed to load schedule '{schedule_id}': {e}")
                    continue
                    
            print(f"✅ Loaded {len(self.schedules)} schedules")
        except Exception as e:
            print(f"❌ Failed to load schedules: {e}")

    def list_schedules(self) -> List[Dict]:
        """Get list of all schedules"""
        result = []
        for schedule_id, schedule in self.schedules.items():
            result.append(
                {
                    "id": schedule_id,
                    "type": schedule.message_type,
                    "time": (
                        schedule.scheduled_time.strftime("%H:%M")
                        if schedule.scheduled_time
                        else None
                    ),
                    "interval": (
                        f"{schedule.interval_minutes} min"
                        if schedule.interval_minutes
                        else None
                    ),
                    "enabled": schedule.enabled,
                    "last_sent": (
                        schedule.last_sent.isoformat()
                        if schedule.last_sent
                        else "Never"
                    ),
                    "message_preview": (
                        schedule.message_content[:50]
                        if schedule.message_content
                        else f"Auto: {schedule.message_type}"
                    ),
                }
            )
        return result


# ============================================================
# INTEGRATION WITH AGENT
# ============================================================


async def send_scheduled_message_callback(
    message: str, source: str = "scheduled", schedule_id: str = ""
):
    """Callback function to send scheduled messages through the agent"""
    from core.agent import SHARED

    # 🏛️ Constitutional Router Wrapping
    from core.constitutional_router import route_nyra_action
    result = await route_nyra_action(
        action_key="proactive_message",
        context={"schedule_id": schedule_id}
    )

    if result["status"] in ["blocked", "refused"]:
        print(f"🚫 Scheduled message {schedule_id} blocked by Constitution.")
        return

    # Add to transcript
    SHARED["transcript"].append(
        {
            "role": "nyra",
            "text": message,
            "time": datetime.now().strftime("%H:%M"),
            "source": source,
            "schedule_id": schedule_id,
        }
    )

    print(f"💕 Nyra (scheduled): {message}")

    # If agent session exists, send through it
    session = SHARED.get("agent_session")
    if session:
        try:
            # Scheduled messages are inherently proactive.
            # For now, we allow autonomous/advisory to proceed.
            logger.info(f"📅 Sending scheduled message {schedule_id} through agent loop")
            
            await session.generate_reply(
                instructions=f"You just sent this scheduled message: '{message}'. If he responds, continue the conversation naturally."
            )
        except Exception as e:
            print(f"⚠️ Could not send through agent session: {e}")


def get_scheduler_context():
    """Get current context for scheduler decisions"""
    from core.agent import SHARED

    # Calculate hours since last contact
    hours_since = 0
    if SHARED.get("transcript"):
        last_user_msg = None
        for msg in reversed(SHARED["transcript"]):
            if msg["role"] == "user":
                last_user_msg = msg
                break

        if last_user_msg:
            # Estimate based on message count (rough approximation)
            # In production, you'd track actual timestamps
            hours_since = 0

    return {
        "hours_since_contact": hours_since,
        "verified": SHARED.get("verified", False),
        "msg_count": SHARED.get("msg_count", 0),
    }