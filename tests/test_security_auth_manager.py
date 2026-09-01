import pytest
from security.auth_manager import AuthManager
from security.interfaces import Permission, Role


@pytest.fixture
def am():
    return AuthManager(
        secret_key="test-secret-key-for-integration",
        access_expire_minutes=5,
        refresh_expire_days=1,
    )


@pytest.mark.asyncio
class TestAuthManagerInit:
    async def test_initialize(self, am):
        await am.initialize()

    async def test_properties_accessible(self, am):
        assert am.token_manager is not None
        assert am.session_manager is not None
        assert am.rbac is not None
        assert am.encryption is not None
        assert am.secrets is not None
        assert am.privacy is not None
        assert am.consent is not None
        assert am.audit is not None
        assert am.rate_limiter is not None
        assert am.security_headers is not None
        assert am.threat_detector is not None


class TestPasswordOperations:
    def test_hash_password(self, am):
        hashed = am.hash_password("MySecureP@ss!X9z")
        assert hashed != "MySecureP@ss!X9z"

    def test_verify_password(self, am):
        hashed = am.hash_password("correct_password")
        assert am.verify_password("correct_password", hashed)
        assert not am.verify_password("wrong_password", hashed)

    def test_validate_password(self, am):
        result = am.validate_password("MySecureP@ss!X9z")
        assert result["valid"]

    def test_validate_weak_password(self, am):
        result = am.validate_password("123")
        assert not result["valid"]


@pytest.mark.asyncio
class TestInputValidation:
    async def test_validate_clean_input(self, am):
        assert await am.validate_input("hello world")

    async def test_validate_sql_injection(self, am):
        assert not await am.validate_input("'; DROP TABLE users; --")


class TestSecurityHeaders:
    def test_get_headers(self, am):
        headers = am.get_security_headers()
        assert "Strict-Transport-Security" in headers
        assert "X-Frame-Options" in headers

    def test_sanitize_output(self, am):
        result = am.sanitize_output("<script>alert(1)</script>")
        assert "<script>" not in result


@pytest.mark.asyncio
class TestRequestScanning:
    async def test_scan_clean_request(self, am):
        result = await am.scan_request("/api/users", ip_address="10.0.0.1")
        assert result is True

    async def test_scan_malicious_request(self, am):
        result = await am.scan_request(
            "/api/users", query="id=1' OR '1'='1", ip_address="10.0.0.1",
        )
        assert result is False


@pytest.mark.asyncio
class TestAuditLogging:
    async def test_audit_log_created(self, am):
        await am.audit.log(Permission.READ_PROFILE, user_id="u1")
        entries = await am.audit.query(user_id="u1")
        assert len(entries) >= 1
