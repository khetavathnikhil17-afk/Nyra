"""
Settings Service — Centralized user settings management.

Handles voice, appearance, privacy, AI behavior,
notifications, and developer option settings.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import UserSettingsModel

logger = logging.getLogger("nyra.services.settings")

# Default settings
DEFAULT_SETTINGS = {
    "voice_enabled": True,
    "voice_speed": 1.0,
    "voice_pitch": 1.0,
    "theme": "dark",
    "accent_color": "#7C3AED",
    "font_size": "medium",
    "data_collection": True,
    "analytics_enabled": True,
    "profile_visibility": "private",
    "personality_mode": "balanced",
    "response_length": "medium",
    "memory_enabled": True,
    "push_enabled": True,
    "email_enabled": False,
    "in_app_enabled": True,
    "api_access": False,
    "debug_mode": False,
}


class SettingsService:
    """Manages user settings with type-safe getters/setters."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_settings(
        self,
        user_id: str,
    ) -> UserSettingsModel:
        """Get or create user settings."""
        result = await self._db.execute(
            select(UserSettingsModel).where(
                UserSettingsModel.user_id == user_id,
            ),
        )
        settings = result.scalar_one_or_none()
        if settings is None:
            settings = UserSettingsModel(user_id=user_id)
            self._db.add(settings)
            await self._db.flush()
        return settings

    async def update_settings(
        self,
        user_id: str,
        settings_data: Dict[str, Any],
    ) -> UserSettingsModel:
        """Update multiple settings at once."""
        settings = await self.get_settings(user_id)

        for key, value in settings_data.items():
            if hasattr(settings, key) and key not in (
                "id", "user_id", "created_at", "updated_at",
            ):
                setattr(settings, key, value)

        settings.updated_at = datetime.now(timezone.utc)
        await self._db.flush()
        return settings

    async def get_setting(
        self,
        user_id: str,
        key: str,
    ) -> Any:
        """Get a single setting value."""
        settings = await self.get_settings(user_id)
        return getattr(settings, key, None)

    async def set_setting(
        self,
        user_id: str,
        key: str,
        value: Any,
    ) -> Any:
        """Set a single setting value."""
        settings = await self.get_settings(user_id)
        if hasattr(settings, key) and key not in (
            "id", "user_id", "created_at", "updated_at",
        ):
            setattr(settings, key, value)
            settings.updated_at = datetime.now(timezone.utc)
            await self._db.flush()
            return value
        return None

    async def reset_settings(self, user_id: str) -> UserSettingsModel:
        """Reset all settings to defaults."""
        settings = await self.get_settings(user_id)
        for key, default_value in DEFAULT_SETTINGS.items():
            if hasattr(settings, key):
                setattr(settings, key, default_value)
        settings.updated_at = datetime.now(timezone.utc)
        await self._db.flush()
        return settings

    async def get_voice_settings(
        self,
        user_id: str,
    ) -> Dict[str, Any]:
        """Get voice-specific settings."""
        settings = await self.get_settings(user_id)
        return {
            "voice_enabled": settings.voice_enabled,
            "voice_speed": settings.voice_speed,
            "voice_pitch": settings.voice_pitch,
            "voice_id": settings.voice_id,
        }

    async def get_appearance_settings(
        self,
        user_id: str,
    ) -> Dict[str, Any]:
        """Get appearance-specific settings."""
        settings = await self.get_settings(user_id)
        return {
            "theme": settings.theme,
            "accent_color": settings.accent_color,
            "font_size": settings.font_size,
        }

    async def get_privacy_settings(
        self,
        user_id: str,
    ) -> Dict[str, Any]:
        """Get privacy-specific settings."""
        settings = await self.get_settings(user_id)
        return {
            "data_collection": settings.data_collection,
            "analytics_enabled": settings.analytics_enabled,
            "profile_visibility": settings.profile_visibility,
        }

    async def get_ai_behavior_settings(
        self,
        user_id: str,
    ) -> Dict[str, Any]:
        """Get AI behavior settings."""
        settings = await self.get_settings(user_id)
        return {
            "personality_mode": settings.personality_mode,
            "response_length": settings.response_length,
            "memory_enabled": settings.memory_enabled,
        }

    async def get_notification_settings(
        self,
        user_id: str,
    ) -> Dict[str, Any]:
        """Get notification settings."""
        settings = await self.get_settings(user_id)
        return {
            "push_enabled": settings.push_enabled,
            "email_enabled": settings.email_enabled,
            "in_app_enabled": settings.in_app_enabled,
            "quiet_hours_start": settings.quiet_hours_start,
            "quiet_hours_end": settings.quiet_hours_end,
        }

    async def get_developer_settings(
        self,
        user_id: str,
    ) -> Dict[str, Any]:
        """Get developer settings."""
        settings = await self.get_settings(user_id)
        return {
            "api_access": settings.api_access,
            "debug_mode": settings.debug_mode,
        }

    async def is_quiet_hours(self, user_id: str) -> bool:
        """Check if current time is within user's quiet hours."""
        from datetime import datetime as dt
        settings = await self.get_settings(user_id)
        if not settings.quiet_hours_start or not settings.quiet_hours_end:
            return False

        now = dt.now(timezone.utc)
        current_minutes = now.hour * 60 + now.minute

        start_parts = settings.quiet_hours_start.split(":")
        end_parts = settings.quiet_hours_end.split(":")
        start_minutes = int(start_parts[0]) * 60 + int(start_parts[1])
        end_minutes = int(end_parts[0]) * 60 + int(end_parts[1])

        if start_minutes <= end_minutes:
            return start_minutes <= current_minutes <= end_minutes
        else:
            # Crosses midnight
            return current_minutes >= start_minutes or current_minutes <= end_minutes
