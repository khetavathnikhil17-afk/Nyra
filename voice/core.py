"""
Nyra Voice — Voice processing pipeline for LiveKit integration.

Handles:
- STT (Speech-to-Text) via LiveKit's Google STT plugin
- TTS (Text-to-Speech) via LiveKit's Google TTS plugin
- Voice session management
- Emotional voice modulation
- Interruption handling
- Latency tracking
"""
from __future__ import annotations

import logging
import time
from typing import Any, Dict, Optional

from livekit.agents import AgentSession
from livekit.agents.stt import STT
from livekit.agents.tts import TTS

logger = logging.getLogger("nyra.voice")


class VoiceProcessor:
    """
    Manages voice I/O for Nyra's conversational pipeline.

    Integrates with LiveKit's STT/TTS plugins and provides
    Nyra-specific voice processing: emotional tone modulation,
    interruption detection, silence detection, and latency tracking.
    """

    def __init__(
        self,
        *,
        stt: Optional[STT] = None,
        tts: Optional[TTS] = None,
        session: Optional[AgentSession] = None,
    ) -> None:
        self._stt = stt
        self._tts = tts
        self._session = session
        self._ready = False
        self._latency_history: Dict[str, list] = {}
        self._interruption_count = 0
        self._silence_duration_ms = 0.0
        self._last_speech_timestamp = 0.0

    # ----------------------------------------------------------
    # Lifecycle
    # ----------------------------------------------------------

    async def initialize(self) -> None:
        """Initialize the voice processor."""
        if self._stt is not None:
            logger.info("STT engine initialized: %s", type(self._stt).__name__)
        if self._tts is not None:
            logger.info("TTS engine initialized: %s", type(self._tts).__name__)
        self._ready = True
        logger.info("VoiceProcessor initialized")

    async def shutdown(self) -> None:
        """Shut down the voice processor."""
        self._ready = False
        logger.info("VoiceProcessor shut down")

    @property
    def is_ready(self) -> bool:
        return self._ready

    # ----------------------------------------------------------
    # STT
    # ----------------------------------------------------------

    async def transcribe(
        self,
        audio_data: bytes,
        *,
        language: str = "en",
    ) -> Optional[str]:
        """
        Transcribe audio to text using the configured STT engine.

        Returns the transcribed text, or None if transcription failed.
        """
        if self._stt is None:
            logger.warning("No STT engine configured, cannot transcribe")
            return None

        start = time.perf_counter()
        try:
            result = await self._stt.transcribe(audio_data, language=language)
            elapsed = (time.perf_counter() - start) * 1000
            self._record_latency("stt", elapsed)
            logger.debug("STT transcription completed in %.1fms", elapsed)
            return result.text if hasattr(result, "text") else str(result)
        except Exception as exc:
            logger.error("STT transcription failed: %s", exc)
            return None

    # ----------------------------------------------------------
    # TTS
    # ----------------------------------------------------------

    async def speak(
        self,
        text: str,
        *,
        emotion: Optional[str] = None,
        intensity: float = 0.5,
        voice: Optional[str] = None,
    ) -> Optional[str]:
        """
        Convert text to speech using the configured TTS engine.

        Applies emotional tone modulation based on the current emotion state.
        """
        if self._tts is None:
            logger.warning("No TTS engine configured, cannot speak")
            return None

        start = time.perf_counter()
        try:
            modulated_text = self._apply_emotional_modulation(text, emotion, intensity)
            result = await self._tts.synthesize(
                modulated_text,
                voice=voice,
                emotion=emotion,
            )
            elapsed = (time.perf_counter() - start) * 1000
            self._record_latency("tts", elapsed)
            logger.debug("TTS synthesis completed in %.1fms", elapsed)
            return result.audio_url if hasattr(result, "audio_url") else str(result)
        except Exception as exc:
            logger.error("TTS synthesis failed: %s", exc)
            return None

    async def stream_speak(
        self,
        text: str,
        *,
        emotion: Optional[str] = None,
        intensity: float = 0.5,
        voice: Optional[str] = None,
    ) -> Any:
        """
        Stream text-to-speech synthesis for lower latency.

        Yields audio chunks as they become available.
        """
        if self._tts is None:
            logger.warning("No TTS engine configured, cannot stream speech")
            return

        modulated_text = self._apply_emotional_modulation(text, emotion, intensity)

        try:
            async for chunk in self._tts.synthesize_stream(
                modulated_text,
                voice=voice,
                emotion=emotion,
            ):
                yield chunk
        except Exception as exc:
            logger.error("TTS streaming failed: %s", exc)

    # ----------------------------------------------------------
    # Interruption handling
    # ----------------------------------------------------------

    def detect_interruption(
        self,
        current_speech_duration_ms: float,
        silence_before_ms: float,
    ) -> bool:
        """
        Detect if the user is interrupting Nyra's speech.

        Returns True if the user started speaking while Nyra was still talking.
        """
        if current_speech_duration_ms > 0 and self._last_speech_timestamp > 0:
            elapsed = (time.time() - self._last_speech_timestamp) * 1000
            if elapsed < current_speech_duration_ms:
                self._interruption_count += 1
                logger.debug(
                    "Interruption detected (count=%d)",
                    self._interruption_count,
                )
                return True
        return False

    def record_user_speech(self) -> None:
        """Record that the user started speaking."""
        self._last_speech_timestamp = time.time()

    # ----------------------------------------------------------
    # Silence detection
    # ----------------------------------------------------------

    def update_silence_duration(self, silence_ms: float) -> None:
        """Update the current silence duration."""
        self._silence_duration_ms = silence_ms

    def is_silence_long(self, threshold_ms: float = 3000.0) -> bool:
        """Check if silence has exceeded the given threshold."""
        return self._silence_duration_ms >= threshold_ms

    # ----------------------------------------------------------
    # Latency tracking
    # ----------------------------------------------------------

    def _record_latency(self, stage: str, latency_ms: float) -> None:
        """Record latency for a processing stage."""
        self._latency_history.setdefault(stage, [])
        self._latency_history[stage].append(latency_ms)

    def get_latency_stats(self) -> Dict[str, Any]:
        """Get latency statistics for all tracked stages."""
        stats: Dict[str, Any] = {}
        for stage, latencies in self._latency_history.items():
            if latencies:
                stats[stage] = {
                    "count": len(latencies),
                    "avg_ms": sum(latencies) / len(latencies),
                    "min_ms": min(latencies),
                    "max_ms": max(latencies),
                    "p50_ms": sorted(latencies)[len(latencies) // 2],
                    "p95_ms": sorted(latencies)[int(len(latencies) * 0.95)],
                }
        return stats

    def get_total_latency(self) -> float:
        """Get total accumulated latency across all stages."""
        return sum(
            sum(latencies) for latencies in self._latency_history.values()
        )

    # ----------------------------------------------------------
    # Emotional voice modulation
    # ----------------------------------------------------------

    def _apply_emotional_modulation(
        self,
        text: str,
        emotion: Optional[str],
        intensity: float,
    ) -> str:
        """
        Apply emotional modulation to text before TTS synthesis.

        This adjusts the text slightly based on emotional state to
        produce more natural-sounding voice output.
        """
        if not emotion or intensity < 0.2:
            return text

        emotional_markers = {
            "sad": "[soft]",
            "crying": "[tears]",
            "angry": "[firm]",
            "excited": "[energetic]",
            "playful": "[light]",
            "flirty": "[warm]",
            "needy": "[tender]",
            "anxious": "[hesitant]",
            "vulnerable": "[gentle]",
            "horny": "[slow]",
            "sleepy": "[drowsy]",
        }

        for emotion_key, marker in emotional_markers.items():
            if emotion_key in emotion.lower():
                if intensity > 0.5:
                    text = f"{marker} {text}"
                break

        return text

    # ----------------------------------------------------------
    # Serialization
    # ----------------------------------------------------------

    def to_dict(self) -> Dict[str, Any]:
        """Serialize voice processor state."""
        return {
            "ready": self._ready,
            "interruption_count": self._interruption_count,
            "silence_duration_ms": self._silence_duration_ms,
            "last_speech_timestamp": self._last_speech_timestamp,
            "latency_stats": self.get_latency_stats(),
        }

    def from_dict(self, data: Dict[str, Any]) -> None:
        """Deserialize voice processor state."""
        self._interruption_count = data.get("interruption_count", 0)
        self._silence_duration_ms = data.get("silence_duration_ms", 0.0)
        self._last_speech_timestamp = data.get("last_speech_timestamp", 0.0)