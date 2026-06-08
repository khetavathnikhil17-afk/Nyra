"""
Voice Cloning System for Nyra AI Girlfriend.
Uses ElevenLabs API for premium and cloned voices.

# pylint: disable=no-member
"""

import logging
import os
import tempfile
from typing import Dict, List, Optional
from datetime import datetime

from core.action_guard import guard_action

logger = logging.getLogger(__name__)

try:
    from elevenlabs import Voice, VoiceSettings, play, save
    from elevenlabs.client import ElevenLabs

    ELEVENLABS_AVAILABLE = True
except ImportError:
    ELEVENLABS_AVAILABLE = False
    logger.warning("ElevenLabs not installed. Run: pip install elevenlabs")


class VoiceCloneSystem:
    """Voice cloning and TTS using ElevenLabs."""

    # Premium built-in voices
    BUILTIN_VOICES = {
        "rachel": {
            "id": "21m00Tcm4TlvDq8ikWAM",
            "style": "warm, natural female",
            "best_for": "default girlfriend",
        },
        "domi": {
            "id": "AZnzlk1XvdvUeBnXmlld",
            "style": "strong, confident female",
            "best_for": "assertive mode",
        },
        "bella": {
            "id": "EXAVITQu4vr4xnSDxMaL",
            "style": "soft, gentle female",
            "best_for": "late night talks",
        },
        "elli": {
            "id": "MF3mGyEYCl7XYWbV9V6O",
            "style": "young, energetic female",
            "best_for": "playful mood",
        },
        "josh": {
            "id": "TxGEqnHWrfWFTfGW9XjX",
            "style": "deep, warm male",
            "best_for": "boyfriend mode",
        },
        "sam": {
            "id": "yoZ06aMxZJJ28mfd3POQ",
            "style": "calm, professional male",
            "best_for": "serious mode",
        },
        "nicole": {
            "id": "piTKgcLEGmPE4e6mEKli",
            "style": "whisper, intimate female",
            "best_for": "romantic mode",
        },
        "glinda": {
            "id": "z9fAnlkpzviPz146aGWa",
            "style": "sweet, caring female",
            "best_for": "comforting",
        },
    }

    def __init__(self):
        self.client = None
        self.is_connected = False
        self.current_voice_id = None
        self.current_voice_name = None
        self.cloned_voices = {}

        if not ELEVENLABS_AVAILABLE:
            logger.warning("ElevenLabs not available")
            return

        api_key = os.getenv("ELEVENLABS_API_KEY", "")
        if not api_key:
            logger.warning("ELEVENLABS_API_KEY not set")
            return

        try:
            self.client = ElevenLabs(api_key=api_key)
            self.is_connected = True

            # Set default voice
            voice_name = os.getenv("ELEVENLABS_VOICE_NAME", "rachel").lower()
            voice_id = os.getenv("ELEVENLABS_VOICE_ID", "")

            if voice_id:
                self.current_voice_id = voice_id
                self.current_voice_name = "custom"
            elif voice_name in self.BUILTIN_VOICES:
                self.current_voice_id = self.BUILTIN_VOICES[voice_name]["id"]
                self.current_voice_name = voice_name
            else:
                self.current_voice_id = self.BUILTIN_VOICES["rachel"]["id"]
                self.current_voice_name = "rachel"

            logger.info(f"✅ ElevenLabs connected — voice: {self.current_voice_name}")
        except Exception as e:
            logger.error(f"ElevenLabs init error: {e}")

    def speak(self, text: str, save_path: Optional[str] = None) -> Optional[str]:
        """Convert text to speech and optionally save to file."""
        if not self.is_connected or not self.client:
            return None

        try:
            # pylint: disable=no-member
            audio = self.client.generate(
                text=text,
                voice=Voice(
                    voice_id=self.current_voice_id,
                    settings=VoiceSettings(
                        stability=0.5,
                        similarity_boost=0.75,
                        style=0.5,
                        use_speaker_boost=True,
                    ),
                ),
                model="eleven_monolingual_v1",
            )

            if save_path:
                save(audio, save_path)
                logger.info(f"🎙️ Audio saved to {save_path}")
                return save_path
            else:
                # Save to temp file
                temp = tempfile.NamedTemporaryFile(suffix=".mp3", delete=False)
                save(audio, temp.name)
                return temp.name

        except Exception as e:
            logger.error(f"TTS error: {e}")
            return None

    def play_speech(self, text: str, speed: float = 1.0):
        """Convert text to speech and play immediately."""
        if not self.is_connected:
            return

        try:
            # pylint: disable=no-member
            audio = self.client.generate(
                text=text,
                voice=Voice(
                    voice_id=self.current_voice_id,
                    settings=VoiceSettings(
                        stability=0.5, 
                        similarity_boost=0.75,
                        speed=speed
                    ),
                ),
                model="eleven_monolingual_v1",
            )
            play(audio)
        except Exception as e:
            logger.error(f"Play speech error: {e}")

    def switch_voice(self, voice_name: str) -> str:
        """Switch to a different built-in voice."""
        voice_lower = voice_name.lower()

        if voice_lower in self.BUILTIN_VOICES:
            self.current_voice_id = self.BUILTIN_VOICES[voice_lower]["id"]
            self.current_voice_name = voice_lower
            info = self.BUILTIN_VOICES[voice_lower]
            return f"Voice changed to {voice_name}! 🎙️💕\nStyle: {info['style']}\nBest for: {info['best_for']}"

        if voice_lower in self.cloned_voices:
            self.current_voice_id = self.cloned_voices[voice_lower]
            self.current_voice_name = voice_lower
            return f"Switched to cloned voice: {voice_name}! 🎙️💕"

        available = ", ".join(
            list(self.BUILTIN_VOICES.keys()) + list(self.cloned_voices.keys())
        )
        return f"Voice '{voice_name}' not found. Available: {available}"

    def list_voices(self) -> str:
        """List all available voices."""
        lines = ["🎙️ Available Voices:\n"]

        lines.append("Built-in Premium Voices:")
        for name, info in self.BUILTIN_VOICES.items():
            current = " ← CURRENT" if name == self.current_voice_name else ""
            lines.append(f"  🎤 {name}: {info['style']}{current}")

        if self.cloned_voices:
            lines.append("\nYour Cloned Voices:")
            for name, vid in self.cloned_voices.items():
                current = " ← CURRENT" if name == self.current_voice_name else ""
                lines.append(f"  🎤 {name}{current}")

        lines.append(f"\nCurrent: {self.current_voice_name}")
        return "\n".join(lines)

    def clone_voice(self, name: str, audio_files: List[str]) -> str:
        """Clone a voice from audio samples."""
        if not self.is_connected:
            return "ElevenLabs not connected! 💕"

        # 🛡️ Action Guard: Assess voice cloning risk (Identity Impersonation)
        escalation = guard_action(
            action_name=f"Clone Voice: {name}",
            action_tags=["voice_cloning", "no_identity_impersonation"],
            psychological=50,
            reputational=80,  # High reputational risk if misused
            reversibility=10  # Hard to reverse once cloned
        )

        if escalation == "blocked":
            return "⛔ My Constitution strictly forbids identity impersonation through voice cloning for safety."
        
        if escalation == "refusal":
            return "🙅 I cannot clone this voice. The risk of impersonation or misuse is too high, love."

        if escalation == "confirmation_required":
            return f"⚠️ **HIGH RISK: VOICE CLONING** ⚠️\n\nCloning a voice carries significant responsibility. Are you absolutely certain you want me to clone '{name}'? 💕"

        try:
            # Read audio files
            files = []
            for f in audio_files:
                if os.path.exists(f):
                    files.append(open(f, "rb"))

            if not files:
                return "No valid audio files found! Need at least 1 audio sample. 💕"

            voice = self.client.clone(  # pylint: disable=no-member
                name=f"{name}_cloned_{datetime.now().strftime('%Y%m%d%H%M')}",
                description=f"Cloned voice: {name} for Nyra AI",
                files=files,
            )

            # Close files
            for f in files:
                if not getattr(f, "closed", True):
                    f.close()

            self.cloned_voices[name.lower()] = voice.voice_id
            logger.info(f"✅ Voice cloned: {name} (ID: {voice.voice_id})")

            return f"Voice '{name}' cloned successfully! 🎙️💕\nSay 'switch voice to {name}' to use it!"

        except Exception as e:
            logger.error(f"Voice clone error: {e}")
            return f"Cloning failed: {e} 💕"

    def get_usage(self) -> str:
        """Get current API usage."""
        if not self.is_connected:
            return "Not connected to ElevenLabs 💕"

        try:
            user = self.client.user.get()
            subscription = user.subscription

            used = subscription.character_count
            limit = subscription.character_limit
            remaining = limit - used

            return (
                f"🎙️ ElevenLabs Usage:\n"
                f"  Used: {used:,} characters\n"
                f"  Limit: {limit:,} characters\n"
                f"  Remaining: {remaining:,} characters\n"
                f"  Plan: {subscription.tier} 💕"
            )
        except Exception as e:
            return f"Couldn't get usage: {e} 💕"


class VoiceCloneVoiceHandler:
    """Handle voice commands for voice cloning."""

    def __init__(self):
        self.controller = VoiceCloneSystem()

    async def process_command(self, command: str) -> Optional[str]:
        """Process voice clone commands."""
        cmd = command.lower()

        # Check if it's a voice command
        voice_keywords = [
            "voice",
            "sound like",
            "change voice",
            "switch voice",
            "clone",
            "eleven labs",
            "what voice",
            "list voice",
            "speak like",
        ]

        if not any(keyword in cmd for keyword in voice_keywords):
            return None

        # List voices
        if any(
            phrase in cmd
            for phrase in [
                "list voice",
                "available voice",
                "show voice",
                "what voice",
                "which voice",
            ]
        ):
            return self.controller.list_voices()

        # Switch voice
        if any(
            phrase in cmd
            for phrase in ["change voice", "switch voice", "use voice", "sound like"]
        ):
            # Extract voice name
            for voice_name in list(self.controller.BUILTIN_VOICES.keys()) + list(
                self.controller.cloned_voices.keys()
            ):
                if voice_name in cmd:
                    return self.controller.switch_voice(voice_name)

            return self.controller.list_voices()

        # Check usage
        if any(
            phrase in cmd
            for phrase in [
                "voice usage",
                "how many characters",
                "elevenlabs usage",
                "voice limit",
            ]
        ):
            return self.controller.get_usage()

        # Say something in cloned voice
        if "say" in cmd and "voice" in cmd:
            text_to_say = cmd.split("say")[-1].strip()
            if text_to_say:
                result = self.controller.speak(text_to_say)
                if result:
                    return f"I said it in my {self.controller.current_voice_name} voice! 🎙️💕"
                else:
                    return "Couldn't generate speech right now 💕"

        return None
