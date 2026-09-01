"""Tests for services/settings_service.py."""

import pytest
from tests.conftest import _create_user


class TestSettingsGetOrCreate:
    @pytest.mark.asyncio
    async def test_get_settings_creates_default(self, db):
        from services.settings_service import SettingsService

        user = await _create_user(db)
        svc = SettingsService(db)
        settings = await svc.get_settings(user.id)
        assert settings.user_id == user.id
        assert settings.voice_enabled is True
        assert settings.theme == "dark"

    @pytest.mark.asyncio
    async def test_get_settings_returns_existing(self, db):
        from services.settings_service import SettingsService

        user = await _create_user(db)
        svc = SettingsService(db)
        s1 = await svc.get_settings(user.id)
        s2 = await svc.get_settings(user.id)
        assert s1.id == s2.id


class TestSettingsUpdate:
    @pytest.mark.asyncio
    async def test_update_settings(self, db):
        from services.settings_service import SettingsService

        user = await _create_user(db)
        svc = SettingsService(db)
        settings = await svc.update_settings(user.id, {"theme": "light", "voice_speed": 1.5})
        assert settings.theme == "light"
        assert settings.voice_speed == 1.5

    @pytest.mark.asyncio
    async def test_update_settings_ignores_protected_keys(self, db):
        from services.settings_service import SettingsService

        user = await _create_user(db)
        svc = SettingsService(db)
        settings = await svc.update_settings(user.id, {"id": "hacked", "user_id": "hacked"})
        assert settings.id != "hacked"
        assert settings.user_id == user.id

    @pytest.mark.asyncio
    async def test_update_settings_ignores_unknown_keys(self, db):
        from services.settings_service import SettingsService

        user = await _create_user(db)
        svc = SettingsService(db)
        settings = await svc.update_settings(user.id, {"nonexistent_key": "val"})
        assert not hasattr(settings, "nonexistent_key")


class TestSettingsSingleKey:
    @pytest.mark.asyncio
    async def test_get_setting(self, db):
        from services.settings_service import SettingsService

        user = await _create_user(db)
        svc = SettingsService(db)
        theme = await svc.get_setting(user.id, "theme")
        assert theme == "dark"

    @pytest.mark.asyncio
    async def test_get_setting_nonexistent(self, db):
        from services.settings_service import SettingsService

        user = await _create_user(db)
        svc = SettingsService(db)
        val = await svc.get_setting(user.id, "nonexistent")
        assert val is None

    @pytest.mark.asyncio
    async def test_set_setting(self, db):
        from services.settings_service import SettingsService

        user = await _create_user(db)
        svc = SettingsService(db)
        result = await svc.set_setting(user.id, "theme", "ocean")
        assert result == "ocean"

        theme = await svc.get_setting(user.id, "theme")
        assert theme == "ocean"

    @pytest.mark.asyncio
    async def test_set_setting_protected_key(self, db):
        from services.settings_service import SettingsService

        user = await _create_user(db)
        svc = SettingsService(db)
        result = await svc.set_setting(user.id, "user_id", "hacked")
        assert result is None


class TestSettingsReset:
    @pytest.mark.asyncio
    async def test_reset_settings(self, db):
        from services.settings_service import SettingsService

        user = await _create_user(db)
        svc = SettingsService(db)
        await svc.set_setting(user.id, "theme", "light")
        await svc.reset_settings(user.id)
        theme = await svc.get_setting(user.id, "theme")
        assert theme == "dark"


class TestSettingsGroupedGetters:
    @pytest.mark.asyncio
    async def test_get_voice_settings(self, db):
        from services.settings_service import SettingsService

        user = await _create_user(db)
        svc = SettingsService(db)
        voice = await svc.get_voice_settings(user.id)
        assert "voice_enabled" in voice
        assert "voice_speed" in voice
        assert "voice_pitch" in voice
        assert "voice_id" in voice

    @pytest.mark.asyncio
    async def test_get_appearance_settings(self, db):
        from services.settings_service import SettingsService

        user = await _create_user(db)
        svc = SettingsService(db)
        app = await svc.get_appearance_settings(user.id)
        assert "theme" in app
        assert "accent_color" in app
        assert "font_size" in app

    @pytest.mark.asyncio
    async def test_get_privacy_settings(self, db):
        from services.settings_service import SettingsService

        user = await _create_user(db)
        svc = SettingsService(db)
        priv = await svc.get_privacy_settings(user.id)
        assert "data_collection" in priv
        assert "analytics_enabled" in priv
        assert "profile_visibility" in priv

    @pytest.mark.asyncio
    async def test_get_ai_behavior_settings(self, db):
        from services.settings_service import SettingsService

        user = await _create_user(db)
        svc = SettingsService(db)
        ai = await svc.get_ai_behavior_settings(user.id)
        assert "personality_mode" in ai
        assert "response_length" in ai
        assert "memory_enabled" in ai

    @pytest.mark.asyncio
    async def test_get_notification_settings(self, db):
        from services.settings_service import SettingsService

        user = await _create_user(db)
        svc = SettingsService(db)
        notif = await svc.get_notification_settings(user.id)
        assert "push_enabled" in notif
        assert "email_enabled" in notif
        assert "in_app_enabled" in notif
        assert "quiet_hours_start" in notif
        assert "quiet_hours_end" in notif

    @pytest.mark.asyncio
    async def test_get_developer_settings(self, db):
        from services.settings_service import SettingsService

        user = await _create_user(db)
        svc = SettingsService(db)
        dev = await svc.get_developer_settings(user.id)
        assert "api_access" in dev
        assert "debug_mode" in dev


class TestQuietHours:
    @pytest.mark.asyncio
    async def test_is_quiet_hours_no_range(self, db):
        from services.settings_service import SettingsService

        user = await _create_user(db)
        svc = SettingsService(db)
        result = await svc.is_quiet_hours(user.id)
        assert result is False

    @pytest.mark.asyncio
    async def test_is_quiet_hours_within_range(self, db):
        from services.settings_service import SettingsService

        user = await _create_user(db)
        svc = SettingsService(db)
        await svc.set_setting(user.id, "quiet_hours_start", "00:00")
        await svc.set_setting(user.id, "quiet_hours_end", "23:59")
        result = await svc.is_quiet_hours(user.id)
        # Current time should always be within 00:00-23:59
        assert result is True

    @pytest.mark.asyncio
    async def test_is_quiet_hours_crosses_midnight(self, db):
        from services.settings_service import SettingsService

        user = await _create_user(db)
        svc = SettingsService(db)
        await svc.set_setting(user.id, "quiet_hours_start", "23:00")
        await svc.set_setting(user.id, "quiet_hours_end", "06:00")
        result = await svc.is_quiet_hours(user.id)
        assert isinstance(result, bool)
