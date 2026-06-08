"""
Voice Security System for Nyra AI Girlfriend.
Handles authentication and conversation modes.
"""

import logging
import os
from datetime import datetime
from enum import Enum
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)


class SecurityLevel(Enum):
    """Security levels for the system."""

    LOCKED = "locked"
    UNVERIFIED = "unverified"
    VERIFIED = "verified"
    TRUSTED = "trusted"


class ConversationMode:
    """Manages conversation modes based on verification status."""

    def __init__(self):
        self.current_mode = "unverified"
        self.mode_history = []
        self.last_change = datetime.now()

    def set_mode(self, mode: str):
        """Set the current conversation mode."""
        self.mode_history.append(
            {
                "from": self.current_mode,
                "to": mode,
                "timestamp": datetime.now().isoformat(),
            }
        )
        self.current_mode = mode
        self.last_change = datetime.now()
        logger.info(f"Conversation mode changed to: {mode}")

    def get_mode(self) -> str:
        """Get current conversation mode."""
        return self.current_mode

    def is_verified(self) -> bool:
        """Check if currently in verified mode."""
        return self.current_mode in ["verified", "trusted"]


class VoiceSecuritySystem:
    """Main voice security system for authentication."""

    def __init__(self, user_name: str, code_name: str):
        self.user_name = user_name
        self.code_name = code_name.upper()  # e.g., "NECROMANCER"
        self.security_level = SecurityLevel.UNVERIFIED
        self.current_session_verified = False
        self.verification_attempts = 0
        self.max_attempts = 5
        self.lockout_until: Optional[datetime] = None
        self.session_start = datetime.now()

        # Voice profile (placeholder for future voice recognition)
        self.voice_profile = {
            "registered": False,
            "voice_id": None,
            "confidence_threshold": 0.85,
        }

        logger.info(f"Voice Security System initialized for {user_name}")

    def check_code(self, input_text: str) -> bool:
        """Check if input contains the security code."""
        if self.is_locked_out():
            logger.warning("System is locked out due to too many attempts")
            return False

        input_upper = input_text.upper()
        code_found = self.code_name in input_upper

        if code_found:
            self._on_successful_verification()
            return True
        else:
            self._on_failed_attempt()
            return False

    def verify_code(self, spoken_code: str) -> Dict[str, Any]:
        """Verify the spoken security code."""
        spoken_upper = spoken_code.upper().strip()

        # Direct match
        if self.code_name in spoken_upper:
            self._on_successful_verification()
            return {
                "verified": True,
                "confidence": 1.0,
                "message": "Code verified successfully!",
            }

        # Partial match check (for speech recognition errors)
        if len(self.code_name) > 4:
            partial = self.code_name[: len(self.code_name) // 2]
            if partial in spoken_upper:
                self._on_successful_verification()
                return {
                    "verified": True,
                    "confidence": 0.8,
                    "message": "Code verified with partial match",
                }

        self._on_failed_attempt()
        return {
            "verified": False,
            "confidence": 0.0,
            "message": "Code not recognized",
            "attempts_remaining": self.max_attempts - self.verification_attempts,
        }

    def _on_successful_verification(self):
        """Handle successful verification."""
        self.current_session_verified = True
        self.security_level = SecurityLevel.VERIFIED
        self.verification_attempts = 0
        logger.info(f"✅ User {self.user_name} verified successfully")

    def _on_failed_attempt(self):
        """Handle failed verification attempt."""
        self.verification_attempts += 1
        logger.warning(
            f"Failed verification attempt {self.verification_attempts}/{self.max_attempts}"
        )

        if self.verification_attempts >= self.max_attempts:
            self._lockout()

    def _lockout(self):
        """Lock out the system temporarily."""
        from datetime import timedelta

        self.lockout_until = datetime.now() + timedelta(minutes=5)
        self.security_level = SecurityLevel.LOCKED
        logger.warning(f"System locked until {self.lockout_until}")

    def is_locked_out(self) -> bool:
        """Check if system is currently locked out."""
        if self.lockout_until is None:
            return False

        if datetime.now() >= self.lockout_until:
            self.lockout_until = None
            self.verification_attempts = 0
            self.security_level = SecurityLevel.UNVERIFIED
            return False

        return True

    def is_verified(self) -> bool:
        """Check if current session is verified."""
        return self.current_session_verified

    def get_security_status(self) -> Dict[str, Any]:
        """Get current security status."""
        return {
            "level": self.security_level.value,
            "verified": self.current_session_verified,
            "attempts": self.verification_attempts,
            "locked_out": self.is_locked_out(),
            "session_duration": (datetime.now() - self.session_start).total_seconds(),
        }

    def reset_session(self):
        """Reset the security session."""
        self.current_session_verified = False
        self.security_level = SecurityLevel.UNVERIFIED
        self.verification_attempts = 0
        self.lockout_until = None
        self.session_start = datetime.now()
        logger.info("Security session reset")


class VoiceProfileManager:
    """Manages voice profiles for authentication (future feature)."""

    def __init__(self, user_name: str):
        self.user_name = user_name
        self.profiles = {}
        self.active_profile = None

    def register_voice(self, audio_samples: list) -> bool:
        """Register a new voice profile."""
        # Placeholder for voice registration
        logger.info(f"Voice registration initiated for {self.user_name}")
        return True

    def verify_voice(self, audio_sample) -> Dict[str, Any]:
        """Verify voice against registered profile."""
        # Placeholder for voice verification
        return {
            "match": False,
            "confidence": 0.0,
            "message": "Voice verification not yet implemented",
        }

    def update_profile(self, audio_sample) -> bool:
        """Update voice profile with new sample."""
        # Placeholder
        return True


# Convenience functions
def create_security_system(user_name: str, code_name: str) -> VoiceSecuritySystem:
    """Create a new voice security system instance."""
    return VoiceSecuritySystem(user_name, code_name)


def check_authorization(security: VoiceSecuritySystem, text: str) -> bool:
    """Check if text contains authorization code."""
    return security.check_code(text)
