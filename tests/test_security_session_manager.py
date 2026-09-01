import pytest
from security.session_manager import SessionManager


@pytest.fixture
def sm():
    return SessionManager(max_sessions_per_user=3, session_timeout_minutes=60)


@pytest.mark.asyncio
class TestSessionCRUD:
    async def test_create_session(self, sm):
        session = await sm.create_session("u1", "127.0.0.1", "Mozilla/5.0")
        assert session.user_id == "u1"
        assert session.is_active

    async def test_get_session(self, sm):
        session = await sm.create_session("u1", "127.0.0.1", "Mozilla/5.0")
        retrieved = await sm.get_session(session.id)
        assert retrieved is not None

    async def test_revoke_session(self, sm):
        session = await sm.create_session("u1")
        result = await sm.revoke_session(session.id)
        assert result is True
        retrieved = await sm.get_session(session.id)
        assert retrieved is None


@pytest.mark.asyncio
class TestSessionLimits:
    async def test_max_sessions_enforced(self, sm):
        for i in range(5):
            await sm.create_session("u1", f"10.0.0.{i}", f"agent{i}")
        active = await sm.get_active_sessions("u1")
        assert len(active) <= 3

    async def test_revoke_other_sessions(self, sm):
        s1 = await sm.create_session("u1")
        s2 = await sm.create_session("u1")
        s3 = await sm.create_session("u1")
        count = await sm.revoke_other_sessions("u1", s2.id)
        assert count == 2


@pytest.mark.asyncio
class TestSessionRevocation:
    async def test_revoke_all_user_sessions(self, sm):
        await sm.create_session("u1")
        await sm.create_session("u1")
        count = await sm.revoke_all_user_sessions("u1")
        assert count == 2
        active = await sm.get_active_sessions("u1")
        assert len(active) == 0
