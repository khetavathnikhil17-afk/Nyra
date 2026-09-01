import pytest
from security.audit_logger import AuditLogger
from security.interfaces import AuditAction


@pytest.fixture
def al():
    return AuditLogger()


@pytest.mark.asyncio
class TestAuditLogging:
    async def test_log_entry(self, al):
        entry_id = await al.log(
            AuditAction.LOGIN, user_id="u1", ip_address="10.0.0.1",
        )
        assert entry_id is not None

    async def test_query_entries(self, al):
        await al.log(AuditAction.LOGIN, user_id="u1")
        await al.log(AuditAction.LOGOUT, user_id="u1")
        entries = await al.query(user_id="u1")
        assert len(entries) == 2

    async def test_query_by_action(self, al):
        await al.log(AuditAction.LOGIN, user_id="u1")
        await al.log(AuditAction.LOGIN_FAILED, user_id="u2")
        entries = await al.query(action=AuditAction.LOGIN_FAILED)
        assert len(entries) == 1

    async def test_failed_logins(self, al):
        for _ in range(3):
            await al.log(AuditAction.LOGIN_FAILED, user_id="u1", ip_address="10.0.0.1")
        fails = await al.get_failed_logins(user_id="u1")
        assert len(fails) == 3

    async def test_user_activity(self, al):
        await al.log(AuditAction.LOGIN, user_id="u1")
        activity = await al.get_user_activity("u1")
        assert len(activity) == 1
        assert activity[0]["action"] == "login"

    async def test_export_json(self, al):
        await al.log(AuditAction.LOGIN, user_id="u1")
        export = await al.export_entries(format="json")
        assert "login" in export

    async def test_stats(self, al):
        await al.log(AuditAction.LOGIN, user_id="u1")
        await al.log(AuditAction.LOGIN_FAILED, user_id="u1", success=False)
        stats = al.get_stats("u1")
        assert stats["total_entries"] == 2
        assert stats["failed_entries"] == 1
