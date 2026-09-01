import pytest
import time
from security.token_manager import TokenManager
from security.interfaces import Role, TokenType


@pytest.fixture
def tm():
    return TokenManager(
        secret_key="test-secret-key-for-testing",
        access_expire_minutes=5,
        refresh_expire_days=1,
    )


@pytest.mark.asyncio
class TestTokenCreation:
    async def test_create_token_pair(self, tm):
        pair = await tm.create_token_pair("user1", Role.USER, "device1")
        assert pair.access_token != ""
        assert pair.refresh_token != ""
        assert pair.user_id == "user1"

    async def test_create_with_role(self, tm):
        pair = await tm.create_token_pair("user1", Role.ADMIN)
        claims = await tm.verify_access_token(pair.access_token)
        assert claims.role == Role.ADMIN


@pytest.mark.asyncio
class TestTokenVerification:
    async def test_verify_valid_token(self, tm):
        pair = await tm.create_token_pair("user1")
        claims = await tm.verify_access_token(pair.access_token)
        assert claims.sub == "user1"
        assert claims.token_type == TokenType.ACCESS

    async def test_verify_invalid_token(self, tm):
        with pytest.raises(ValueError):
            await tm.verify_access_token("invalid.token.here")

    async def test_verify_revoked_token(self, tm):
        pair = await tm.create_token_pair("user1")
        claims = await tm.verify_access_token(pair.access_token)
        await tm.revoke_token(claims.jti)
        with pytest.raises(ValueError):
            await tm.verify_access_token(pair.access_token)

    async def test_verify_refresh_as_access_fails(self, tm):
        pair = await tm.create_token_pair("user1")
        with pytest.raises(ValueError):
            await tm.verify_access_token(pair.refresh_token)


@pytest.mark.asyncio
class TestTokenRefresh:
    async def test_refresh_tokens(self, tm):
        pair = await tm.create_token_pair("user1")
        new_pair = await tm.refresh_tokens(pair.refresh_token)
        assert new_pair.access_token != pair.access_token

    async def test_refresh_with_revoked_token(self, tm):
        pair = await tm.create_token_pair("user1")
        from jose import jwt
        payload = jwt.decode(pair.refresh_token, tm._secret_key, algorithms=[tm._algorithm])
        jti = payload.get("jti", "")
        await tm.revoke_token(jti)
        with pytest.raises(ValueError):
            await tm.refresh_tokens(pair.refresh_token)

    async def test_refresh_rotates_tokens(self, tm):
        pair = await tm.create_token_pair("user1")
        new_pair = await tm.refresh_tokens(pair.refresh_token)
        assert new_pair.access_token != pair.access_token
        assert new_pair.refresh_token != pair.refresh_token


@pytest.mark.asyncio
class TestTokenRevocation:
    async def test_revoke_token(self, tm):
        pair = await tm.create_token_pair("user1")
        claims = await tm.verify_access_token(pair.access_token)
        result = await tm.revoke_token(claims.jti)
        assert result is True

    async def test_revoke_all_user_tokens(self, tm):
        await tm.create_token_pair("user1")
        await tm.create_token_pair("user1")
        count = await tm.revoke_all_user_tokens("user1")
        assert count == 4  # 2 refresh + 2 access tokens


@pytest.mark.asyncio
class TestPasswordReset:
    async def test_create_and_verify_reset_token(self, tm):
        token = tm.create_password_reset_token("user1")
        user_id = tm.verify_password_reset_token(token)
        assert user_id == "user1"

    async def test_verify_invalid_reset_token(self, tm):
        result = tm.verify_password_reset_token("invalid")
        assert result is None
