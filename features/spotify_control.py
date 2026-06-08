"""
Spotify Control for Nyra AI Girlfriend.
Voice-activated music control.
"""

import logging
import os
import random
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

try:
    import spotipy
    from spotipy.oauth2 import SpotifyOAuth

    SPOTIFY_AVAILABLE = True
except ImportError:
    SPOTIFY_AVAILABLE = False
    logger.warning("Spotipy not installed. Run: pip install spotipy")


class SpotifyController:
    """Control Spotify with voice commands through Nyra."""

    def __init__(self):
        self.sp = None
        self.is_connected = False
        self.current_mood = "neutral"

        if not SPOTIFY_AVAILABLE:
            logger.warning("Spotify not available - spotipy not installed")
            return

        client_id = os.getenv("SPOTIFY_CLIENT_ID", "")
        client_secret = os.getenv("SPOTIFY_CLIENT_SECRET", "")
        redirect_uri = os.getenv(
            "SPOTIFY_REDIRECT_URI", "http://localhost:8888/callback"
        )

        if not client_id or not client_secret:
            logger.warning("Spotify credentials not set in .env")
            return

        try:
            self.sp = spotipy.Spotify(
                auth_manager=SpotifyOAuth(
                    client_id=client_id,
                    client_secret=client_secret,
                    redirect_uri=redirect_uri,
                    scope="user-modify-playback-state user-read-playback-state user-read-currently-playing playlist-read-private user-library-read",
                    cache_path=".spotify_cache",
                    open_browser=True,
                )
            )
            self.is_connected = True
            logger.info("✅ Spotify connected successfully")
        except Exception as e:
            logger.error(f"Spotify connection failed: {e}")
            self.is_connected = False

    def _check_connection(self) -> str:
        """Check if Spotify is connected."""
        if not SPOTIFY_AVAILABLE:
            return "Spotify isn't installed, baby! Run: pip install spotipy 💕"
        if not self.is_connected or not self.sp:
            return (
                "I'm not connected to Spotify yet, love! Check your .env credentials 💕"
            )
        return ""

    # ==================== PLAYBACK CONTROLS ====================

    def play(self) -> str:
        """Resume playback."""
        error = self._check_connection()
        if error:
            return error

        try:
            self.sp.start_playback()
            return "Playing music for you! 🎵💕"
        except spotipy.exceptions.SpotifyException as e:
            if "NO_ACTIVE_DEVICE" in str(e):
                return (
                    "Open Spotify on your device first, baby! Then I can control it 💕"
                )
            return f"Couldn't play: {e} 💕"
        except Exception as e:
            return f"Something went wrong: {e} 💕"

    def pause(self) -> str:
        """Pause playback."""
        error = self._check_connection()
        if error:
            return error

        try:
            self.sp.pause_playback()
            return "Music paused! 🎵💕"
        except Exception as e:
            return f"Couldn't pause: {e} 💕"

    def next_track(self) -> str:
        """Skip to next track."""
        error = self._check_connection()
        if error:
            return error

        try:
            self.sp.next_track()
            # Get new track info
            import time

            time.sleep(0.5)
            current = self.get_current_track()
            return f"Skipped! Now playing: {current} 🎵💕"
        except Exception as e:
            return f"Couldn't skip: {e} 💕"

    def previous_track(self) -> str:
        """Go to previous track."""
        error = self._check_connection()
        if error:
            return error

        try:
            self.sp.previous_track()
            import time

            time.sleep(0.5)
            current = self.get_current_track()
            return f"Going back! Now playing: {current} 🎵💕"
        except Exception as e:
            return f"Couldn't go back: {e} 💕"

    def set_volume(self, level: int) -> str:
        """Set Spotify volume (0-100)."""
        error = self._check_connection()
        if error:
            return error

        level = max(0, min(100, level))
        try:
            self.sp.volume(level)
            return f"Spotify volume set to {level}%! 🔊💕"
        except Exception as e:
            return f"Couldn't change volume: {e} 💕"

    def shuffle(self, state: bool = True) -> str:
        """Toggle shuffle."""
        error = self._check_connection()
        if error:
            return error

        try:
            self.sp.shuffle(state)
            status = "on" if state else "off"
            return f"Shuffle {status}! 🔀💕"
        except Exception as e:
            return f"Couldn't toggle shuffle: {e} 💕"

    def repeat(self, state: str = "track") -> str:
        """Set repeat mode: track, context, off."""
        error = self._check_connection()
        if error:
            return error

        try:
            self.sp.repeat(state)
            return f"Repeat set to: {state}! 🔁💕"
        except Exception as e:
            return f"Couldn't set repeat: {e} 💕"

    # ==================== TRACK INFO ====================

    def get_current_track(self) -> str:
        """Get currently playing track info."""
        error = self._check_connection()
        if error:
            return error

        try:
            current = self.sp.current_playback()
            if not current or not current.get("item"):
                return "Nothing is playing right now! Want me to put something on? 🎵💕"

            track = current["item"]
            name = track["name"]
            artist = ", ".join([a["name"] for a in track["artists"]])
            album = track["album"]["name"]
            is_playing = current["is_playing"]

            status = "Playing" if is_playing else "Paused"
            return f"{status}: {name} by {artist} (Album: {album}) 🎵"
        except Exception as e:
            return f"Couldn't get track info: {e} 💕"

    # ==================== SEARCH & PLAY ====================

    def play_song(self, query: str) -> str:
        """Search and play a specific song."""
        error = self._check_connection()
        if error:
            return error

        try:
            results = self.sp.search(q=query, type="track", limit=1)
            tracks = results.get("tracks", {}).get("items", [])

            if not tracks:
                return f"Couldn't find '{query}' on Spotify, baby! Try a different name? 💕"

            track = tracks[0]
            name = track["name"]
            artist = track["artists"][0]["name"]
            uri = track["uri"]

            self.sp.start_playback(uris=[uri])
            return f"Playing '{name}' by {artist} for you! 🎵💕"
        except spotipy.exceptions.SpotifyException as e:
            if "NO_ACTIVE_DEVICE" in str(e):
                return "Open Spotify on your device first! 💕"
            return f"Couldn't play: {e} 💕"
        except Exception as e:
            return f"Couldn't play song: {e} 💕"

    def play_artist(self, artist_name: str) -> str:
        """Play music by a specific artist."""
        error = self._check_connection()
        if error:
            return error

        try:
            results = self.sp.search(q=f"artist:{artist_name}", type="artist", limit=1)
            artists = results.get("artists", {}).get("items", [])

            if not artists:
                return f"Couldn't find artist '{artist_name}' 💕"

            artist = artists[0]
            uri = artist["uri"]
            name = artist["name"]

            self.sp.start_playback(context_uri=uri)
            return f"Playing music by {name}! 🎵💕"
        except Exception as e:
            return f"Couldn't play artist: {e} 💕"

    def play_playlist(self, query: str) -> str:
        """Search and play a playlist."""
        error = self._check_connection()
        if error:
            return error

        try:
            results = self.sp.search(q=query, type="playlist", limit=1)
            playlists = results.get("playlists", {}).get("items", [])

            if not playlists:
                return f"Couldn't find playlist '{query}' 💕"

            playlist = playlists[0]
            uri = playlist["uri"]
            name = playlist["name"]

            self.sp.start_playback(context_uri=uri)
            return f"Playing playlist: {name}! 🎵💕"
        except Exception as e:
            return f"Couldn't play playlist: {e} 💕"

    # ==================== MOOD-BASED PLAYLISTS ====================

    def play_mood(self, mood: str) -> str:
        """Play music based on mood."""
        error = self._check_connection()
        if error:
            return error

        mood_playlists = {
            "happy": ["happy hits", "feel good", "good vibes"],
            "sad": ["sad songs", "melancholy", "crying songs"],
            "chill": ["chill vibes", "lo-fi beats", "chill hits"],
            "romantic": ["love songs", "romantic", "slow dance"],
            "energetic": ["workout", "pump up", "high energy"],
            "focus": ["focus", "deep focus", "concentration"],
            "sleep": ["sleep", "calm", "peaceful piano"],
            "study": ["study music", "lo-fi study", "ambient study"],
            "party": ["party hits", "dance pop", "club bangers"],
            "angry": ["rock", "metal", "rage"],
            "nostalgic": ["throwback", "nostalgia", "2000s hits"],
        }

        mood_lower = mood.lower()

        # Find matching mood
        playlist_queries = None
        for mood_key, queries in mood_playlists.items():
            if mood_key in mood_lower:
                playlist_queries = queries
                break

        if not playlist_queries:
            playlist_queries = ["chill vibes"]

        query = random.choice(playlist_queries)
        result = self.play_playlist(query)
        return f"Setting the mood to '{mood}'! {result}"

    # ==================== USER'S LIBRARY ====================

    def get_recently_played(self) -> str:
        """Get recently played tracks."""
        error = self._check_connection()
        if error:
            return error

        try:
            recent = self.sp.current_user_recently_played(limit=5)
            tracks = recent.get("items", [])

            if not tracks:
                return "No recent tracks found! 💕"

            lines = ["Your recently played songs: 🎵💕\n"]
            for i, item in enumerate(tracks, 1):
                track = item["track"]
                name = track["name"]
                artist = track["artists"][0]["name"]
                lines.append(f"  {i}. {name} — {artist}")

            return "\n".join(lines)
        except Exception as e:
            return f"Couldn't get recent tracks: {e} 💕"


class SpotifyVoiceHandler:
    """Handle voice commands for Spotify."""

    def __init__(self):
        self.controller = SpotifyController()

    async def process_command(self, command: str) -> Optional[str]:
        """Process a voice command for Spotify."""
        cmd = command.lower()

        # Check if it's a music command
        music_keywords = [
            "play",
            "pause",
            "stop",
            "music",
            "song",
            "spotify",
            "next",
            "skip",
            "previous",
            "back",
            "shuffle",
            "repeat",
            "what's playing",
            "currently playing",
            "volume",
            "mood",
            "playlist",
            "artist",
            "chill",
            "romantic",
            "sad music",
            "happy music",
            "focus music",
            "study music",
            "sleep music",
        ]

        if not any(keyword in cmd for keyword in music_keywords):
            return None

        # Pause / Stop
        if any(
            phrase in cmd
            for phrase in ["pause music", "stop music", "pause spotify", "stop playing"]
        ):
            return self.controller.pause()

        # Resume
        if cmd.strip() in ["play", "resume", "continue", "play music"]:
            return self.controller.play()

        # Next track
        if any(
            phrase in cmd for phrase in ["next song", "skip", "next track", "skip song"]
        ):
            return self.controller.next_track()

        # Previous track
        if any(
            phrase in cmd
            for phrase in ["previous song", "go back", "previous track", "last song"]
        ):
            return self.controller.previous_track()

        # What's playing
        if any(
            phrase in cmd
            for phrase in [
                "what's playing",
                "currently playing",
                "what song",
                "what is this song",
            ]
        ):
            return self.controller.get_current_track()

        # Recently played
        if any(
            phrase in cmd
            for phrase in ["recently played", "recent songs", "what did i listen"]
        ):
            return self.controller.get_recently_played()

        # Shuffle
        if "shuffle" in cmd:
            state = "off" not in cmd
            return self.controller.shuffle(state)

        # Repeat
        if "repeat" in cmd:
            if "off" in cmd:
                return self.controller.repeat("off")
            elif "song" in cmd or "track" in cmd:
                return self.controller.repeat("track")
            else:
                return self.controller.repeat("context")

        # Mood-based
        mood_triggers = {
            "chill": "chill",
            "relax": "chill",
            "calm": "chill",
            "romantic": "romantic",
            "love song": "romantic",
            "sad": "sad",
            "happy": "happy",
            "upbeat": "happy",
            "focus": "focus",
            "concentrate": "focus",
            "study": "study",
            "sleep": "sleep",
            "party": "party",
            "dance": "party",
            "workout": "energetic",
            "exercise": "energetic",
            "pump": "energetic",
            "angry": "angry",
            "rage": "angry",
            "nostalgic": "nostalgic",
            "throwback": "nostalgic",
        }

        for trigger, mood in mood_triggers.items():
            if trigger in cmd:
                return self.controller.play_mood(mood)

        # Play specific song
        if "play" in cmd:
            # Extract song/artist name
            query = cmd
            for remove in [
                "play",
                "on spotify",
                "for me",
                "please",
                "can you",
                "put on",
                "the song",
                "song",
            ]:
                query = query.replace(remove, "")
            query = query.strip()

            if query:
                # Check if they said "by" (artist)
                if " by " in query:
                    return self.controller.play_song(query)
                else:
                    return self.controller.play_song(query)

        return None
