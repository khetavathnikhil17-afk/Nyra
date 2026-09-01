import pytest
from agent_framework.approval_manager import ApprovalManager
from agent_framework.interfaces import ApprovalRiskLevel, ApprovalStatus


@pytest.fixture
def am():
    return ApprovalManager(default_timeout_seconds=300.0)


@pytest.mark.asyncio
class TestApprovalRequest:
    async def test_request_approval(self, am):
        req = await am.request_approval(
            user_id="u1",
            action="send_email",
            description="Send welcome email",
        )
        assert req.user_id == "u1"
        assert req.status == ApprovalStatus.PENDING
        assert req.risk_level == ApprovalRiskLevel.HIGH

    async def test_approve(self, am):
        req = await am.request_approval("u1", "delete_file", "Delete old logs")
        result = await am.approve(req.id, "Approved by user")
        assert result.status == ApprovalStatus.APPROVED

    async def test_deny(self, am):
        req = await am.request_approval("u1", "send_email", "Send email")
        result = await am.deny(req.id, "Not now")
        assert result.status == ApprovalStatus.DENIED

    async def test_check_expired(self, am):
        req = await am.request_approval(
            "u1", "send_email", "Send", timeout_seconds=0.1,
        )
        import asyncio
        await asyncio.sleep(0.2)
        checked = await am.check_approval(req.id)
        assert checked.status == ApprovalStatus.EXPIRED


@pytest.mark.asyncio
class TestRiskClassification:
    def test_high_risk(self, am):
        assert am.classify_risk("send_email") == ApprovalRiskLevel.HIGH
        assert am.classify_risk("delete_file") == ApprovalRiskLevel.HIGH

    def test_medium_risk(self, am):
        assert am.classify_risk("file_upload") == ApprovalRiskLevel.MEDIUM
        assert am.classify_risk("api_request") == ApprovalRiskLevel.MEDIUM

    def test_low_risk(self, am):
        assert am.classify_risk("get_weather") == ApprovalRiskLevel.LOW

    def test_requires_approval(self, am):
        assert am.requires_approval("send_email") is True
        assert am.requires_approval("get_weather") is False


@pytest.mark.asyncio
class TestApprovalStats:
    async def test_stats(self, am):
        await am.request_approval("u1", "send_email", "email")
        await am.request_approval("u1", "get_weather", "weather")
        stats = await am.get_stats("u1")
        assert stats["total"] == 2
        assert stats["pending"] == 2
