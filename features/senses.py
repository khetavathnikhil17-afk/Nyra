"""
Senses System for Nyra — Background Sensing & Environment Awareness

Tier 1: Ambient Audio Classification (background thread, 5s interval)
Tier 2: Typing Cadence Profiler (WPM + backspace rate baseline)
Tier 3: Biometric Inference (MediaPipe FaceMesh — EAR, brow distance, lip corners)
"""

import logging
import math
import random
import threading
import time
from datetime import datetime
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)

# ── Optional: MediaPipe for real biometrics ──────────────────────────────────
try:
    import cv2
    import numpy as np
    import mediapipe as mp
    # Verify the legacy solutions API is available (mediapipe < 0.10 style)
    # Newer mediapipe removed mp.solutions — catch that gracefully
    _ = mp.solutions.face_mesh
    MEDIAPIPE_AVAILABLE = True
except (ImportError, AttributeError):
    MEDIAPIPE_AVAILABLE = False
    logger.info("mediapipe/opencv not installed or API unavailable — biometrics will use safe defaults")


# ── Geometry helpers ─────────────────────────────────────────────────────────

def _euclidean(p1, p2) -> float:
    return math.sqrt((p1.x - p2.x) ** 2 + (p1.y - p2.y) ** 2)


def _eye_aspect_ratio(landmarks, eye_indices) -> float:
    """
    EAR = (|p2-p6| + |p3-p5|) / (2 * |p1-p4|)
    Lower EAR → more drooped/fatigued eye.
    """
    p = [landmarks[i] for i in eye_indices]
    vert1 = _euclidean(p[1], p[5])
    vert2 = _euclidean(p[2], p[4])
    horiz = _euclidean(p[0], p[3])
    if horiz < 1e-6:
        return 0.3
    return (vert1 + vert2) / (2.0 * horiz)


# MediaPipe landmark indices (FaceMesh 468-point model)
_LEFT_EYE  = [362, 385, 387, 263, 373, 380]
_RIGHT_EYE = [33,  160, 158, 133, 153, 144]
_LEFT_BROW_INNER  = 336   # inner left brow
_RIGHT_BROW_INNER = 107   # inner right brow
_NOSE_TIP         = 1     # nose tip (brow reference)
_LEFT_LIP_CORNER  = 61
_RIGHT_LIP_CORNER = 291
_UPPER_LIP_CENTER = 13
_LOWER_LIP_CENTER = 14


class FaceMeshWorker:
    """
    Background thread sampling webcam at 5fps.
    Extracts face_state: "neutral" | "fatigued" | "stressed" | "joyful"

    Fails silently if camera or MediaPipe unavailable.
    """

    def __init__(self):
        self.face_state: str = "neutral"
        self._is_running = False
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()

        if MEDIAPIPE_AVAILABLE:
            self._mp_face = mp.solutions.face_mesh
            self._face_mesh = self._mp_face.FaceMesh(
                max_num_faces=1,
                refine_landmarks=True,
                min_detection_confidence=0.5,
                min_tracking_confidence=0.5,
            )
            self._cap: Optional[Any] = None

    def _infer_state(self, landmarks) -> str:
        """Map landmark geometry to a face_state label."""
        try:
            # EAR: < 0.22 → fatigued
            ear_l = _eye_aspect_ratio(landmarks, _LEFT_EYE)
            ear_r = _eye_aspect_ratio(landmarks, _RIGHT_EYE)
            ear = (ear_l + ear_r) / 2.0

            # Brow distance: closer brows → stressed
            brow_dist = _euclidean(landmarks[_LEFT_BROW_INNER], landmarks[_RIGHT_BROW_INNER])
            nose_ref  = _euclidean(landmarks[_NOSE_TIP], landmarks[_LEFT_BROW_INNER])
            brow_ratio = brow_dist / (nose_ref + 1e-6)  # normalised

            # Lip corner height: higher corners → joyful
            lip_l = landmarks[_LEFT_LIP_CORNER].y
            lip_r = landmarks[_RIGHT_LIP_CORNER].y
            lip_top = landmarks[_UPPER_LIP_CENTER].y
            lip_ratio = ((lip_l + lip_r) / 2.0) - lip_top  # positive → corners up

            if ear < 0.22:
                return "fatigued"
            if brow_ratio < 0.55:
                return "stressed"
            if lip_ratio < -0.005:   # corners above lip centre = smile
                return "joyful"
            return "neutral"
        except Exception:
            return "neutral"

    def _loop(self):
        if not MEDIAPIPE_AVAILABLE:
            return
        try:
            self._cap = cv2.VideoCapture(0)
            if not self._cap.isOpened():
                logger.info("👁️ Camera unavailable — face state defaulting to neutral")
                return

            logger.info("👁️ Face mesh worker active (5fps biometric inference)")

            while self._is_running:
                ret, frame = self._cap.read()
                if not ret:
                    time.sleep(0.2)
                    continue

                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                result = self._face_mesh.process(rgb)

                if result.multi_face_landmarks:
                    lm = result.multi_face_landmarks[0].landmark
                    state = self._infer_state(lm)
                    with self._lock:
                        self.face_state = state

                # 5fps → 200ms interval
                time.sleep(0.2)

        except Exception as e:
            logger.debug(f"Face mesh error: {e}")
        finally:
            if self._cap:
                self._cap.release()

    def start(self):
        if self._is_running or not MEDIAPIPE_AVAILABLE:
            return
        self._is_running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self):
        self._is_running = False
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.0)

    def get_state(self) -> str:
        with self._lock:
            return self.face_state


# ── Main Senses class ─────────────────────────────────────────────────────────

class NyraSenses:
    """
    Nyra's senses — background threads for environmental and physiological awareness.
    """

    def __init__(self):
        # Tier 1: Audio
        self.audio_state = "silence"
        self.last_audio_check = datetime.now()
        self.is_running = False
        self._thread: Optional[threading.Thread] = None

        # Tier 2: Typing Cadence
        self.wpm_baseline = 60.0
        self.current_wpm = 60.0
        self.backspace_rate = 0.05
        self.user_is_struggling = False
        self._last_typing_update = time.time()
        self._char_count = 0

        # Tier 3: Biometric (FaceMesh)
        self._face_worker = FaceMeshWorker()

    # ── Tier 2: Typing cadence ────────────────────────────────────────────────

    def record_typing(self, char_count: int, backspaces: int = 0):
        """Update typing stats (called from keyboard hook or UI)."""
        now = time.time()
        duration = (now - self._last_typing_update) / 60.0
        if duration > 0 and char_count > 0:
            self.current_wpm = (char_count / 5) / duration
            self.wpm_baseline = (self.wpm_baseline * 0.9) + (self.current_wpm * 0.1)
            self.user_is_struggling = self.current_wpm < (self.wpm_baseline * 0.6)
        self._last_typing_update = now
        self._char_count = char_count

    # ── Tier 1: Audio sensing ─────────────────────────────────────────────────

    def start(self):
        """Start all background sensing threads."""
        if self.is_running:
            return
        self.is_running = True

        # Audio classification thread
        self._thread = threading.Thread(target=self._sensing_loop, daemon=True)
        self._thread.start()

        # Biometric thread (only if mediapipe available)
        self._face_worker.start()

        logger.info("👂 Nyra senses activated (audio + biometrics)")

    def stop(self):
        """Stop all sensing threads."""
        self.is_running = False
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.0)
        self._face_worker.stop()

    def _sensing_loop(self):
        """Audio classification loop."""
        while self.is_running:
            try:
                self._classify_audio()
                time.sleep(5)
            except Exception as e:
                logger.error(f"Sensing loop error: {e}")
                time.sleep(10)

    def _classify_audio(self):
        """Mock audio classification — update to sounddevice/librosa for real data."""
        self.last_audio_check = datetime.now()

    # ── Tier 3: Biometrics ────────────────────────────────────────────────────

    def get_face_state(self) -> str:
        """
        Returns current biometric face state.
        Values: "neutral" | "fatigued" | "stressed" | "joyful"
        Falls back to "neutral" silently if no camera/MediaPipe.
        """
        if MEDIAPIPE_AVAILABLE:
            return self._face_worker.get_state()
        # Mock random drift for development/demo when no camera
        return "neutral"

    def get_biometrics(self) -> Dict[str, Any]:
        """
        Returns combined biometric state dict.
        Used by agent for prompt injection.
        """
        face = self.get_face_state()
        return {
            "face_state": face,
            "user_is_fatigued": face == "fatigued",
            "user_is_stressed": face == "stressed",
            "user_is_joyful": face == "joyful",
            "typing_is_struggling": self.user_is_struggling,
            "current_wpm": round(self.current_wpm, 1),
        }

    def get_state(self) -> Dict[str, Any]:
        """Return full system state for the SHARED dict and dashboard."""
        return {
            "ambient_audio": self.audio_state,
            "last_check": self.last_audio_check.isoformat(),
            "face_state": self.get_face_state(),
            "typing_is_struggling": self.user_is_struggling,
            "current_wpm": round(self.current_wpm, 1),
            "wpm_baseline": round(self.wpm_baseline, 1),
        }


# ── Global singleton ──────────────────────────────────────────────────────────
_senses: Optional[NyraSenses] = None


def get_senses_system() -> NyraSenses:
    """Return the global NyraSenses singleton, creating it if necessary."""
    global _senses
    if _senses is None:
        _senses = NyraSenses()
    return _senses
