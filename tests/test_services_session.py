"""Tests for services/session_service.py."""

import pytest
from datetime import datetime, timedelta, timezone
from tests.conftest import _create_user


class TestSessionCreate:
    @pytest.mark.asyncio
    async def test_create_session(self, db):
        from services.session_service import SessionService

        user = await _create_user(db)
        svc = SessionService(db)
        session = await svc.create_session(
            user.id, "test-token-123", ip_address="1.2.3.4", user_agent="Mozilla",
        )
        assert session.user_id == user.id
        assert session.is_active is True
        assert session.ip_address == "1.2.3.4"
        assert session.user_agent == "Mozilla"
        assert session.expires_at > datetime.now(timezone.utc)

    @pytest.mark.asyncio
    async def test_create_session_token_hash(self, db):
        from services.session_service import SessionService

        user = await _create_user(db)
        svc = SessionService(db)
        session = await svc.create_session(user.id, "my-token")
        assert len(session.token_hash) == 64  # SHA-256 hex


class TestSessionGet:
    @pytest.mark.asyncio
    async def test_get_session(self, db):
        from services.session_service import SessionService

        user = await _create_user(db)
        svc = SessionService(db)
        session = await svc.create_session(user.id, "tok")
        retrieved = await svc.get_session(session.id)
        assert retrieved is not None
        assert retrieved.id == session.id

    @pytest.mark.asyncio
    async def test_get_session_not_found(self, db):
        from services.session_service import SessionService

        svc = SessionService(db)
        result = await svc.get_session("nonexistent")
        assert result is None

    @pytest.mark.asyncio
    async def test_get_session_by_token(self, db):
        from services.session_service import SessionService

        user = await _create_user(db)
        svc = SessionService(db)
        await svc.create_session(user.id, "secret-token")
        found = await svc.get_session_by_token("secret-token")
        assert found is not None

    @pytest.mark.asyncio
    async def test_get_session_by_token_not_found(self, db):
        from services.session_service import SessionService

        svc = SessionService(db)
        result = await svc.get_session_by_token("no-such-token")
        assert result is None


class TestSessionUserListing:
    @pytest.mark.asyncio
    async def test_get_user_sessions_active_only(self, db):
        from services.session_service import SessionService

        user = await _create_user(db)
        svc = SessionService(db)
        s1 = await svc.create_session(user.id, "t1")
        s2 = await svc.create_session(user.id, "t2")
        await svc.revoke_session(s1.id)

        active = await svc.get_user_sessions(user.id, active_only=True)
        assert len(active) == 1
        assert active[0].id == s2.id

    @pytest.mark.asyncio
    async def test_get_user_sessions_all(self, db):
        from services.session_service import SessionService

        user = await _create_user(db)
        svc = SessionService(db)
        await svc.create_session(user.id, "t1")
        await svc.create_session(user.id, "t2")

        all_sessions = await svc.get_user_sessions(user.id, active_only=False)
        assert len(all_sessions) == 2


class TestSessionRevoke:
    @pytest.mark.asyncio
    async def test_revoke_session(self, db):
        from services.session_service import SessionService

        user = await _create_user(db)
        svc = SessionService(db)
        session = await svc.create_session(user.id, "tok")

        result = await svc.revoke_session(session.id)
        assert result is True

        retrieved = await svc.get_session(session.id)
        assert retrieved.is_active is False

    @pytest.mark.asyncio
    async def test_revoke_session_not_found(self, db):
        from services.session_service import SessionService

        svc = SessionService(db)
        result = await svc.revoke_session("nonexistent")
        assert result is False

    @pytest.mark.asyncio
    async def test_revoke_all_user_sessions(self, db):
        from services.session_service import SessionService

        user = await _create_user(db)
        svc = SessionService(db)
        s1 = await svc.create_session(user.id, "t1")
        s2 = await svc.create_session(user.id, "t2")
        s3 = await svc.create_session(user.id, "t3")

        count = await svc.revoke_all_user_sessions(user.id, except_session_id=s2.id)
        assert count == 2

        active = await svc.get_user_sessions(user.id)
        assert len(active) == 1
        assert active[0].id == s2.id


class TestSessionCleanup:
    @pytest.mark.asyncio
    async def test_cleanup_expired(self, db):
        from services.session_service import SessionService
        from database.models import UserSessionModel

        user = await _create_user(db)
        svc = SessionService(db)
        session = await svc.create_session(user.id, "tok")

        # Manually expire the session
        session.expires_at = datetime.now(timezone.utc) - timedelta(hours=1)
        await db.flush()

        count = await svc.cleanup_expired()
        assert count == 1

        retrieved = await svc.get_session(session.id)
        assert retrieved.is_active is False


class TestSessionMaxEnforcement:
    @pytest.mark.asyncio
    async def test_enforce_max_sessions(self, db):
        from services.session_service import SessionService

        user = await _create_user(db)
        svc = SessionService(db, max_sessions_per_user=3)

        sessions = []
        for i in range(5):
            s = await svc.create_session(user.id, f"tok-{i}")
            sessions.append(s)

        active = await svc.get_user_sessions(user.id)
        assert len(active) <= 3


class TestSessionServiceProperties:
    @pytest.mark.asyncio
    async def test_active_session_count_placeholder(self, db):
        from services.session_service import SessionService

        svc = SessionService(db)
        assert svc.active_session_count == 0
