import pytest
from security.threat_detection import ThreatDetector
from security.interfaces import ThreatType


@pytest.fixture
def td():
    return ThreatDetector()


@pytest.mark.asyncio
class TestThreatReporting:
    async def test_report_threat(self, td):
        event = await td.report_threat(
            ThreatType.SQL_INJECTION, "10.0.0.1", path="/api/users",
        )
        assert event.threat_type == ThreatType.SQL_INJECTION
        assert event.source_ip == "10.0.0.1"

    async def test_auto_block_ip(self, td):
        for _ in range(11):
            await td.report_threat(ThreatType.XSS_ATTACK, "10.0.0.1")
        assert await td.is_ip_blocked("10.0.0.1")


@pytest.mark.asyncio
class TestIPBlocking:
    async def test_block_ip(self, td):
        await td.block_ip("10.0.0.1", 60)
        assert await td.is_ip_blocked("10.0.0.1")

    async def test_unblock_ip(self, td):
        await td.block_ip("10.0.0.1")
        await td.unblock_ip("10.0.0.1")
        assert not await td.is_ip_blocked("10.0.0.1")


@pytest.mark.asyncio
class TestRequestScanning:
    async def test_scan_sql_injection(self, td):
        threats = await td.scan_request(
            path="/api", query="id=1' OR '1'='1", ip_address="10.0.0.1",
        )
        assert any(t.threat_type == ThreatType.SQL_INJECTION for t in threats)

    async def test_scan_xss(self, td):
        threats = await td.scan_request(
            path="/api", body="<script>alert(1)</script>", ip_address="10.0.0.1",
        )
        assert any(t.threat_type == ThreatType.XSS_ATTACK for t in threats)

    async def test_clean_request_no_threats(self, td):
        threats = await td.scan_request(
            path="/api/users", query="id=1", ip_address="10.0.0.1",
        )
        assert len(threats) == 0


@pytest.mark.asyncio
class TestThreatSummary:
    async def test_summary(self, td):
        await td.report_threat(ThreatType.SQL_INJECTION, "10.0.0.1")
        await td.report_threat(ThreatType.XSS_ATTACK, "10.0.0.2")
        summary = await td.get_threat_summary(minutes=60)
        assert summary["total_threats"] == 2
