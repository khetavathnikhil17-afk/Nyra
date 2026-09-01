"""Tests for services/analytics_service.py."""

import pytest
from datetime import datetime, timedelta, timezone
from tests.conftest import _create_user


class TestAnalyticsTrackEvent:
    @pytest.mark.asyncio
    async def test_track_event(self, db):
        from services.analytics_service import AnalyticsService

        user = await _create_user(db)
        svc = AnalyticsService(db)
        event = await svc.track_event(
            user_id=user.id, event_type="click", event_name="button_press",
            properties={"button": "submit"}, session_id="sess-1",
        )
        assert event.user_id == user.id
        assert event.event_type == "click"
        assert event.event_name == "button_press"
        assert event.properties_json == {"button": "submit"}

    @pytest.mark.asyncio
    async def test_track_event_no_user(self, db):
        from services.analytics_service import AnalyticsService

        svc = AnalyticsService(db)
        event = await svc.track_event(
            event_type="system", event_name="startup",
        )
        assert event.user_id is None


class TestAnalyticsGetUserEvents:
    @pytest.mark.asyncio
    async def test_get_user_events(self, db):
        from services.analytics_service import AnalyticsService

        user = await _create_user(db)
        svc = AnalyticsService(db)
        await svc.track_event(user_id=user.id, event_type="click", event_name="a")
        await svc.track_event(user_id=user.id, event_type="view", event_name="b")
        await svc.track_event(user_id=user.id, event_type="click", event_name="c")

        events = await svc.get_user_events(user.id)
        assert len(events) == 3

    @pytest.mark.asyncio
    async def test_get_user_events_by_type(self, db):
        from services.analytics_service import AnalyticsService

        user = await _create_user(db)
        svc = AnalyticsService(db)
        await svc.track_event(user_id=user.id, event_type="click", event_name="a")
        await svc.track_event(user_id=user.id, event_type="view", event_name="b")

        click_events = await svc.get_user_events(user.id, event_type="click")
        assert len(click_events) == 1

    @pytest.mark.asyncio
    async def test_get_user_events_with_since(self, db):
        from services.analytics_service import AnalyticsService

        user = await _create_user(db)
        svc = AnalyticsService(db)
        await svc.track_event(user_id=user.id, event_type="click", event_name="a")

        since = datetime.now(timezone.utc) + timedelta(hours=1)
        events = await svc.get_user_events(user.id, since=since)
        assert len(events) == 0


class TestAnalyticsEventCounts:
    @pytest.mark.asyncio
    async def test_get_event_counts(self, db):
        from services.analytics_service import AnalyticsService

        user = await _create_user(db)
        svc = AnalyticsService(db)
        await svc.track_event(user_id=user.id, event_type="click", event_name="btn1")
        await svc.track_event(user_id=user.id, event_type="click", event_name="btn1")
        await svc.track_event(user_id=user.id, event_type="click", event_name="btn2")

        counts = await svc.get_event_counts(group_by="event_name")
        assert len(counts) == 2

    @pytest.mark.asyncio
    async def test_get_event_counts_by_type(self, db):
        from services.analytics_service import AnalyticsService

        user = await _create_user(db)
        svc = AnalyticsService(db)
        await svc.track_event(user_id=user.id, event_type="click", event_name="a")
        await svc.track_event(user_id=user.id, event_type="view", event_name="b")

        counts = await svc.get_event_counts(group_by="event_type")
        assert len(counts) == 2


class TestAnalyticsDailyActiveUsers:
    @pytest.mark.asyncio
    async def test_get_daily_active_users(self, db):
        from services.analytics_service import AnalyticsService

        user = await _create_user(db)
        svc = AnalyticsService(db)
        await svc.track_event(user_id=user.id, event_type="click", event_name="a")

        dau = await svc.get_daily_active_users(days=1)
        assert len(dau) >= 1
        assert "date" in dau[0]
        assert "active_users" in dau[0]


class TestAnalyticsUserEngagement:
    @pytest.mark.asyncio
    async def test_get_user_engagement(self, db):
        from services.analytics_service import AnalyticsService

        user = await _create_user(db)
        svc = AnalyticsService(db)
        await svc.track_event(user_id=user.id, event_type="click", event_name="a")
        await svc.track_event(user_id=user.id, event_type="view", event_name="b")

        engagement = await svc.get_user_engagement(user.id, days=30)
        assert engagement["user_id"] == user.id
        assert engagement["total_events"] == 2
        assert engagement["active_days"] >= 1


class TestAnalyticsPlatformStats:
    @pytest.mark.asyncio
    async def test_get_platform_stats(self, db):
        from services.analytics_service import AnalyticsService

        user = await _create_user(db)
        svc = AnalyticsService(db)
        await svc.track_event(user_id=user.id, event_type="click", event_name="a")
        await svc.track_event(user_id=user.id, event_type="view", event_name="b")

        stats = await svc.get_platform_stats()
        assert "total_events" in stats
        assert "today_events" in stats
        assert "week_events" in stats
        assert "month_events" in stats
        assert stats["total_events"] >= 2
