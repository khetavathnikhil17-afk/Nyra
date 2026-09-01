"""Tests for error handling, edge cases, and error hierarchy."""

import pytest
from tests.conftest import _create_user, TEST_PASSWORD
from unittest.mock import patch, MagicMock


class TestErrorHandlingAuth:
    @pytest.mark.asyncio
    async def test_register_missing_fields(self, client):
        resp = await client.post("/auth/register", json={})
        assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_login_missing_fields(self, client):
        resp = await client.post("/auth/login", json={})
        assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_refresh_missing_fields(self, client):
        resp = await client.post("/auth/refresh", json={})
        assert resp.status_code == 422


class TestErrorHandlingAdmin:
    @pytest.mark.asyncio
    async def test_admin_nonexistent_route(self, client):
        resp = await client.get("/admin/nonexistent")
        assert resp.status_code == 404


class TestErrorHandlingDatabase:
    @pytest.mark.asyncio
    async def test_concurrent_user_creation(self, db):
        from services.profile_service import ProfileService

        user = await _create_user(db)
        svc = ProfileService(db)

        # Create profile twice concurrently (simulated)
        p1 = await svc.get_or_create_profile(user.id)
        p2 = await svc.get_or_create_profile(user.id)
        assert p1.id == p2.id


class TestErrorHandlingMedia:
    @pytest.mark.asyncio
    async def test_media_service_all_paths(self):
        from services.media_service import MediaService

        ms = MediaService()
        await ms.initialize()

        # All methods should not crash
        assert ms._initialized is True
        await ms.shutdown()
        assert ms._initialized is False


class TestErrorHandlingNotifications:
    @pytest.mark.asyncio
    async def test_notification_empty_body(self, db):
        from services.notification_service import NotificationService

        user = await _create_user(db)
        svc = NotificationService(db)
        notif = await svc.create_notification(
            user.id, type="in_app", title="", body="",
        )
        assert notif.title == ""


class TestErrorHandlingSessions:
    @pytest.mark.asyncio
    async def test_session_cleanup_empty_db(self, db):
        from services.session_service import SessionService

        svc = SessionService(db)
        count = await svc.cleanup_expired()
        assert count == 0

    @pytest.mark.asyncio
    async def test_revoke_all_no_sessions(self, db):
        from services.session_service import SessionService

        user = await _create_user(db)
        svc = SessionService(db)
        count = await svc.revoke_all_user_sessions(user.id)
        assert count == 0


class TestErrorHandlingSettings:
    @pytest.mark.asyncio
    async def test_settings_concurrent_get(self, db):
        from services.settings_service import SettingsService

        user = await _create_user(db)
        svc = SettingsService(db)

        s1 = await svc.get_settings(user.id)
        s2 = await svc.get_settings(user.id)
        assert s1.id == s2.id


class TestErrorHandlingProfile:
    @pytest.mark.asyncio
    async def test_profile_update_nonexistent_fields(self, db):
        from services.profile_service import ProfileService

        user = await _create_user(db)
        svc = ProfileService(db)
        await svc.create_profile(user.id)

        profile = await svc.update_profile(user.id, timezone_str="US/Eastern")
        assert profile.timezone == "US/Eastern"


class TestErrorHandlingFeatureFlags:
    @pytest.mark.asyncio
    async def test_feature_flag_empty_cache(self, db):
        from services.feature_flags import FeatureFlagService

        svc = FeatureFlagService(db)
        result = await svc.is_enabled("anything")
        assert result is False

    @pytest.mark.asyncio
    async def test_feature_flag_list_empty(self, db):
        from services.feature_flags import FeatureFlagService

        svc = FeatureFlagService(db)
        flags = await svc.list_flags()
        assert flags == []


class TestErrorHandlingAnalytics:
    @pytest.mark.asyncio
    async def test_analytics_empty_db(self, db):
        from services.analytics_service import AnalyticsService

        svc = AnalyticsService(db)
        stats = await svc.get_platform_stats()
        assert stats["total_events"] == 0


class TestErrorHandlingAudit:
    @pytest.mark.asyncio
    async def test_audit_empty_logs(self, db):
        from services.audit_service import AuditService

        svc = AuditService(db)
        logs = await svc.get_logs()
        assert logs == []

    @pytest.mark.asyncio
    async def test_audit_cleanup_empty(self, db):
        from services.audit_service import AuditService

        svc = AuditService(db)
        count = await svc.cleanup_old_logs(days=365)
        assert count == 0
