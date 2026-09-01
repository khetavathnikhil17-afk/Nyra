"""
Notification Service — Push, email, and in-app notifications.

Manages notification creation, delivery, and user preferences.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import select, func, update
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import NotificationModel

logger = logging.getLogger("nyra.services.notification")


class NotificationService:
    """Manages notifications across multiple channels."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def create_notification(
        self,
        user_id: str,
        *,
        type: str,
        title: str,
        body: str,
        data: Optional[Dict[str, Any]] = None,
    ) -> NotificationModel:
        """Create a new notification."""
        notif = NotificationModel(
            user_id=user_id,
            type=type,
            title=title,
            body=body,
            data_json=data,
        )
        self._db.add(notif)
        await self._db.flush()
        return notif

    async def get_notification(
        self,
        notification_id: str,
    ) -> Optional[NotificationModel]:
        """Get a notification by ID."""
        result = await self._db.execute(
            select(NotificationModel).where(
                NotificationModel.id == notification_id,
            ),
        )
        return result.scalar_one_or_none()

    async def get_user_notifications(
        self,
        user_id: str,
        *,
        unread_only: bool = False,
        notification_type: Optional[str] = None,
        offset: int = 0,
        limit: int = 50,
    ) -> List[NotificationModel]:
        """Get notifications for a user."""
        stmt = select(NotificationModel).where(
            NotificationModel.user_id == user_id,
        )
        if unread_only:
            stmt = stmt.where(NotificationModel.is_read == False)
        if notification_type:
            stmt = stmt.where(NotificationModel.type == notification_type)
        stmt = stmt.order_by(
            NotificationModel.created_at.desc(),
        ).offset(offset).limit(limit)
        result = await self._db.execute(stmt)
        return list(result.scalars().all())

    async def count_unread(self, user_id: str) -> int:
        """Count unread notifications for a user."""
        result = await self._db.execute(
            select(func.count()).select_from(NotificationModel).where(
                NotificationModel.user_id == user_id,
                NotificationModel.is_read == False,
            ),
        )
        return result.scalar_one()

    async def mark_read(
        self,
        notification_id: str,
    ) -> Optional[NotificationModel]:
        """Mark a notification as read."""
        notif = await self.get_notification(notification_id)
        if notif is None:
            return None
        notif.is_read = True
        notif.read_at = datetime.now(timezone.utc)
        await self._db.flush()
        return notif

    async def mark_all_read(self, user_id: str) -> int:
        """Mark all notifications as read. Returns count updated."""
        result = await self._db.execute(
            update(NotificationModel)
            .where(
                NotificationModel.user_id == user_id,
                NotificationModel.is_read == False,
            )
            .values(
                is_read=True,
                read_at=datetime.now(timezone.utc),
            )
        )
        await self._db.flush()
        return result.rowcount

    async def delete_notification(self, notification_id: str) -> bool:
        """Delete a notification."""
        notif = await self.get_notification(notification_id)
        if notif is None:
            return False
        await self._db.delete(notif)
        await self._db.flush()
        return True

    async def delete_old_notifications(
        self,
        user_id: str,
        *,
        days: int = 30,
    ) -> int:
        """Delete notifications older than N days."""
        from datetime import timedelta
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        result = await self._db.execute(
            select(NotificationModel).where(
                NotificationModel.user_id == user_id,
                NotificationModel.created_at < cutoff,
            ),
        )
        old = list(result.scalars().all())
        for n in old:
            await self._db.delete(n)
        if old:
            await self._db.flush()
        return len(old)

    async def get_notification_stats(
        self,
        user_id: str,
    ) -> Dict[str, Any]:
        """Get notification statistics for a user."""
        total = await self._db.execute(
            select(func.count()).select_from(NotificationModel).where(
                NotificationModel.user_id == user_id,
            ),
        )
        unread = await self.count_unread(user_id)
        return {
            "total": total.scalar_one(),
            "unread": unread,
        }
