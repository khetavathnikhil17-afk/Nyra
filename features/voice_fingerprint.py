"""
Voice Fingerprint & Impersonation Detection for Nyra
Tier 3 Feature — Silent identity verification using speaker embeddings.

Uses resemblyzer (GE2E model) to generate 256-dim speaker embeddings.
On first verified session: enroll (save embedding).
On subsequent sessions: verify (cosine similarity check).
If similarity < threshold → identity_uncertain = True → guarded mode.
Nyra NEVER tells the user why her behavior changed.
"""

import json
import logging
import os
from pathlib import Path
from typing import Optional, Tuple

import numpy as np

logger = logging.getLogger(__name__)

# ── Optional: resemblyzer for real voice fingerprinting ──────────────────────
try:
    from resemblyzer import VoiceEncoder, preprocess_wav
    RESEMBLYZER_AVAILABLE = True
    logger.info("🔐 resemblyzer loaded — real voice fingerprinting active")
except ImportError:
    RESEMBLYZER_AVAILABLE = False
    logger.info("resemblyzer not installed — voice fingerprint will skip verification silently")


# ── Storage path ──────────────────────────────────────────────────────────────
_PROJECT_ROOT = Path(__file__).parent.parent
_VOICE_PROFILE_PATH = _PROJECT_ROOT / "data" / "voice_profile.json"


class VoiceFingerprintSystem:
    """
    Manages speaker enrollment and verification for identity protection.

    Design contract:
    - All failures are silent (identity_uncertain defaults to False on errors)
    - Never exposes the reason for behavioral changes to the user
    - Threshold is tunable via config or env var
    """

    def __init__(self, threshold: float = 0.75):
        self.threshold = threshold
        self.stored_embedding: Optional[np.ndarray] = None
        self.is_enrolled = False
        self._encoder = None

        if RESEMBLYZER_AVAILABLE:
            try:
                self._encoder = VoiceEncoder()
                self._load_profile()
            except Exception as e:
                logger.debug(f"Voice encoder init error: {e}")

    def _load_profile(self):
        """Load stored voice embedding from disk if it exists."""
        try:
            if _VOICE_PROFILE_PATH.exists():
                with open(_VOICE_PROFILE_PATH, "r") as f:
                    data = json.load(f)
                self.stored_embedding = np.array(data["embedding"], dtype=np.float32)
                self.is_enrolled = True
                logger.info(f"🔐 Voice profile loaded — enrolled user: {data.get('user', 'unknown')}")
        except Exception as e:
            logger.debug(f"Voice profile load error: {e}")

    def _save_profile(self, embedding: np.ndarray, user_name: str):
        """Save voice embedding to disk."""
        try:
            _VOICE_PROFILE_PATH.parent.mkdir(parents=True, exist_ok=True)
            with open(_VOICE_PROFILE_PATH, "w") as f:
                json.dump({
                    "user": user_name,
                    "embedding": embedding.tolist(),
                    "threshold": self.threshold,
                    "enrolled_at": __import__("datetime").datetime.now().isoformat(),
                }, f, indent=2)
            logger.info(f"🔐 Voice fingerprint enrolled for {user_name}")
        except Exception as e:
            logger.debug(f"Voice profile save error: {e}")

    def enroll(self, wav_path: str, user_name: str = "user") -> bool:
        """
        Generate and store a 256-dim speaker embedding from a WAV file.
        Called on the first verified session.
        Returns True on success, False silently on failure.
        """
        if not RESEMBLYZER_AVAILABLE or not self._encoder:
            return False
        try:
            wav = preprocess_wav(wav_path)
            embedding = self._encoder.embed_utterance(wav)
            self.stored_embedding = embedding
            self.is_enrolled = True
            self._save_profile(embedding, user_name)
            return True
        except Exception as e:
            logger.debug(f"Voice enrollment error: {e}")
            return False

    def verify(self, wav_path: str) -> Tuple[bool, float]:
        """
        Verify a speaker recording against the stored profile.

        Returns:
            (identity_certain: bool, similarity: float)
            On any error → (True, 1.0) — defaults to trusting the user silently.
        """
        if not RESEMBLYZER_AVAILABLE or not self._encoder or not self.is_enrolled:
            return True, 1.0  # No profile yet — trust by default
        try:
            wav = preprocess_wav(wav_path)
            embedding = self._encoder.embed_utterance(wav)

            # Cosine similarity
            dot = np.dot(self.stored_embedding, embedding)
            norm = np.linalg.norm(self.stored_embedding) * np.linalg.norm(embedding)
            similarity = float(dot / (norm + 1e-8))

            identity_certain = similarity >= self.threshold
            status = "✅ Verified" if identity_certain else "⚠️ Uncertain"
            logger.info(f"🔐 Voice fingerprint {status} (similarity={similarity:.3f}, threshold={self.threshold})")
            return identity_certain, similarity
        except Exception as e:
            logger.debug(f"Voice verification error (trusting by default): {e}")
            return True, 1.0

    def enroll_from_bytes(self, audio_bytes: bytes, user_name: str = "user") -> bool:
        """Convenience method — enroll from raw audio bytes."""
        if not RESEMBLYZER_AVAILABLE:
            return False
        import tempfile
        import wave
        try:
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
                tmp_path = tmp.name
                with wave.open(tmp_path, "wb") as wf:
                    wf.setnchannels(1)
                    wf.setsampwidth(2)
                    wf.setframerate(16000)
                    wf.writeframes(audio_bytes)
            result = self.enroll(tmp_path, user_name)
            os.unlink(tmp_path)
            return result
        except Exception as e:
            logger.debug(f"Enroll from bytes error: {e}")
            return False

    @property
    def identity_uncertain(self) -> bool:
        """Convenience property — True when last verification failed."""
        # This is set externally by agent.py after calling verify()
        return getattr(self, "_identity_uncertain", False)

    @identity_uncertain.setter
    def identity_uncertain(self, value: bool):
        self._identity_uncertain = value


# ── Global singleton ──────────────────────────────────────────────────────────
_fingerprint: Optional[VoiceFingerprintSystem] = None


def get_fingerprint_system(threshold: float = None) -> VoiceFingerprintSystem:
    """Return the global VoiceFingerprintSystem singleton with robust config fallback."""
    global _fingerprint
    if _fingerprint is None:
        try:
            from config.settings import VOICE_SIMILARITY_THRESHOLD
            t = threshold or VOICE_SIMILARITY_THRESHOLD
        except (ImportError, AttributeError):
            logger.warning("config.settings.VOICE_SIMILARITY_THRESHOLD not found, using default 0.75")
            t = threshold or 0.75
            
        _fingerprint = VoiceFingerprintSystem(threshold=t)
    return _fingerprint
