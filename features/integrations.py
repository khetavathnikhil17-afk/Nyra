"""
Integrations System for Nyra — External APIs (Spotify, Health, etc.)

Tier 2: Spotify Mood Mirror — reads current playback + mood
Tier 3: Health API — Garmin Connect sleep_score, body_battery, HRV
         Falls back to manual JSON override or safe defaults if no credentials.
"""

import json
import logging
import os
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)

_PROJECT_ROOT = Path(__file__).parent.parent
_HEALTH_OVERRIDE_FILE = _PROJECT_ROOT / "data" / "health_override.json"

# ── Optional: Garmin Connect ─────────────────────────────────────────────────
try:
    from garminconnect import Garmin
    GARMIN_AVAILABLE = True
except ImportError:
    GARMIN_AVAILABLE = False
    logger.info("garminconnect not installed — health data will use fallback")

# ── Optional: Spotipy ────────────────────────────────────────────────────────
try:
    import spotipy
    from spotipy.oauth2 import SpotifyOAuth
    SPOTIPY_AVAILABLE = True
except ImportError:
    SPOTIPY_AVAILABLE = False


class HealthIntegration:
    """
    Fetches sleep_score, body_battery, and HRV from Garmin Connect.
    IMPORTANT: Always fetches YESTERDAY's data (incomplete day = unreliable scores).

    Fallback priority:
      1. Real Garmin API (if credentials + garminconnect installed)
      2. data/health_override.json (manual file you can edit)
      3. Safe defaults (assume user is rested)
    """

    def __init__(self):
        self._garmin: Optional[Any] = None
        self._last_fetch: Optional[datetime] = None
        self._cached: Optional[Dict] = None
        self._cache_ttl_hours = 6  # Re-fetch max every 6 hours

        email = os.getenv("GARMIN_EMAIL", "")
        password = os.getenv("GARMIN_PASSWORD", "")

        if GARMIN_AVAILABLE and email and password:
            try:
                self._garmin = Garmin(email, password)
                self._garmin.login()
                logger.info("💤 Garmin Connect authenticated — real health data active")
            except Exception as e:
                logger.info(f"💤 Garmin auth failed — falling back to override/defaults: {e}")
                self._garmin = None

    def _fetch_from_garmin(self) -> Optional[Dict]:
        """Fetch yesterday's health data from Garmin Connect API."""
        if not self._garmin:
            return None
        try:
            yesterday = (date.today() - timedelta(days=1)).isoformat()

            sleep_data = self._garmin.get_sleep_data(yesterday)
            hrv_data   = self._garmin.get_hrv_data(yesterday)
            steps_data = self._garmin.get_steps_data(yesterday)

            sleep_score = sleep_data.get("dailySleepDTO", {}).get("sleepScores", {}).get("overall", {}).get("value", 75)
            hrv_status  = hrv_data.get("hrvSummary", {}).get("status", "balanced").lower()

            # body_battery: use last recorded value
            body_battery = 75
            try:
                bb_data = self._garmin.get_body_battery(yesterday)
                if bb_data and isinstance(bb_data, list):
                    body_battery = bb_data[-1].get("charged", 75)
            except Exception:
                pass

            return {
                "source": "garmin",
                "date": yesterday,
                "sleep_score": int(sleep_score) if sleep_score else 75,
                "body_battery": int(body_battery),
                "hrv_status": hrv_status if hrv_status in ("balanced", "poor", "low", "unbalanced") else "balanced",
            }
        except Exception as e:
            logger.debug(f"Garmin fetch error: {e}")
            return None

    def _read_override_file(self) -> Optional[Dict]:
        """Read manual health override from data/health_override.json."""
        try:
            if _HEALTH_OVERRIDE_FILE.exists():
                with open(_HEALTH_OVERRIDE_FILE) as f:
                    data = json.load(f)
                # Remove meta keys that aren't health values
                data.pop("_instructions", None)
                data.pop("_hrv_options", None)
                data.setdefault("source", "override")
                logger.info(f"💤 Health data from override file: {_HEALTH_OVERRIDE_FILE.name}")
                return data
        except Exception as e:
            logger.debug(f"Health override read error: {e}")
        return None

    def _safe_defaults(self) -> Dict:
        return {
            "source": "defaults",
            "date": (date.today() - timedelta(days=1)).isoformat(),
            "sleep_score": 75,
            "body_battery": 75,
            "hrv_status": "balanced",
        }

    def get_stats(self) -> Dict[str, Any]:
        """
        Get health stats. Uses cache to avoid hammering the API.
        Adds derived flags: user_is_depleted, depletion_reason.
        """
        # Return cached data if fresh
        if self._cached and self._last_fetch:
            age_hours = (datetime.now() - self._last_fetch).seconds / 3600
            if age_hours < self._cache_ttl_hours:
                return self._cached

        # Fetch with fallback chain
        data = self._fetch_from_garmin() or self._read_override_file() or self._safe_defaults()

        sleep_score  = data.get("sleep_score", 75)
        hrv_status   = data.get("hrv_status", "balanced")
        body_battery = data.get("body_battery", 75)

        # Depletion logic
        depleted = sleep_score < 65 or hrv_status in ("poor", "low", "unbalanced") or body_battery < 30
        reasons = []
        if sleep_score < 65:
            reasons.append(f"poor sleep ({sleep_score}/100)")
        if hrv_status in ("poor", "low", "unbalanced"):
            reasons.append(f"HRV {hrv_status}")
        if body_battery < 30:
            reasons.append(f"low battery ({body_battery}%)")

        data["user_is_depleted"]   = depleted
        data["depletion_reasons"]  = reasons
        data["depletion_summary"]  = ", ".join(reasons) if reasons else "none"

        self._cached = data
        self._last_fetch = datetime.now()

        status = "⚠️ DEPLETED" if depleted else "✅ Rested"
        logger.info(f"💤 Health data loaded [{data['source']}] — {status} (sleep={sleep_score}, HRV={hrv_status})")
        return data

    def create_override_template(self):
        """Create a template health_override.json the user can fill in manually."""
        template = {
            "_instructions": "Edit these values to manually set your health state for Nyra.",
            "sleep_score": 75,
            "body_battery": 75,
            "hrv_status": "balanced",
            "_hrv_options": ["balanced", "poor", "low", "unbalanced"],
        }
        _HEALTH_OVERRIDE_FILE.parent.mkdir(parents=True, exist_ok=True)
        if not _HEALTH_OVERRIDE_FILE.exists():
            with open(_HEALTH_OVERRIDE_FILE, "w") as f:
                json.dump(template, f, indent=2)
            logger.info(f"💤 Created health override template at {_HEALTH_OVERRIDE_FILE}")


class SpotifyIntegration:
    """Spotify mood mirroring via Spotipy."""

    def __init__(self):
        self._sp = None
        if SPOTIPY_AVAILABLE:
            try:
                self._sp = spotipy.Spotify(auth_manager=SpotifyOAuth(
                    client_id=os.getenv("SPOTIFY_CLIENT_ID", ""),
                    client_secret=os.getenv("SPOTIFY_CLIENT_SECRET", ""),
                    redirect_uri=os.getenv("SPOTIFY_REDIRECT_URI", "http://localhost:8888/callback"),
                    scope="user-read-playback-state user-modify-playback-state",
                ))
            except Exception as e:
                logger.debug(f"Spotify init error: {e}")
                self._sp = None

    def get_current_mood(self) -> Dict[str, Any]:
        if self._sp:
            try:
                pb = self._sp.current_playback()
                if pb and pb.get("is_playing"):
                    track = pb["item"]
                    features = self._sp.audio_features(track["id"])[0]
                    return {
                        "is_playing": True,
                        "track": f"{track['name']} — {track['artists'][0]['name']}",
                        "energy": features.get("energy", 0.5),
                        "valence": features.get("valence", 0.5),
                        "tempo": features.get("tempo", 120),
                    }
            except Exception as e:
                logger.debug(f"Spotify playback error: {e}")
        # Fallback
        return {"is_playing": False, "track": None, "energy": 0.5, "valence": 0.5}


class NyraIntegrations:
    """Root integrations object exposed to the agent."""

    def __init__(self):
        self.health = HealthIntegration()
        self.spotify = SpotifyIntegration()
        # Create the override file template if it doesn't exist yet
        self.health.create_override_template()

    def get_spotify_mood(self) -> Dict[str, Any]:
        return self.spotify.get_current_mood()

    def get_health_stats(self) -> Dict[str, Any]:
        return self.health.get_stats()


# ── Global singleton ──────────────────────────────────────────────────────────
_integrations: Optional[NyraIntegrations] = None


def get_integrations_system() -> NyraIntegrations:
    global _integrations
    if _integrations is None:
        _integrations = NyraIntegrations()
    return _integrations
