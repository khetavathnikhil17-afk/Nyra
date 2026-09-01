from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from api.auth import get_current_user
from database.engine import get_db
from database.models import UserModel, UserProfileModel, UserSettingsModel

router = APIRouter(prefix="/api/v1/personality", tags=["personality"])


@router.get("/profile")
async def get_personality_profile(
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    profile_result = await db.execute(
        select(UserProfileModel).where(UserProfileModel.user_id == current_user.id),
    )
    profile = profile_result.scalar_one_or_none()

    settings_result = await db.execute(
        select(UserSettingsModel).where(UserSettingsModel.user_id == current_user.id),
    )
    settings = settings_result.scalar_one_or_none()

    return {
        "profile": {
            "display_name": profile.display_name if profile else None,
            "bio": profile.bio if profile else None,
            "avatar_url": profile.avatar_url if profile else None,
            "timezone": profile.timezone if profile else "UTC",
            "locale": profile.locale if profile else "en",
            "pronouns": profile.pronouns if profile else None,
        } if profile else {},
        "settings": {
            "personality_mode": settings.personality_mode if settings else "balanced",
            "response_length": settings.response_length if settings else "medium",
            "memory_enabled": settings.memory_enabled if settings else True,
            "voice_enabled": settings.voice_enabled if settings else True,
            "theme": settings.theme if settings else "dark",
        } if settings else {},
    }
