"""Tests for services/profile_service.py."""

import pytest
from tests.conftest import _create_user


class TestProfileGetOrCreate:
    @pytest.mark.asyncio
    async def test_get_profile_none(self, db):
        from services.profile_service import ProfileService

        user = await _create_user(db)
        svc = ProfileService(db)
        result = await svc.get_profile(user.id)
        assert result is None

    @pytest.mark.asyncio
    async def test_create_profile(self, db):
        from services.profile_service import ProfileService

        user = await _create_user(db)
        svc = ProfileService(db)
        profile = await svc.create_profile(
            user.id, display_name="Alice", bio="Hello", avatar_url="http://img.png",
        )
        assert profile.user_id == user.id
        assert profile.display_name == "Alice"
        assert profile.bio == "Hello"

    @pytest.mark.asyncio
    async def test_get_or_create_creates(self, db):
        from services.profile_service import ProfileService

        user = await _create_user(db)
        svc = ProfileService(db)
        profile = await svc.get_or_create_profile(user.id)
        assert profile.user_id == user.id

    @pytest.mark.asyncio
    async def test_get_or_create_returns_existing(self, db):
        from services.profile_service import ProfileService

        user = await _create_user(db)
        svc = ProfileService(db)
        p1 = await svc.get_or_create_profile(user.id)
        p2 = await svc.get_or_create_profile(user.id)
        assert p1.id == p2.id


class TestProfileUpdate:
    @pytest.mark.asyncio
    async def test_update_profile_fields(self, db):
        from services.profile_service import ProfileService

        user = await _create_user(db)
        svc = ProfileService(db)
        await svc.create_profile(user.id)

        updated = await svc.update_profile(
            user.id,
            display_name="Bob",
            bio="Updated bio",
            locale="es",
            pronouns="he/him",
        )
        assert updated.display_name == "Bob"
        assert updated.bio == "Updated bio"
        assert updated.locale == "es"
        assert updated.pronouns == "he/him"

    @pytest.mark.asyncio
    async def test_update_profile_none_fields_skip(self, db):
        from services.profile_service import ProfileService

        user = await _create_user(db)
        svc = ProfileService(db)
        await svc.create_profile(user.id, display_name="Original")

        updated = await svc.update_profile(user.id, display_name=None)
        assert updated.display_name == "Original"


class TestProfilePreferences:
    @pytest.mark.asyncio
    async def test_update_preferences(self, db):
        from services.profile_service import ProfileService

        user = await _create_user(db)
        svc = ProfileService(db)
        profile = await svc.update_preferences(user.id, {"color": "blue", "lang": "en"})
        assert profile.preferences_json == {"color": "blue", "lang": "en"}

    @pytest.mark.asyncio
    async def test_update_preferences_merges(self, db):
        from services.profile_service import ProfileService

        user = await _create_user(db)
        svc = ProfileService(db)
        await svc.update_preferences(user.id, {"a": 1, "b": 2})
        prefs = await svc.get_preferences(user.id)
        assert prefs["a"] == 1
        assert prefs["b"] == 2

    @pytest.mark.asyncio
    async def test_get_preferences_empty(self, db):
        from services.profile_service import ProfileService

        user = await _create_user(db)
        svc = ProfileService(db)
        prefs = await svc.get_preferences(user.id)
        assert prefs == {}


class TestProfileDelete:
    @pytest.mark.asyncio
    async def test_delete_profile(self, db):
        from services.profile_service import ProfileService

        user = await _create_user(db)
        svc = ProfileService(db)
        await svc.create_profile(user.id)

        result = await svc.delete_profile(user.id)
        assert result is True

        profile = await svc.get_profile(user.id)
        assert profile is None

    @pytest.mark.asyncio
    async def test_delete_profile_not_found(self, db):
        from services.profile_service import ProfileService

        svc = ProfileService(db)
        result = await svc.delete_profile("nonexistent")
        assert result is False


class TestProfilePublic:
    @pytest.mark.asyncio
    async def test_get_public_profile(self, db):
        from services.profile_service import ProfileService

        user = await _create_user(db)
        svc = ProfileService(db)
        await svc.create_profile(
            user.id, display_name="PublicUser", bio="Bio", avatar_url="http://img.png",
        )

        public = await svc.get_public_profile(user.id)
        assert public is not None
        assert public["display_name"] == "PublicUser"
        assert public["bio"] == "Bio"
        assert public["avatar_url"] == "http://img.png"

    @pytest.mark.asyncio
    async def test_get_public_profile_none(self, db):
        from services.profile_service import ProfileService

        user = await _create_user(db)
        svc = ProfileService(db)
        public = await svc.get_public_profile(user.id)
        assert public is None
