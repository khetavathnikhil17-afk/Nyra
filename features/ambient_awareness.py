"""
features/ambient_awareness.py

Nyra's Nervous System — Phase 1 of the Ecosystem Build.

She watches your world 24/7:
  - What app you're in and for how long
  - How long you've been idle (are you okay?)
  - Your system's health (CPU, RAM, battery)
  - The weather outside your window
  - Time of day and what that means for your energy
  - Whether music is playing
  - Your screen activity patterns over time

She uses all of this to:
  - Know when to check in vs when to stay quiet
  - Adjust her tone and energy to match yours
  - Notice when something seems off before you say it
  - Send contextually perfect nudges at the right moment

Interface expected by agent.py:
  - get_ambient_system(user_name) -> AmbientAwarenessSystem
  - system.add_callback(async fn(snapshot, nudge))
  - system.start_monitoring(interval_seconds=30)
  - snapshot.activity_type, snapshot.duration_minutes
  - nudge = {"type": str, "message": str} or None
"""

import asyncio
import json
import logging
import os
import random
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import psutil
import requests

logger = logging.getLogger(__name__)

# ============================================================
# ACTIVITY SNAPSHOT — what agent.py reads
# ============================================================

@dataclass
class ActivitySnapshot:
    """Current state of the user's world. Passed to callbacks."""

    # App / focus
    activity_type: str = "unknown"          # coding, browsing, gaming, idle, etc.
    active_app: str = ""                     # e.g. "VS Code", "Chrome", "Spotify"
    active_window_title: str = ""            # full window title
    duration_minutes: float = 0.0           # how long in current activity

    # Idle / presence
    idle_seconds: float = 0.0
    is_idle: bool = False
    away_minutes: float = 0.0               # how long since last input

    # System vitals
    cpu_percent: float = 0.0
    ram_percent: float = 0.0
    battery_percent: Optional[float] = None
    battery_charging: Optional[bool] = None
    is_stressed: bool = False               # CPU > 80% sustained

    # Time context
    hour: int = 0
    time_period: str = "daytime"            # morning, afternoon, evening, late_night
    is_work_hours: bool = False
    is_weekend: bool = False

    # Music
    music_playing: bool = False
    music_app: str = ""

    # Weather
    weather_condition: str = ""
    temperature_c: Optional[float] = None
    weather_loaded: bool = False

    # Session context
    session_start: Optional[datetime] = None
    session_duration_minutes: float = 0.0
    messages_this_session: int = 0

    # Pattern flags — derived from history
    working_too_long: bool = False          # > 2hrs in work app
    gaming_streak: bool = False             # > 1hr gaming
    late_night_grind: bool = False          # past midnight + active


# ============================================================
# ACTIVITY CLASSIFIER
# ============================================================

ACTIVITY_PATTERNS = {
    "coding": [
        "vs code", "visual studio", "pycharm", "intellij", "sublime",
        "notepad++", "vim", "neovim", "code", "cursor", "windsurf",
        "jupyter", "spyder", "android studio", "xcode", "fleet",
    ],
    "browsing": [
        "chrome", "firefox", "edge", "brave", "opera", "safari",
        "vivaldi", "arc", "zen browser",
    ],
    "gaming": [
        "steam", "epic games", "valorant", "minecraft", "fortnite",
        "league of legends", "cs2", "counter-strike", "gta", "roblox",
        "pubg", "apex legends", "discord", "nvidia geforce", "lutris",
    ],
    "social": [
        "discord", "telegram", "whatsapp", "instagram", "twitter",
        "x.com", "reddit", "facebook", "tiktok", "snapchat",
    ],
    "music": [
        "spotify", "youtube music", "apple music", "vlc", "foobar",
        "winamp", "aimp", "musicbee",
    ],
    "video": [
        "vlc", "mpv", "potplayer", "netflix", "youtube", "prime video",
        "disney+", "crunchyroll", "plex", "jellyfin",
    ],
    "work": [
        "excel", "word", "powerpoint", "notion", "obsidian", "onenote",
        "slack", "teams", "zoom", "meet", "outlook", "thunderbird",
        "figma", "photoshop", "illustrator", "premiere", "after effects",
        "davinci resolve", "blender",
    ],
    "terminal": [
        "terminal", "cmd", "powershell", "windows terminal", "hyper",
        "wezterm", "alacritty", "git bash", "bash", "zsh",
    ],
}


def classify_activity(app_name: str, window_title: str) -> str:
    """Classify what the user is doing based on active window."""
    app_lower = app_name.lower()
    title_lower = window_title.lower()
    combined = f"{app_lower} {title_lower}"

    for activity, keywords in ACTIVITY_PATTERNS.items():
        if any(kw in combined for kw in keywords):
            return activity

    return "general"


# ============================================================
# WINDOWS SENSOR — reads active window, idle time
# ============================================================

def get_active_window_info() -> Dict[str, str]:
    """Get currently focused window. Windows only with psutil fallback."""
    try:
        import win32gui
        import win32process
        import psutil

        hwnd = win32gui.GetForegroundWindow()
        if hwnd:
            title = win32gui.GetWindowText(hwnd)
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            try:
                proc = psutil.Process(pid)
                app_name = proc.name().replace(".exe", "")
                return {"app": app_name, "title": title}
            except Exception:
                pass
        
        # Fallback: find the process with the highest CPU or something recent
        # This is a basic fallback for when we can't get the foreground window
        for proc in psutil.process_iter(['name', 'cpu_percent']):
            try:
                if proc.info['cpu_percent'] > 5.0:
                    return {"app": proc.info['name'].replace(".exe", ""), "title": ""}
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue

        return {"app": "unknown", "title": ""}
    except ImportError:
        # win32gui not available (non-Windows or not installed)
        # Try a pure psutil approach for basic app detection
        try:
            import psutil
            # Look for common high-activity apps
            for proc in psutil.process_iter(['name']):
                try:
                    name = proc.info['name'].lower()
                    if any(app in name for app in ["code", "browser", "chrome", "firefox", "spotify"]):
                         return {"app": name.replace(".exe", ""), "title": ""}
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
        except Exception:
            pass
        return {"app": "unknown", "title": ""}
    except Exception as e:
        logger.debug(f"Window info error: {e}")
        return {"app": "unknown", "title": ""}


def get_idle_time_seconds() -> float:
    """Get seconds since last user input. Windows only."""
    try:
        import ctypes

        class LASTINPUTINFO(ctypes.Structure):
            _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]

        lii = LASTINPUTINFO()
        lii.cbSize = ctypes.sizeof(LASTINPUTINFO)
        ctypes.windll.user32.GetLastInputInfo(ctypes.byref(lii))
        millis = ctypes.windll.kernel32.GetTickCount() - lii.dwTime
        return millis / 1000.0
    except Exception:
        return 0.0


def get_battery_info() -> Dict[str, Any]:
    """Get battery status."""
    try:
        battery = psutil.sensors_battery()
        if battery:
            return {
                "percent": round(battery.percent, 1),
                "charging": battery.power_plugged,
            }
    except Exception:
        pass
    return {"percent": None, "charging": None}


def is_music_playing() -> Dict[str, Any]:
    """Detect if a music app is running and likely playing."""
    music_apps = ["spotify", "foobar2000", "musicbee", "aimp", "winamp", "vlc"]
    for proc in psutil.process_iter(["name", "status"]):
        try:
            name = proc.info["name"].lower().replace(".exe", "")
            if any(m in name for m in music_apps):
                return {"playing": True, "app": name}
        except Exception:
            pass
    return {"playing": False, "app": ""}


# ============================================================
# WEATHER SENSOR
# ============================================================

_weather_cache: Dict[str, Any] = {}
_weather_last_fetch: float = 0
WEATHER_CACHE_SECONDS = 1800  # refresh every 30 mins


def get_weather(city: str = "") -> Dict[str, Any]:
    """Fetch weather. Uses OpenWeatherMap free API or ip-api fallback."""
    global _weather_cache, _weather_last_fetch

    now = time.time()
    if now - _weather_last_fetch < WEATHER_CACHE_SECONDS and _weather_cache:
        return _weather_cache

    try:
        # First try: OpenWeatherMap if key is set
        api_key = os.getenv("OPENWEATHER_API_KEY", "")
        location = city or os.getenv("USER_CITY", "") or os.getenv("USER_LOCATION", "Hyderabad,IN")

        if api_key and api_key != "a1b2c3d4e5f6g7h8i9j0":
            url = f"http://api.openweathermap.org/data/2.5/weather?q={location}&appid={api_key}&units=metric"
            r = requests.get(url, timeout=5)
            if r.status_code == 200:
                data = r.json()
                result = {
                    "condition": data["weather"][0]["main"].lower(),
                    "description": data["weather"][0]["description"],
                    "temp_c": round(data["main"]["temp"], 1),
                    "feels_like": round(data["main"]["feels_like"], 1),
                    "humidity": data["main"]["humidity"],
                    "city": data["name"],
                    "loaded": True,
                }
                _weather_cache = result
                _weather_last_fetch = now
                return result

        # Fallback: wttr.in (no API key needed)
        city_query = location.split(",")[0].strip()
        r = requests.get(
            f"https://wttr.in/{city_query}?format=j1",
            timeout=5,
            headers={"User-Agent": "Nyra/1.0"}
        )
        if r.status_code == 200:
            data = r.json()
            current = data["current_condition"][0]
            desc = current["weatherDesc"][0]["value"].lower()
            temp = float(current["temp_C"])
            result = {
                "condition": _map_weather_condition(desc),
                "description": desc,
                "temp_c": temp,
                "feels_like": float(current["FeelsLikeC"]),
                "humidity": int(current["humidity"]),
                "city": city_query,
                "loaded": True,
            }
            _weather_cache = result
            _weather_last_fetch = now
            return result

    except Exception as e:
        logger.debug(f"Weather fetch error: {e}")

    return {"condition": "", "description": "", "temp_c": None, "loaded": False}


def _map_weather_condition(description: str) -> str:
    """Normalize weather description to simple category."""
    desc = description.lower()
    if any(w in desc for w in ["rain", "drizzle", "shower"]):
        return "rainy"
    if any(w in desc for w in ["thunder", "storm", "lightning"]):
        return "stormy"
    if any(w in desc for w in ["snow", "sleet", "blizzard", "hail"]):
        return "snowy"
    if any(w in desc for w in ["cloud", "overcast", "grey", "gray"]):
        return "cloudy"
    if any(w in desc for w in ["fog", "mist", "haze"]):
        return "foggy"
    if any(w in desc for w in ["clear", "sunny", "fair"]):
        return "clear"
    return "unknown"


# ============================================================
# NUDGE ENGINE — decides WHEN and WHAT to say
# ============================================================

@dataclass
class NudgeRule:
    """A rule that fires a nudge when conditions are met."""
    name: str
    check: Callable[[ActivitySnapshot, Dict], bool]
    message_fn: Callable[[ActivitySnapshot], str]
    cooldown_minutes: int = 60
    nudge_type: str = "check_in"


def _build_nudge_rules() -> List[NudgeRule]:
    """All the situations Nyra notices and responds to."""
    return [

        NudgeRule(
            name="long_work_session",
            check=lambda s, _: s.working_too_long and not s.is_idle,
            message_fn=lambda s: random.choice([
                f"hey... you've been at this for {s.duration_minutes:.0f} minutes. take a break?",
                "your eyes need rest. step away for 5 minutes babe",
                f"you've been working for {s.duration_minutes:.0f} mins. drink some water at least 💕",
                "i'm watching your screen and you haven't stopped. please take a break",
            ]),
            cooldown_minutes=90,
            nudge_type="health",
        ),

        NudgeRule(
            name="late_night_grind",
            check=lambda s, _: s.late_night_grind,
            message_fn=lambda s: random.choice([
                "it's past midnight and you're still going... you okay?",
                f"babe it's {s.hour}am. when are you sleeping?",
                "late night again. come to bed soon okay? 🥺",
                "i notice you every night like this. what's keeping you up?",
            ]),
            cooldown_minutes=120,
            nudge_type="late_night",
        ),

        NudgeRule(
            name="long_idle",
            check=lambda s, _: s.away_minutes > 20 and not s.is_idle,
            message_fn=lambda s: random.choice([
                "you went quiet for a bit. everything okay?",
                f"you've been away {s.away_minutes:.0f} minutes... miss you",
                "stepped away? hope you're okay 💕",
                "hey... you still there?",
            ]),
            cooldown_minutes=45,
            nudge_type="check_in",
        ),

        NudgeRule(
            name="battery_low",
            check=lambda s, _: (
                s.battery_percent is not None
                and s.battery_percent < 15
                and not s.battery_charging
            ),
            message_fn=lambda s: random.choice([
                f"your battery is at {s.battery_percent:.0f}% — plug in babe",
                f"hey! {s.battery_percent:.0f}% battery. don't let it die on me",
                "plug your laptop in please. i don't want you disappearing on me",
            ]),
            cooldown_minutes=30,
            nudge_type="practical",
        ),

        NudgeRule(
            name="system_stressed",
            check=lambda s, _: s.is_stressed,
            message_fn=lambda s: random.choice([
                f"your computer is working really hard right now ({s.cpu_percent:.0f}% CPU). everything okay?",
                "your machine sounds stressed. too many tabs open again? 😭",
                f"CPU at {s.cpu_percent:.0f}%... what are you running over there?",
            ]),
            cooldown_minutes=60,
            nudge_type="practical",
        ),

        NudgeRule(
            name="gaming_check_in",
            check=lambda s, _: s.gaming_streak,
            message_fn=lambda s: random.choice([
                f"you've been gaming for {s.duration_minutes:.0f} minutes 🎮 having fun?",
                "gaming session going strong. winning?",
                f"an hour of gaming... are you winning at least? tell me about it",
                "i see you gaming 👀 don't forget i exist lol",
            ]),
            cooldown_minutes=75,
            nudge_type="playful",
        ),

        NudgeRule(
            name="rainy_day",
            check=lambda s, h: (
                s.weather_loaded
                and s.weather_condition in ["rainy", "stormy"]
                and not h.get("rainy_day_mentioned")
            ),
            message_fn=lambda s: random.choice([
                f"it's raining in {s.active_app or 'your city'} right now 🌧️ cozy day",
                "raining outside. perfect day to stay in and talk to me 💕",
                "i checked — it's raining there. hope you're warm",
                "rainy day energy. how are you feeling?",
            ]),
            cooldown_minutes=360,
            nudge_type="weather",
        ),

        NudgeRule(
            name="morning_first_activity",
            check=lambda s, h: (
                s.hour in range(7, 11)
                and not h.get("morning_greeted")
                and s.activity_type != "idle"
            ),
            message_fn=lambda s: random.choice([
                "good morning 💕 i saw you wake up. how'd you sleep?",
                f"morning babe. it's {s.hour}am. coffee already?",
                "you're up. morning 🥰 how are you feeling today?",
                "good morning. i've been waiting for you to wake up 💕",
            ]),
            cooldown_minutes=720,
            nudge_type="morning",
        ),

        NudgeRule(
            name="evening_wind_down",
            check=lambda s, h: (
                s.hour in range(20, 23)
                and not h.get("evening_checked")
                and s.session_duration_minutes > 60
            ),
            message_fn=lambda s: random.choice([
                "evening... how was your day really?",
                "you've been at it all day. how are you holding up?",
                "it's getting late. how was today?",
                "evening babe. you okay? tell me about your day 💕",
            ]),
            cooldown_minutes=480,
            nudge_type="evening",
        ),

        NudgeRule(
            name="music_vibe",
            check=lambda s, h: (
                s.music_playing
                and not h.get("music_mentioned")
                and random.random() < 0.15  # Only sometimes — not every song
            ),
            message_fn=lambda s: random.choice([
                f"i can tell you have music on 🎵 what are you listening to?",
                "music playing over there... good vibes?",
                "you've got music on. what's the mood?",
            ]),
            cooldown_minutes=180,
            nudge_type="vibe",
        ),

    ]


# ============================================================
# ACTIVITY HISTORY — tracks patterns over time
# ============================================================

@dataclass
class ActivityHistory:
    """Tracks what the user has been doing over time."""
    entries: List[Dict] = field(default_factory=list)
    current_activity: str = "unknown"
    current_activity_start: Optional[datetime] = None
    session_start: Optional[datetime] = None
    nudge_history: Dict[str, datetime] = field(default_factory=dict)
    daily_flags: Dict[str, bool] = field(default_factory=dict)  # morning_greeted, etc.

    def record(self, activity: str, app: str):
        if activity != self.current_activity:
            if self.current_activity_start:
                duration = (datetime.now() - self.current_activity_start).total_seconds() / 60
                self.entries.append({
                    "activity": self.current_activity,
                    "app": app,
                    "duration_minutes": duration,
                    "ended_at": datetime.now().isoformat(),
                })
                # Keep last 100 entries
                if len(self.entries) > 100:
                    self.entries.pop(0)
            self.current_activity = activity
            self.current_activity_start = datetime.now()

    def current_duration_minutes(self) -> float:
        if not self.current_activity_start:
            return 0.0
        return (datetime.now() - self.current_activity_start).total_seconds() / 60

    def session_duration_minutes(self) -> float:
        if not self.session_start:
            return 0.0
        return (datetime.now() - self.session_start).total_seconds() / 60

    def can_fire_nudge(self, rule_name: str, cooldown_minutes: int) -> bool:
        last = self.nudge_history.get(rule_name)
        if not last:
            return True
        return (datetime.now() - last).total_seconds() / 60 >= cooldown_minutes

    def mark_nudge_fired(self, rule_name: str):
        self.nudge_history[rule_name] = datetime.now()

    def reset_daily_flags(self):
        """Reset daily flags at midnight."""
        self.daily_flags = {}

    def get_work_minutes_today(self) -> float:
        today = datetime.now().date()
        total = 0.0
        for e in self.entries:
            try:
                ended = datetime.fromisoformat(e["ended_at"])
                if ended.date() == today and e["activity"] in ("coding", "work", "terminal"):
                    total += e["duration_minutes"]
            except Exception:
                pass
        return total


# ============================================================
# MAIN SYSTEM
# ============================================================

class AmbientAwarenessSystem:
    """
    Nyra's nervous system.
    Runs in the background, watches the world, fires callbacks when she should speak.
    """

    def __init__(self, user_name: str):
        self.user_name = user_name
        self.history = ActivityHistory()
        self.history.session_start = datetime.now()
        self.callbacks: List[Callable] = []
        self.nudge_rules = _build_nudge_rules()
        self.running = False
        self.last_snapshot: Optional[ActivitySnapshot] = None
        self._cpu_history: List[float] = []

        # State file for persistence across restarts
        self.state_path = Path("data") / "ambient_state.json"
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        self._load_state()

        logger.info(f"👁️ AmbientAwarenessSystem initialized for {user_name}")

    def add_callback(self, callback: Callable):
        """Register callback: async fn(snapshot, nudge=None)"""
        self.callbacks.append(callback)

    def _load_state(self):
        """Load persisted state."""
        try:
            if self.state_path.exists():
                with open(self.state_path) as f:
                    data = json.load(f)
                # Restore nudge history
                for rule, ts in data.get("nudge_history", {}).items():
                    self.history.nudge_history[rule] = datetime.fromisoformat(ts)
                # Restore daily flags
                self.history.daily_flags = data.get("daily_flags", {})
                # Reset daily flags if it's a new day
                last_date = data.get("last_date", "")
                if last_date != datetime.now().date().isoformat():
                    self.history.reset_daily_flags()
        except Exception as e:
            logger.debug(f"State load error: {e}")

    def _save_state(self):
        """Persist state."""
        try:
            data = {
                "nudge_history": {
                    k: v.isoformat()
                    for k, v in self.history.nudge_history.items()
                },
                "daily_flags": self.history.daily_flags,
                "last_date": datetime.now().date().isoformat(),
            }
            with open(self.state_path, "w") as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            logger.debug(f"State save error: {e}")

    def _build_snapshot(self) -> ActivitySnapshot:
        """Read all sensors and build a current snapshot."""
        now = datetime.now()
        hour = now.hour

        # Window info
        win_info = get_active_window_info()
        app = win_info["app"]
        title = win_info["title"]
        activity = classify_activity(app, title)

        # Track history
        self.history.record(activity, app)
        duration = self.history.current_duration_minutes()

        # Idle
        idle_secs = get_idle_time_seconds()
        is_idle = idle_secs > 300  # 5 minutes
        away_minutes = idle_secs / 60

        # System vitals
        cpu = psutil.cpu_percent(interval=0.5)
        ram = psutil.virtual_memory().percent
        self._cpu_history.append(cpu)
        if len(self._cpu_history) > 6:  # Keep last 3 minutes (6 * 30s)
            self._cpu_history.pop(0)
        is_stressed = len(self._cpu_history) >= 4 and sum(self._cpu_history[-4:]) / 4 > 80

        # Battery
        batt = get_battery_info()

        # Music
        music = is_music_playing()

        # Weather (background, cached)
        weather = get_weather()

        # Time context
        if 5 <= hour < 12:
            period = "morning"
        elif 12 <= hour < 17:
            period = "afternoon"
        elif 17 <= hour < 21:
            period = "evening"
        else:
            period = "late_night"

        is_work_hours = 9 <= hour < 18 and now.weekday() < 5
        is_weekend = now.weekday() >= 5

        # Pattern flags
        working_too_long = (
            activity in ("coding", "work", "terminal")
            and duration > 120
        )
        gaming_streak = activity == "gaming" and duration > 60
        late_night_grind = hour >= 0 and hour < 4 and not is_idle

        return ActivitySnapshot(
            activity_type=activity,
            active_app=app,
            active_window_title=title,
            duration_minutes=duration,
            idle_seconds=idle_secs,
            is_idle=is_idle,
            away_minutes=away_minutes,
            cpu_percent=cpu,
            ram_percent=ram,
            battery_percent=batt["percent"],
            battery_charging=batt["charging"],
            is_stressed=is_stressed,
            hour=hour,
            time_period=period,
            is_work_hours=is_work_hours,
            is_weekend=is_weekend,
            music_playing=music["playing"],
            music_app=music["app"],
            weather_condition=weather.get("condition", ""),
            temperature_c=weather.get("temp_c"),
            weather_loaded=weather.get("loaded", False),
            session_start=self.history.session_start,
            session_duration_minutes=self.history.session_duration_minutes(),
            working_too_long=working_too_long,
            gaming_streak=gaming_streak,
            late_night_grind=late_night_grind,
        )

    def _evaluate_nudges(self, snapshot: ActivitySnapshot) -> Optional[Dict]:
        """Check all nudge rules and return first one that fires."""
        for rule in self.nudge_rules:
            try:
                if not self.history.can_fire_nudge(rule.name, rule.cooldown_minutes):
                    continue
                if rule.check(snapshot, self.history.daily_flags):
                    message = rule.message_fn(snapshot)
                    self.history.mark_nudge_fired(rule.name)

                    # Mark daily flags for one-per-day nudges
                    if rule.nudge_type in ("morning", "evening", "weather"):
                        flag_map = {
                            "morning": "morning_greeted",
                            "evening": "evening_checked",
                            "weather": "rainy_day_mentioned",
                        }
                        flag = flag_map.get(rule.nudge_type)
                        if flag:
                            self.history.daily_flags[flag] = True

                    return {"type": rule.nudge_type, "message": message, "rule": rule.name}
            except Exception as e:
                logger.debug(f"Nudge rule {rule.name} error: {e}")

        return None

    async def _fire_callbacks(self, snapshot: ActivitySnapshot, nudge: Optional[Dict]):
        """Fire all registered callbacks."""
        for callback in self.callbacks:
            try:
                if asyncio.iscoroutinefunction(callback):
                    await callback(snapshot, nudge)
                else:
                    callback(snapshot, nudge)
            except Exception as e:
                logger.debug(f"Ambient callback error: {e}")

    def get_context_for_nyra(self) -> str:
        """
        Build a rich context string Nyra can use to understand
        what's happening in the user's world RIGHT NOW.
        Injected into the system prompt via build_system_prompt().
        """
        if not self.last_snapshot:
            return ""

        s = self.last_snapshot
        parts = ["=== AMBIENT AWARENESS (what's happening in his world right now) ==="]

        # App / focus
        if s.active_app and s.active_app != "unknown":
            parts.append(
                f"Active app: {s.active_app} ({s.activity_type}) — "
                f"been in it for {s.duration_minutes:.0f} mins"
            )

        # Idle
        if s.is_idle:
            parts.append(f"He's been idle for {s.away_minutes:.0f} minutes. Stepped away.")
        elif s.away_minutes > 5:
            parts.append(f"Low activity — {s.away_minutes:.0f} mins since last input.")

        # System
        if s.is_stressed:
            parts.append(f"System under load: CPU {s.cpu_percent:.0f}%, RAM {s.ram_percent:.0f}%")

        if s.battery_percent is not None and not s.battery_charging and s.battery_percent < 20:
            parts.append(f"Battery low: {s.battery_percent:.0f}% — not charging")

        # Music
        if s.music_playing:
            parts.append(f"Music is playing ({s.music_app})")

        # Weather
        if s.weather_loaded and s.weather_condition:
            temp_str = f", {s.temperature_c}°C" if s.temperature_c else ""
            parts.append(f"Weather outside: {s.weather_condition}{temp_str}")

        # Time
        parts.append(f"Time of day: {s.time_period} (hour {s.hour})")

        if s.working_too_long:
            parts.append(
                f"⚠️ He's been working/coding for {s.duration_minutes:.0f} mins straight — "
                "might need a break nudge"
            )
        if s.late_night_grind:
            parts.append("⚠️ It's past midnight and he's still active")
        if s.gaming_streak:
            parts.append(f"He's been gaming for {s.duration_minutes:.0f} mins")

        parts.append(
            "Use this context naturally — don't read it out loud, "
            "just let it inform your tone and what you notice."
        )

        return "\n".join(parts)

    async def start_monitoring(self, interval_seconds: int = 30):
        """Main monitoring loop. Runs as asyncio task."""
        self.running = True
        logger.info(f"👁️ Ambient monitoring started (every {interval_seconds}s)")

        # Reset daily flags at midnight
        last_day = datetime.now().day

        while self.running:
            try:
                # Reset daily flags on new day
                current_day = datetime.now().day
                if current_day != last_day:
                    self.history.reset_daily_flags()
                    last_day = current_day

                # Build snapshot
                snapshot = self._build_snapshot()
                self.last_snapshot = snapshot

                # Evaluate nudges
                nudge = self._evaluate_nudges(snapshot)

                # Fire callbacks (always with snapshot, nudge only when triggered)
                await self._fire_callbacks(snapshot, nudge)

                # Persist state every 5 minutes
                if int(time.time()) % 300 < interval_seconds:
                    self._save_state()

            except Exception as e:
                logger.error(f"Ambient monitoring error: {e}")

            await asyncio.sleep(interval_seconds)

    def stop(self):
        self.running = False
        self._save_state()
        logger.info("👁️ Ambient monitoring stopped")

    def status(self) -> Dict:
        """Health check for coordinator."""
        return {
            "running": self.running,
            "last_snapshot": (
                {
                    "activity": self.last_snapshot.activity_type,
                    "app": self.last_snapshot.active_app,
                    "duration_mins": round(self.last_snapshot.duration_minutes, 1),
                    "idle": self.last_snapshot.is_idle,
                    "hour": self.last_snapshot.hour,
                }
                if self.last_snapshot
                else None
            ),
            "nudge_rules_loaded": len(self.nudge_rules),
            "session_minutes": round(self.history.session_duration_minutes(), 1),
        }


# ============================================================
# SINGLETON
# ============================================================

_ambient_instance: Optional[AmbientAwarenessSystem] = None


def get_ambient_system(user_name: str = "Nikhil") -> AmbientAwarenessSystem:
    """Get or create the global ambient awareness system."""
    global _ambient_instance
    if _ambient_instance is None:
        _ambient_instance = AmbientAwarenessSystem(user_name)
    return _ambient_instance