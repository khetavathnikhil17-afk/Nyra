"""Tests for services/audit_service.py."""

import pytest
from datetime import datetime, timedelta, timezone
from tests.conftest import _create_user


class TestAuditLog:
    @pytest.mark.asyncio
    async def test_log_entry(self, db):
        from services.audit_service import AuditService

        user = await _create_user(db)
        svc = AuditService(db)
        entry = await svc.log(
            user_id=user.id,
            action="user.login",
            resource_type="session",
            resource_id="sess-1",
            details={"browser": "Chrome"},
            ip_address="1.2.3.4",
            user_agent="Mozilla/5.0",
        )
        assert entry.user_id == user.id
        assert entry.action == "user.login"
        assert entry.resource_type == "session"
        assert entry.details_json == {"browser": "Chrome"}

    @pytest.mark.asyncio
    async def test_log_no_user(self, db):
        from services.audit_service import AuditService

        svc = AuditService(db)
        entry = await svc.log(
            action="system.startup",
            resource_type="system",
        )
        assert entry.user_id is None


class TestAuditGetLogs:
    @pytest.mark.asyncio
    async def test_get_logs_all(self, db):
        from services.audit_service import AuditService

        user = await _create_user(db)
        svc = AuditService(db)
        await svc.log(user_id=user.id, action="a", resource_type="r1")
        await svc.log(user_id=user.id, action="b", resource_type="r2")
        await svc.log(user_id=user.id, action="a", resource_type="r1")

        logs = await svc.get_logs()
        assert len(logs) == 3

    @pytest.mark.asyncio
    async def test_get_logs_by_user(self, db):
        from services.audit_service import AuditService

        user = await _create_user(db)
        svc = AuditService(db)
        await svc.log(user_id=user.id, action="a", resource_type="r")
        await svc.log(action="b", resource_type="r")

        logs = await svc.get_logs(user_id=user.id)
        assert len(logs) == 1

    @pytest.mark.asyncio
    async def test_get_logs_by_action(self, db):
        from services.audit_service import AuditService

        user = await _create_user(db)
        svc = AuditService(db)
        await svc.log(user_id=user.id, action="login", resource_type="session")
        await svc.log(user_id=user.id, action="logout", resource_type="session")

        logs = await svc.get_logs(action="login")
        assert len(logs) == 1

    @pytest.mark.asyncio
    async def test_get_logs_by_resource_type(self, db):
        from services.audit_service import AuditService

        user = await _create_user(db)
        svc = AuditService(db)
        await svc.log(user_id=user.id, action="a", resource_type="session")
        await svc.log(user_id=user.id, action="b", resource_type="user")

        logs = await svc.get_logs(resource_type="session")
        assert len(logs) == 1

    @pytest.mark.asyncio
    async def test_get_logs_with_since(self, db):
        from services.audit_service import AuditService

        user = await _create_user(db)
        svc = AuditService(db)
        await svc.log(user_id=user.id, action="a", resource_type="r")

        future = datetime.now(timezone.utc) + timedelta(hours=1)
        logs = await svc.get_logs(since=future)
        assert len(logs) == 0

    @pytest.mark.asyncio
    async def test_get_logs_offset_limit(self, db):
        from services.audit_service import AuditService

        user = await _create_user(db)
        svc = AuditService(db)
        for i in range(5):
            await svc.log(user_id=user.id, action=f"act{i}", resource_type="r")

        logs = await svc.get_logs(offset=1, limit=2)
        assert len(logs) == 2


class TestAuditUserActivity:
    @pytest.mark.asyncio
    async def test_get_user_activity(self, db):
        from services.audit_service import AuditService

        user = await _create_user(db)
        svc = AuditService(db)
        await svc.log(user_id=user.id, action="login", resource_type="session")
        await svc.log(user_id=user.id, action="view", resource_type="page")

        activity = await svc.get_user_activity(user.id, days=30)
        assert len(activity) == 2
        assert "action" in activity[0]
        assert "created_at" in activity[0]


class TestAuditSummaries:
    @pytest.mark.asyncio
    async def test_action_summary(self, db):
        from services.audit_service import AuditService

        user = await _create_user(db)
        svc = AuditService(db)
        await svc.log(user_id=user.id, action="login", resource_type="r")
        await svc.log(user_id=user.id, action="login", resource_type="r")
        await svc.log(user_id=user.id, action="logout", resource_type="r")

        summary = await svc.get_action_summary()
        assert len(summary) == 2
        actions = {s["action"]: s["count"] for s in summary}
        assert actions["login"] == 2
        assert actions["logout"] == 1

    @pytest.mark.asyncio
    async def test_resource_summary(self, db):
        from services.audit_service import AuditService

        user = await _create_user(db)
        svc = AuditService(db)
        await svc.log(user_id=user.id, action="a", resource_type="session")
        await svc.log(user_id=user.id, action="b", resource_type="session")
        await svc.log(user_id=user.id, action="c", resource_type="user")

        summary = await svc.get_resource_summary()
        assert len(summary) == 2

    @pytest.mark.asyncio
    async def test_action_summary_with_since(self, db):
        from services.audit_service import AuditService

        user = await _create_user(db)
        svc = AuditService(db)
        await svc.log(user_id=user.id, action="login", resource_type="r")

        future = datetime.now(timezone.utc) + timedelta(hours=1)
        summary = await svc.get_action_summary(since=future)
        assert len(summary) == 0


class TestAuditSecurityEvents:
    @pytest.mark.asyncio
    async def test_get_security_events(self, db):
        from services.audit_service import AuditService

        user = await _create_user(db)
        svc = AuditService(db)
        await svc.log(user_id=user.id, action="user.login", resource_type="session")
        await svc.log(user_id=user.id, action="user.login_failed", resource_type="session")
        await svc.log(user_id=user.id, action="page.view", resource_type="page")

        events = await svc.get_security_events(days=7)
        security_actions = {e.action for e in events}
        assert "user.login" in security_actions
        assert "page.view" not in security_actions


class TestAuditCleanup:
    @pytest.mark.asyncio
    async def test_cleanup_old_logs(self, db):
        from services.audit_service import AuditService

        user = await _create_user(db)
        svc = AuditService(db)
        await svc.log(user_id=user.id, action="a", resource_type="r")

        count = await svc.cleanup_old_logs(days=0)
        assert count >= 0
