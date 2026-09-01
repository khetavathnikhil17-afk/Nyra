"""
Profile Service — User profile management.

Handles profile CRUD, preferences, and avatar management.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import UserProfileModel

logger = logging.getLogger("nyra.services.profile")


class ProfileService:
    """Manages user profiles and preferences."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_profile(self, user_id: str) -> Optional[UserProfileModel]:
        """Get a user's profile."""
        result = await self._db.execute(
            select(UserProfileModel).where(UserProfileModel.user_id == user_id),
        )
        return result.scalar_one_or_none()

    async def create_profile(
        self,
        user_id: str,
        *,
        display_name: Optional[str] = None,
        bio: Optional[str] = None,
        avatar_url: Optional[str] = None,
        timezone_str: str = "UTC",
        locale: str = "en",
    ) -> UserProfileModel:
        """Create a new profile for a user."""
        profile = UserProfileModel(
            user_id=user_id,
            display_name=display_name,
            bio=bio,
            avatar_url=avatar_url,
            timezone=timezone_str,
            locale=locale,
        )
        self._db.add(profile)
        await self._db.flush()
        logger.info("Profile created for user: %s", user_id)
        return profile

    async def get_or_create_profile(self, user_id: str) -> UserProfileModel:
        """Get existing profile or create a default one."""
        profile = await self.get_profile(user_id)
        if profile is None:
            profile = await self.create_profile(user_id)
        return profile

    async def update_profile(
        self,
        user_id: str,
        *,
        display_name: Optional[str] = None,
        bio: Optional[str] = None,
        avatar_url: Optional[str] = None,
        timezone_str: Optional[str] = None,
        locale: Optional[str] = None,
        birth_date: Optional[str] = None,
        pronouns: Optional[str] = None,
    ) -> Optional[UserProfileModel]:
        """Update profile fields."""
        profile = await self.get_or_create_profile(user_id)

        if display_name is not None:
            profile.display_name = display_name
        if bio is not None:
            profile.bio = bio
        if avatar_url is not None:
            profile.avatar_url = avatar_url
        if timezone_str is not None:
            profile.timezone = timezone_str
        if locale is not None:
            profile.locale = locale
        if birth_date is not None:
            profile.birth_date = birth_date
        if pronouns is not None:
            profile.pronouns = pronouns

        profile.updated_at = datetime.now(timezone.utc)
        await self._db.flush()
        return profile

    async def update_preferences(
        self,
        user_id: str,
        preferences: Dict[str, Any],
    ) -> Optional[UserProfileModel]:
        """Merge new preferences into existing profile preferences."""
        profile = await self.get_or_create_profile(user_id)

        if profile.preferences_json is None:
            profile.preferences_json = {}
        profile.preferences_json.update(preferences)
        profile.updated_at = datetime.now(timezone.utc)
        await self._db.flush()
        return profile

    async def get_preferences(self, user_id: str) -> Dict[str, Any]:
        """Get user preferences."""
        profile = await self.get_profile(user_id)
        if profile and profile.preferences_json:
            return profile.preferences_json
        return {}

    async def delete_profile(self, user_id: str) -> bool:
        """Delete a user's profile."""
        profile = await self.get_profile(user_id)
        if profile is None:
            return False
        await self._db.delete(profile)
        await self._db.flush()
        logger.info("Profile deleted for user: %s", user_id)
        return True

    async def get_public_profile(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Get a public-safe version of a user's profile."""
        profile = await self.get_profile(user_id)
        if profile is None:
            return None
        return {
            "display_name": profile.display_name,
            "avatar_url": profile.avatar_url,
            "bio": profile.bio,
            "pronouns": profile.pronouns,
        }
