import pytest
from security.secret_manager import SecretManager


@pytest.fixture
def sm():
    return SecretManager()


@pytest.mark.asyncio
class TestSecretCRUD:
    async def test_set_and_get_secret(self, sm):
        await sm.set_secret("db_password", "super_secret_123")
        value = await sm.get_secret("db_password")
        assert value == "super_secret_123"

    async def test_get_nonexistent(self, sm):
        value = await sm.get_secret("nonexistent")
        assert value is None

    async def test_delete_secret(self, sm):
        await sm.set_secret("key1", "value1")
        result = await sm.delete_secret("key1")
        assert result is True
        value = await sm.get_secret("key1")
        assert value is None

    async def test_rotate_secret(self, sm):
        await sm.set_secret("key1", "old_value")
        entry = await sm.rotate_secret("key1", "new_value")
        assert entry.version == 2
        value = await sm.get_secret("key1")
        assert value == "new_value"


@pytest.mark.asyncio
class TestSecretMetadata:
    async def test_metadata(self, sm):
        await sm.set_secret("key1", "value1", category="database")
        meta = await sm.get_secret_metadata("key1")
        assert meta["category"] == "database"
        assert meta["version"] == 1


@pytest.mark.asyncio
class TestSecretExpiration:
    async def test_expired_secret(self, sm):
        from datetime import datetime, timedelta, timezone
        await sm.set_secret(
            "key1", "value1",
            expires_at=datetime.now(timezone.utc) - timedelta(hours=1),
        )
        value = await sm.get_secret("key1")
        assert value is None
