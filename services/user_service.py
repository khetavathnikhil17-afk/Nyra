"""
User Service — Core user management operations.

Handles CRUD, account deletion, data export, and user queries.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import (
    UserModel,
    UserProfileModel,
    UserSettingsModel,
    ConversationModel,
    FileUploadModel,
    NotificationModel,
    AuditLogModel,
)

logger = logging.getLogger("nyra.services.user")


class UserService:
    """Manages user lifecycle: lookup, update, deletion, export."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_user(self, user_id: str) -> Optional[UserModel]:
        """Get a user by ID."""
        result = await self._db.execute(
            select(UserModel).where(UserModel.id == user_id),
        )
        return result.scalar_one_or_none()

    async def get_user_by_email(self, email: str) -> Optional[UserModel]:
        """Get a user by email."""
        result = await self._db.execute(
            select(UserModel).where(UserModel.email == email),
        )
        return result.scalar_one_or_none()

    async def get_user_by_username(self, username: str) -> Optional[UserModel]:
        """Get a user by username."""
        result = await self._db.execute(
            select(UserModel).where(UserModel.username == username),
        )
        return result.scalar_one_or_none()

    async def list_users(
        self,
        *,
        offset: int = 0,
        limit: int = 50,
        is_active: Optional[bool] = None,
    ) -> List[UserModel]:
        """List users with pagination."""
        stmt = select(UserModel)
        if is_active is not None:
            stmt = stmt.where(UserModel.is_active == is_active)
        stmt = stmt.offset(offset).limit(limit)
        result = await self._db.execute(stmt)
        return list(result.scalars().all())

    async def count_users(self, *, is_active: Optional[bool] = None) -> int:
        """Count total users."""
        stmt = select(func.count()).select_from(UserModel)
        if is_active is not None:
            stmt = stmt.where(UserModel.is_active == is_active)
        result = await self._db.execute(stmt)
        return result.scalar_one()

    async def update_user(
        self,
        user_id: str,
        *,
        username: Optional[str] = None,
        email: Optional[str] = None,
        is_active: Optional[bool] = None,
        is_verified: Optional[bool] = None,
        is_admin: Optional[bool] = None,
    ) -> Optional[UserModel]:
        """Update user fields."""
        user = await self.get_user(user_id)
        if user is None:
            return None

        if username is not None:
            user.username = username
        if email is not None:
            user.email = email
        if is_active is not None:
            user.is_active = is_active
        if is_verified is not None:
            user.is_verified = is_verified
        if is_admin is not None:
            user.is_admin = is_admin

        user.updated_at = datetime.now(timezone.utc)
        await self._db.flush()
        return user

    async def delete_user(self, user_id: str) -> bool:
        """
        Soft-delete a user: deactivates account.
        Hard deletion requires separate cleanup job.
        """
        user = await self.get_user(user_id)
        if user is None:
            return False

        user.is_active = False
        user.updated_at = datetime.now(timezone.utc)
        await self._db.flush()
        logger.info("User deactivated: %s", user_id)
        return True

    async def hard_delete_user(self, user_id: str) -> bool:
        """Permanently delete a user and all related data."""
        from sqlalchemy import delete

        user = await self.get_user(user_id)
        if user is None:
            return False

        # Bulk delete related records (avoids N+1 fetch-then-delete loop)
        for model in [
            NotificationModel,
            FileUploadModel,
            ConversationModel,
            AuditLogModel,
            UserSettingsModel,
            UserProfileModel,
        ]:
            if hasattr(model, "user_id"):
                await self._db.execute(
                    delete(model).where(model.user_id == user_id)
                )

        await self._db.delete(user)
        await self._db.flush()
        logger.info("User hard-deleted: %s", user_id)
        return True

    async def export_user_data(self, user_id: str) -> Optional[Dict[str, Any]]:
        """
        Export all user data as a JSON-serializable dict.
        Implements GDPR data portability.
        """
        user = await self.get_user(user_id)
        if user is None:
            return None

        # Profile
        profile_result = await self._db.execute(
            select(UserProfileModel).where(UserProfileModel.user_id == user_id),
        )
        profile = profile_result.scalar_one_or_none()

        # Settings
        settings_result = await self._db.execute(
            select(UserSettingsModel).where(UserSettingsModel.user_id == user_id),
        )
        settings = settings_result.scalar_one_or_none()

        # Conversations
        conv_result = await self._db.execute(
            select(ConversationModel).where(ConversationModel.user_id == user_id),
        )
        conversations = list(conv_result.scalars().all())

        # Files
        files_result = await self._db.execute(
            select(FileUploadModel).where(FileUploadModel.user_id == user_id),
        )
        files = list(files_result.scalars().all())

        # Notifications
        notif_result = await self._db.execute(
            select(NotificationModel).where(NotificationModel.user_id == user_id),
        )
        notifications = list(notif_result.scalars().all())

        # Audit logs
        audit_result = await self._db.execute(
            select(AuditLogModel).where(AuditLogModel.user_id == user_id),
        )
        audit_logs = list(audit_result.scalars().all())

        export = {
            "user": {
                "id": user.id,
                "username": user.username,
                "email": user.email,
                "is_active": user.is_active,
                "is_verified": user.is_verified,
                "created_at": user.created_at.isoformat(),
            },
            "profile": {
                "display_name": profile.display_name if profile else None,
                "bio": profile.bio if profile else None,
                "avatar_url": profile.avatar_url if profile else None,
                "timezone": profile.timezone if profile else "UTC",
                "locale": profile.locale if profile else "en",
                "preferences": profile.preferences_json if profile else None,
            } if profile else None,
            "settings": {
                "voice_enabled": settings.voice_enabled if settings else True,
                "theme": settings.theme if settings else "dark",
                "analytics_enabled": settings.analytics_enabled if settings else True,
                "push_enabled": settings.push_enabled if settings else True,
            } if settings else None,
            "conversations": [
                {
                    "id": c.id,
                    "title": c.title,
                    "message_count": c.message_count,
                    "created_at": c.created_at.isoformat(),
                }
                for c in conversations
            ],
            "files": [
                {
                    "id": f.id,
                    "filename": f.filename,
                    "content_type": f.content_type,
                    "file_size": f.file_size,
                    "created_at": f.created_at.isoformat(),
                }
                for f in files
            ],
            "notifications": [
                {
                    "id": n.id,
                    "type": n.type,
                    "title": n.title,
                    "is_read": n.is_read,
                    "created_at": n.created_at.isoformat(),
                }
                for n in notifications
            ],
            "audit_logs": [
                {
                    "id": a.id,
                    "action": a.action,
                    "resource_type": a.resource_type,
                    "created_at": a.created_at.isoformat(),
                }
                for a in audit_logs
            ],
            "exported_at": datetime.now(timezone.utc).isoformat(),
        }
        return export

    async def search_users(
        self,
        query: str,
        *,
        limit: int = 20,
    ) -> List[UserModel]:
        """Search users by username or email."""
        pattern = f"%{query}%"
        stmt = (
            select(UserModel)
            .where(
                (UserModel.username.ilike(pattern))
                | (UserModel.email.ilike(pattern))
            )
            .limit(limit)
        )
        result = await self._db.execute(stmt)
        return list(result.scalars().all())
