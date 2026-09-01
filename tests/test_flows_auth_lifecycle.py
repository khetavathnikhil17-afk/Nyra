"""Integration tests — full auth lifecycle."""

import pytest
from tests.conftest import _register_user, _auth_header, TEST_PASSWORD


class TestAuthLifecycle:
    @pytest.mark.asyncio
    async def test_register_login_refresh_logout(self, client):
        # Register
        reg = await _register_user(client, username="lifecycle", email="lc@test.com")
        assert "access_token" in reg

        # Login
        login = await client.post("/auth/login", json={
            "email": "lc@test.com", "password": TEST_PASSWORD,
        })
        assert login.status_code == 200
        tokens = login.json()

        # Me
        me = await client.get("/auth/me", headers=_auth_header(tokens["access_token"]))
        assert me.status_code == 200
        assert me.json()["username"] == "lifecycle"

        # Refresh
        refresh = await client.post("/auth/refresh", json={
            "refresh_token": tokens["refresh_token"],
        })
        assert refresh.status_code == 200
        new_tokens = refresh.json()
        assert new_tokens["access_token"] != tokens["access_token"]

        # Me with new token
        me2 = await client.get("/auth/me", headers=_auth_header(new_tokens["access_token"]))
        assert me2.status_code == 200

        # Logout
        logout = await client.post(
            "/auth/logout",
            headers=_auth_header(new_tokens["access_token"]),
        )
        assert logout.status_code == 200

    @pytest.mark.asyncio
    async def test_refresh_token_rotation(self, client):
        reg = await _register_user(client, email="rot@test.com")

        # First refresh
        r1 = await client.post("/auth/refresh", json={
            "refresh_token": reg["refresh_token"],
        })
        assert r1.status_code == 200

        # Second refresh with old token should fail
        r2 = await client.post("/auth/refresh", json={
            "refresh_token": reg["refresh_token"],
        })
        assert r2.status_code == 401

    @pytest.mark.asyncio
    async def test_invalid_login_rejected(self, client):
        resp = await client.post("/auth/login", json={
            "email": "nobody@test.com", "password": "wrong",
        })
        assert resp.status_code == 401

    @pytest.mark.asyncio
    async def test_protected_endpoints_after_logout(self, client):
        reg = await _register_user(client, email="afterlogout@test.com")

        # Logout
        resp = await client.post(
            "/auth/logout",
            headers=_auth_header(reg["access_token"]),
        )
        assert resp.status_code == 200

        # Access token should be revoked after logout
        resp = await client.get("/auth/me", headers=_auth_header(reg["access_token"]))
        assert resp.status_code == 401
