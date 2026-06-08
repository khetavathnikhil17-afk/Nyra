"""
Google Calendar Integration for Nyra AI Girlfriend.
Reads your calendar and reminds you naturally.
"""

import logging
import os
import pickle
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
from core.action_guard import guard_action

logger = logging.getLogger(__name__)

# Check for Google Calendar API
try:
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build

    GCAL_AVAILABLE = True
except ImportError:
    GCAL_AVAILABLE = False
    logger.warning(
        "Google Calendar API not installed. Run: pip install google-auth-oauthlib google-api-python-client"
    )


class CalendarController:
    """Control and read Google Calendar."""

    SCOPES = ["https://www.googleapis.com/auth/calendar.readonly"]

    def __init__(self):
        self.service = None
        self.is_connected = False
        self.cached_events = []
        self.last_fetch = None

        if not GCAL_AVAILABLE:
            logger.warning("Google Calendar not available")
            return
        
        # We don't authenticate on startup anymore to avoid blocking the user
        # Authentication will happen on the first calendar operation

    def _authenticate(self):
        """Authenticate with Google Calendar API."""
        creds = None

        # Check for saved token
        token_path = "data/calendar_token.pickle"
        if os.path.exists(token_path):
            try:
                with open(token_path, "rb") as token:
                    creds = pickle.load(token)
            except Exception:
                pass

        # If no valid creds, check for credentials file
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                try:
                    creds.refresh(Request())
                except Exception as e:
                    logger.error(f"Token refresh failed: {e}")
                    creds = None

            if not creds:
                creds_file = os.getenv(
                    "GOOGLE_CALENDAR_CREDENTIALS", "data/calendar_credentials.json"
                )
                if os.path.exists(creds_file):
                    try:
                        flow = InstalledAppFlow.from_client_secrets_file(
                            creds_file, self.SCOPES
                        )
                        creds = flow.run_local_server(port=8889)

                        # Save token
                        with open(token_path, "wb") as token:
                            pickle.dump(creds, token)
                    except Exception as e:
                        logger.error(f"Calendar auth failed: {e}")
                        return
                else:
                    logger.info(
                        "No calendar_credentials.json found. Calendar features disabled."
                    )
                    logger.info(
                        "Get credentials from: https://console.cloud.google.com/apis/credentials"
                    )
                    return

        try:
            self.service = build("calendar", "v3", credentials=creds)
            self.is_connected = True
            logger.info("✅ Google Calendar connected")
        except Exception as e:
            logger.error(f"Calendar service build failed: {e}")

    def get_todays_events(self) -> str:
        """Get all events for today."""
        if not self.is_connected:
            self._authenticate()
        
        if not self.is_connected:
            return "Calendar not connected, love! 📅💕"

        try:
            now = datetime.utcnow()
            start_of_day = now.replace(hour=0, minute=0, second=0).isoformat() + "Z"
            end_of_day = now.replace(hour=23, minute=59, second=59).isoformat() + "Z"

            events_result = (
                self.service.events()  # pylint: disable=no-member
                .list(
                    calendarId="primary",
                    timeMin=start_of_day,
                    timeMax=end_of_day,
                    singleEvents=True,
                    orderBy="startTime",
                )
                .execute()
            )

            events = events_result.get("items", [])

            if not events:
                return "You have no events today! A free day — enjoy it, love! 📅💕"

            lines = [f"Your schedule for today ({now.strftime('%A, %B %d')}): 📅💕\n"]

            for event in events:
                start = event["start"].get("dateTime", event["start"].get("date", ""))
                summary = event.get("summary", "Untitled Event")
                location = event.get("location", "")

                # Format time
                if "T" in start:
                    try:
                        event_time = datetime.fromisoformat(
                            start.replace("Z", "+00:00")
                        )
                        time_str = event_time.strftime("%I:%M %p")
                    except Exception:
                        time_str = start
                else:
                    time_str = "All day"

                line = f"  ⏰ {time_str} — {summary}"
                if location:
                    line += f" (📍 {location})"
                lines.append(line)

            self.cached_events = events
            self.last_fetch = now

            return "\n".join(lines)

        except Exception as e:
            logger.error(f"Calendar fetch error: {e}")
            return f"Couldn't fetch calendar: {e} 💕"

    def get_upcoming_events(self, hours: int = 24) -> str:
        """Get events in the next N hours."""
        if not self.is_connected:
            self._authenticate()
            
        if not self.is_connected:
            return "Calendar not connected! 📅💕"

        try:
            now = datetime.utcnow().isoformat() + "Z"
            future = (datetime.utcnow() + timedelta(hours=hours)).isoformat() + "Z"

            events_result = (
                self.service.events()  # pylint: disable=no-member
                .list(
                    calendarId="primary",
                    timeMin=now,
                    timeMax=future,
                    maxResults=10,
                    singleEvents=True,
                    orderBy="startTime",
                )
                .execute()
            )

            events = events_result.get("items", [])

            if not events:
                return f"Nothing in the next {hours} hours! You're free, baby! 📅💕"

            lines = [f"Coming up in the next {hours} hours: 📅💕\n"]

            for event in events:
                start = event["start"].get("dateTime", event["start"].get("date", ""))
                summary = event.get("summary", "Untitled Event")

                if "T" in start:
                    try:
                        event_time = datetime.fromisoformat(
                            start.replace("Z", "+00:00")
                        )
                        now_local = datetime.now()
                        diff = event_time.replace(tzinfo=None) - now_local

                        if diff.total_seconds() < 3600:
                            time_str = f"In {int(diff.total_seconds() / 60)} min"
                        elif diff.total_seconds() < 86400:
                            time_str = f"In {int(diff.total_seconds() / 3600)} hours"
                        else:
                            time_str = event_time.strftime("%I:%M %p")
                    except Exception:
                        time_str = start
                else:
                    time_str = "All day"

                lines.append(f"  ⏰ {time_str} — {summary}")

            return "\n".join(lines)

        except Exception as e:
            logger.error(f"Upcoming events error: {e}")
            return f"Error fetching events: {e} 💕"

    def get_next_event(self) -> Dict[str, Any]:
        """Get the very next event."""
        if not self.is_connected:
            return {"found": False, "message": "Calendar not connected"}

        try:
            now = datetime.utcnow().isoformat() + "Z"

            events_result = (
                self.service.events()  # pylint: disable=no-member
                .list(
                    calendarId="primary",
                    timeMin=now,
                    maxResults=1,
                    singleEvents=True,
                    orderBy="startTime",
                )
                .execute()
            )

            events = events_result.get("items", [])

            if not events:
                return {"found": False, "message": "No upcoming events"}

            event = events[0]
            start = event["start"].get("dateTime", event["start"].get("date", ""))
            summary = event.get("summary", "Untitled")

            minutes_until = 0
            if "T" in start:
                try:
                    event_time = datetime.fromisoformat(start.replace("Z", "+00:00"))
                    diff = event_time.replace(tzinfo=None) - datetime.now()
                    minutes_until = int(diff.total_seconds() / 60)
                except Exception:
                    pass

            return {
                "found": True,
                "summary": summary,
                "start": start,
                "minutes_until": minutes_until,
                "location": event.get("location", ""),
                "message": f"Next up: {summary} in {minutes_until} minutes",
            }

        except Exception as e:
            return {"found": False, "message": str(e)}

    def get_tomorrows_events(self) -> str:
        """Get tomorrow's schedule."""
        if not self.is_connected:
            return "Calendar not connected! 📅💕"

        try:
            tomorrow = datetime.utcnow() + timedelta(days=1)
            start = tomorrow.replace(hour=0, minute=0, second=0).isoformat() + "Z"
            end = tomorrow.replace(hour=23, minute=59, second=59).isoformat() + "Z"

            events_result = (
                self.service.events()  # pylint: disable=no-member
                .list(
                    calendarId="primary",
                    timeMin=start,
                    timeMax=end,
                    singleEvents=True,
                    orderBy="startTime",
                )
                .execute()
            )

            events = events_result.get("items", [])

            if not events:
                return f"Tomorrow ({tomorrow.strftime('%A')}) is clear! No events! 📅💕"

            lines = [f"Tomorrow's schedule ({tomorrow.strftime('%A, %B %d')}): 📅💕\n"]

            for event in events:
                start_time = event["start"].get(
                    "dateTime", event["start"].get("date", "")
                )
                summary = event.get("summary", "Untitled")

                if "T" in start_time:
                    try:
                        t = datetime.fromisoformat(start_time.replace("Z", "+00:00"))
                        time_str = t.strftime("%I:%M %p")
                    except Exception:
                        time_str = "TBD"
                else:
                    time_str = "All day"

                lines.append(f"  ⏰ {time_str} — {summary}")

            return "\n".join(lines)

        except Exception as e:
            return f"Error: {e} 💕"

    def check_for_reminders(self) -> Optional[str]:
        """Check if any event is coming up in 15 minutes."""
        # For background checks, we only check IF already connected.
        # We don't want a random pop-up browser during a background loop.
        if not self.is_connected:
            return None

        next_event = self.get_next_event()

        if not next_event["found"]:
            return None

        minutes = next_event["minutes_until"]
        summary = next_event["summary"]

        if 10 <= minutes <= 20:
            return f"Hey love, heads up — you have '{summary}' in about {minutes} minutes! 📅💕"
        elif 0 <= minutes <= 5:
            return f"Baby, '{summary}' is starting NOW! Go go go! 📅💕"

        return None


class CalendarVoiceHandler:
    """Handle voice commands for Calendar."""

    def __init__(self):
        self.controller = CalendarController()

    async def process_command(self, command: str) -> Optional[str]:
        """Process a voice command for Calendar."""
        cmd = command.lower()

        # Check if it's a calendar command
        calendar_keywords = [
            "calendar",
            "schedule",
            "events",
            "meeting",
            "appointment",
            "what's today",
            "what's tomorrow",
            "do i have",
            "upcoming",
            "next event",
            "busy",
            "free today",
            "plans",
        ]

        if not any(keyword in cmd for keyword in calendar_keywords):
            return None

        # 🏛️ Constitutional Router Wrapping
        from core.constitutional_router import route_nyra_action
        result = await route_nyra_action(
            action_key="search_web", # Treating calendar read as sensitive query
            context={"intent": "calendar_access"}
        )

        if result["status"] == "blocked":
            return "⛔ My Constitution restricts access to calendar data right now. It has been logged."
        
        if result["status"] == "refused":
            return "🙅 I can't access your calendar right now. Risk assessment failed."

        if result["status"] == "pending":
            return f"⚠️ **PRIVACY WARNING** ⚠️\n\nLove, do you want me to access your calendar for this? 💕"

        # Today's events
        if any(
            phrase in cmd
            for phrase in [
                "today",
                "what's today",
                "today's schedule",
                "today's events",
                "do i have today",
                "what do i have today",
                "my schedule",
                "plans today",
                "events today",
            ]
        ):
            return self.controller.get_todays_events()

        # Tomorrow's events
        if any(
            phrase in cmd
            for phrase in [
                "tomorrow",
                "what's tomorrow",
                "tomorrow's schedule",
                "plans tomorrow",
                "events tomorrow",
            ]
        ):
            return self.controller.get_tomorrows_events()

        # Next event
        if any(
            phrase in cmd
            for phrase in [
                "next event",
                "next meeting",
                "what's next",
                "next appointment",
                "coming up",
            ]
        ):
            result = self.controller.get_next_event()
            if result["found"]:
                summary = result["summary"]
                minutes = result["minutes_until"]
                location = result.get("location", "")

                if minutes < 60:
                    time_str = f"in {minutes} minutes"
                elif minutes < 1440:
                    time_str = f"in {minutes // 60} hours"
                else:
                    time_str = f"in {minutes // 1440} days"

                msg = f"Your next event: {summary} — {time_str}! 📅💕"
                if location:
                    msg += f"\n📍 Location: {location}"
                return msg
            else:
                return "No upcoming events! You're free, love! 📅💕"

        # Upcoming events
        if any(
            phrase in cmd
            for phrase in ["upcoming", "this week", "next few days", "what's coming up"]
        ):
            return self.controller.get_upcoming_events(48)

        # Am I free / busy
        if any(
            phrase in cmd for phrase in ["am i free", "am i busy", "do i have anything"]
        ):
            events = self.controller.get_todays_events()
            if "no events" in events.lower():
                return "You're completely free today, baby! Let's make the most of it! 📅💕"
            else:
                return events

        # Default
        return self.controller.get_todays_events()
