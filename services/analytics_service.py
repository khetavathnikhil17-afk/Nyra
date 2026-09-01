"""
Analytics Service — User behavior and platform analytics.

Tracks events, generates reports, and provides insights.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import AnalyticsEventModel

logger = logging.getLogger("nyra.services.analytics")


class AnalyticsService:
    """Tracks analytics events and generates reports."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def track_event(
        self,
        *,
        user_id: Optional[str] = None,
        event_type: str,
        event_name: str,
        properties: Optional[Dict[str, Any]] = None,
        session_id: Optional[str] = None,
    ) -> AnalyticsEventModel:
        """Track an analytics event."""
        event = AnalyticsEventModel(
            user_id=user_id,
            event_type=event_type,
            event_name=event_name,
            properties_json=properties,
            session_id=session_id,
        )
        self._db.add(event)
        await self._db.flush()
        return event

    async def get_user_events(
        self,
        user_id: str,
        *,
        event_type: Optional[str] = None,
        since: Optional[datetime] = None,
        limit: int = 100,
    ) -> List[AnalyticsEventModel]:
        """Get events for a user."""
        stmt = select(AnalyticsEventModel).where(
            AnalyticsEventModel.user_id == user_id,
        )
        if event_type:
            stmt = stmt.where(AnalyticsEventModel.event_type == event_type)
        if since:
            stmt = stmt.where(AnalyticsEventModel.created_at >= since)
        stmt = stmt.order_by(
            AnalyticsEventModel.created_at.desc(),
        ).limit(limit)
        result = await self._db.execute(stmt)
        return list(result.scalars().all())

    async def get_event_counts(
        self,
        *,
        event_type: Optional[str] = None,
        since: Optional[datetime] = None,
        group_by: str = "event_name",
    ) -> List[Dict[str, Any]]:
        """Get event counts grouped by a field."""
        stmt = select(
            getattr(AnalyticsEventModel, group_by),
            func.count(),
        )
        if event_type:
            stmt = stmt.where(AnalyticsEventModel.event_type == event_type)
        if since:
            stmt = stmt.where(AnalyticsEventModel.created_at >= since)
        stmt = stmt.group_by(getattr(AnalyticsEventModel, group_by))
        result = await self._db.execute(stmt)
        return [
            {"name": row[0], "count": row[1]}
            for row in result.all()
        ]

    async def get_daily_active_users(
        self,
        *,
        days: int = 30,
    ) -> List[Dict[str, Any]]:
        """Get daily active user counts."""
        since = datetime.now(timezone.utc) - timedelta(days=days)
        result = await self._db.execute(
            select(
                func.date(AnalyticsEventModel.created_at).label("date"),
                func.count(func.distinct(AnalyticsEventModel.user_id)),
            )
            .where(AnalyticsEventModel.created_at >= since)
            .group_by(func.date(AnalyticsEventModel.created_at))
            .order_by(func.date(AnalyticsEventModel.created_at)),
        )
        return [
            {"date": str(row[0]), "active_users": row[1]}
            for row in result.all()
        ]

    async def get_user_engagement(
        self,
        user_id: str,
        *,
        days: int = 30,
    ) -> Dict[str, Any]:
        """Get engagement metrics for a user."""
        since = datetime.now(timezone.utc) - timedelta(days=days)

        # Total events
        total = await self._db.execute(
            select(func.count()).select_from(AnalyticsEventModel).where(
                AnalyticsEventModel.user_id == user_id,
                AnalyticsEventModel.created_at >= since,
            ),
        )

        # Unique days active
        active_days = await self._db.execute(
            select(
                func.count(func.distinct(
                    func.date(AnalyticsEventModel.created_at),
                )),
            ).where(
                AnalyticsEventModel.user_id == user_id,
                AnalyticsEventModel.created_at >= since,
            ),
        )

        # Event type breakdown
        breakdown = await self._db.execute(
            select(
                AnalyticsEventModel.event_type,
                func.count(),
            )
            .where(
                AnalyticsEventModel.user_id == user_id,
                AnalyticsEventModel.created_at >= since,
            )
            .group_by(AnalyticsEventModel.event_type),
        )

        return {
            "user_id": user_id,
            "period_days": days,
            "total_events": total.scalar_one(),
            "active_days": active_days.scalar_one(),
            "event_breakdown": {
                row[0]: row[1] for row in breakdown.all()
            },
        }

    async def get_platform_stats(self) -> Dict[str, Any]:
        """Get overall platform analytics."""
        now = datetime.now(timezone.utc)
        today = now.replace(hour=0, minute=0, second=0, microsecond=0)
        week_ago = now - timedelta(days=7)
        month_ago = now - timedelta(days=30)

        total_events = await self._db.execute(
            select(func.count()).select_from(AnalyticsEventModel),
        )
        today_events = await self._db.execute(
            select(func.count()).select_from(AnalyticsEventModel).where(
                AnalyticsEventModel.created_at >= today,
            ),
        )
        week_events = await self._db.execute(
            select(func.count()).select_from(AnalyticsEventModel).where(
                AnalyticsEventModel.created_at >= week_ago,
            ),
        )
        month_events = await self._db.execute(
            select(func.count()).select_from(AnalyticsEventModel).where(
                AnalyticsEventModel.created_at >= month_ago,
            ),
        )

        return {
            "total_events": total_events.scalar_one(),
            "today_events": today_events.scalar_one(),
            "week_events": week_events.scalar_one(),
            "month_events": month_events.scalar_one(),
        }
