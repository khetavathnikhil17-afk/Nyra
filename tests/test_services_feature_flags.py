"""Tests for services/feature_flags.py."""

import pytest
from tests.conftest import _create_user, _create_feature_flag


class TestFeatureFlagInitialize:
    @pytest.mark.asyncio
    async def test_initialize_loads_flags(self, db):
        from services.feature_flags import FeatureFlagService

        await _create_feature_flag(db, key="flag1", name="Flag 1")
        await _create_feature_flag(db, key="flag2", name="Flag 2")

        svc = FeatureFlagService(db)
        await svc.initialize()
        assert len(svc._cache) >= 2


class TestFeatureFlagIsEnabled:
    @pytest.mark.asyncio
    async def test_enabled_globally(self, db):
        from services.feature_flags import FeatureFlagService

        await _create_feature_flag(db, key="feat1", is_enabled=True, rollout_percentage=100)
        svc = FeatureFlagService(db)
        await svc.initialize()

        result = await svc.is_enabled("feat1")
        assert result is True

    @pytest.mark.asyncio
    async def test_disabled_globally(self, db):
        from services.feature_flags import FeatureFlagService

        await _create_feature_flag(db, key="feat2", is_enabled=False)
        svc = FeatureFlagService(db)
        await svc.initialize()

        result = await svc.is_enabled("feat2")
        assert result is False

    @pytest.mark.asyncio
    async def test_nonexistent_flag(self, db):
        from services.feature_flags import FeatureFlagService

        svc = FeatureFlagService(db)
        result = await svc.is_enabled("no-such-flag")
        assert result is False

    @pytest.mark.asyncio
    async def test_environment_filter(self, db):
        from services.feature_flags import FeatureFlagService

        await _create_feature_flag(
            db, key="env-flag", is_enabled=True, environment="production",
        )
        svc = FeatureFlagService(db, environment="development")
        await svc.initialize()

        result = await svc.is_enabled("env-flag")
        assert result is False

    @pytest.mark.asyncio
    async def test_environment_all(self, db):
        from services.feature_flags import FeatureFlagService

        await _create_feature_flag(
            db, key="all-env", is_enabled=True, environment="all",
        )
        svc = FeatureFlagService(db, environment="development")
        await svc.initialize()

        result = await svc.is_enabled("all-env")
        assert result is True

    @pytest.mark.asyncio
    async def test_user_in_deny_list(self, db):
        from services.feature_flags import FeatureFlagService

        user = await _create_user(db)
        await _create_feature_flag(
            db, key="deny-flag", is_enabled=True,
            denied_user_ids=[user.id],
        )
        svc = FeatureFlagService(db)
        await svc.initialize()

        result = await svc.is_enabled("deny-flag", user_id=user.id)
        assert result is False

    @pytest.mark.asyncio
    async def test_user_in_allow_list(self, db):
        from services.feature_flags import FeatureFlagService

        user = await _create_user(db)
        await _create_feature_flag(
            db, key="allow-flag", is_enabled=True, rollout_percentage=0,
            allowed_user_ids=[user.id],
        )
        svc = FeatureFlagService(db)
        await svc.initialize()

        result = await svc.is_enabled("allow-flag", user_id=user.id)
        assert result is True

    @pytest.mark.asyncio
    async def test_rollout_percentage(self, db):
        from services.feature_flags import FeatureFlagService

        await _create_feature_flag(
            db, key="rollout-flag", is_enabled=True, rollout_percentage=50,
        )
        svc = FeatureFlagService(db)
        await svc.initialize()

        # Deterministic: same user always gets same result
        result1 = await svc.is_enabled("rollout-flag", user_id="user-a")
        result2 = await svc.is_enabled("rollout-flag", user_id="user-a")
        assert result1 == result2

    @pytest.mark.asyncio
    async def test_rollout_100_always_enabled(self, db):
        from services.feature_flags import FeatureFlagService

        await _create_feature_flag(
            db, key="full-rollout", is_enabled=True, rollout_percentage=100,
        )
        svc = FeatureFlagService(db)
        await svc.initialize()

        result = await svc.is_enabled("full-rollout", user_id="any-user")
        assert result is True

    @pytest.mark.asyncio
    async def test_flag_loaded_from_db(self, db):
        from services.feature_flags import FeatureFlagService

        await _create_feature_flag(db, key="db-flag", is_enabled=True)
        svc = FeatureFlagService(db)
        # Don't initialize — should auto-load from DB
        result = await svc.is_enabled("db-flag")
        assert result is True
        assert "db-flag" in svc._cache


class TestFeatureFlagGet:
    @pytest.mark.asyncio
    async def test_get_flag(self, db):
        from services.feature_flags import FeatureFlagService

        await _create_feature_flag(db, key="get-flag", name="Get Flag")
        svc = FeatureFlagService(db)
        await svc.initialize()

        flag = await svc.get_flag("get-flag")
        assert flag is not None
        assert flag["key"] == "get-flag"
        assert flag["name"] == "Get Flag"

    @pytest.mark.asyncio
    async def test_get_flag_none(self, db):
        from services.feature_flags import FeatureFlagService

        svc = FeatureFlagService(db)
        flag = await svc.get_flag("no-such")
        assert flag is None


class TestFeatureFlagList:
    @pytest.mark.asyncio
    async def test_list_flags(self, db):
        from services.feature_flags import FeatureFlagService

        await _create_feature_flag(db, key="f1", is_enabled=True)
        await _create_feature_flag(db, key="f2", is_enabled=False)
        svc = FeatureFlagService(db)
        await svc.initialize()

        flags = await svc.list_flags()
        assert len(flags) >= 2

    @pytest.mark.asyncio
    async def test_list_flags_enabled_only(self, db):
        from services.feature_flags import FeatureFlagService

        await _create_feature_flag(db, key="f1", is_enabled=True)
        await _create_feature_flag(db, key="f2", is_enabled=False)
        svc = FeatureFlagService(db)
        await svc.initialize()

        flags = await svc.list_flags(enabled_only=True)
        for f in flags:
            assert f["is_enabled"] is True


class TestFeatureFlagCRUD:
    @pytest.mark.asyncio
    async def test_create_flag(self, db):
        from services.feature_flags import FeatureFlagService

        svc = FeatureFlagService(db)
        flag = await svc.create_flag(
            key="new-flag", name="New", description="Desc", is_enabled=True,
        )
        assert flag.key == "new-flag"
        assert flag.is_enabled is True

    @pytest.mark.asyncio
    async def test_update_flag(self, db):
        from services.feature_flags import FeatureFlagService

        await _create_feature_flag(db, key="upd-flag", is_enabled=False)
        svc = FeatureFlagService(db)
        await svc.initialize()

        updated = await svc.update_flag("upd-flag", is_enabled=True, rollout_percentage=50)
        assert updated is not None
        assert updated.is_enabled is True
        assert updated.rollout_percentage == 50

    @pytest.mark.asyncio
    async def test_update_flag_none(self, db):
        from services.feature_flags import FeatureFlagService

        svc = FeatureFlagService(db)
        result = await svc.update_flag("no-such", is_enabled=True)
        assert result is None

    @pytest.mark.asyncio
    async def test_delete_flag(self, db):
        from services.feature_flags import FeatureFlagService

        await _create_feature_flag(db, key="del-flag")
        svc = FeatureFlagService(db)
        await svc.initialize()

        result = await svc.delete_flag("del-flag")
        assert result is True
        assert "del-flag" not in svc._cache

    @pytest.mark.asyncio
    async def test_delete_flag_none(self, db):
        from services.feature_flags import FeatureFlagService

        svc = FeatureFlagService(db)
        result = await svc.delete_flag("no-such")
        assert result is False


class TestFeatureFlagCache:
    @pytest.mark.asyncio
    async def test_refresh_cache(self, db):
        from services.feature_flags import FeatureFlagService

        await _create_feature_flag(db, key="cache-flag")
        svc = FeatureFlagService(db)
        await svc.initialize()
        assert "cache-flag" in svc._cache

        svc.refresh_cache()
        assert len(svc._cache) == 0
