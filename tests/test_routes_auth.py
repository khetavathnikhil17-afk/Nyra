"""Tests for api/routes/auth.py — full coverage."""

import pytest
from tests.conftest import _register_user, _auth_header, TEST_PASSWORD


class TestCSRFToken:
    @pytest.mark.asyncio
    async def test_csrf_token_returns_token(self, client):
        resp = await client.post("/auth/csrf-token")
        assert resp.status_code == 200
        assert "csrf_token" in resp.json()

    @pytest.mark.asyncio
    async def test_csrf_token_sets_cookie(self, client):
        resp = await client.post("/auth/csrf-token")
        assert "csrf_token" in resp.cookies


class TestRegister:
    @pytest.mark.asyncio
    async def test_register_success(self, client):
        resp = await client.post("/auth/register", json={
            "username": "newuser",
            "email": "new@test.com",
            "password": TEST_PASSWORD,
        })
        assert resp.status_code == 201
        data = resp.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["token_type"] == "bearer"
        assert "expires_in" in data

    @pytest.mark.asyncio
    async def test_register_weak_password(self, client):
        resp = await client.post("/auth/register", json={
            "username": "weakpw",
            "email": "weak@test.com",
            "password": "123",
        })
        assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_register_duplicate_email(self, client):
        await _register_user(client, email="dup@test.com")
        resp = await client.post("/auth/register", json={
            "username": "other",
            "email": "dup@test.com",
            "password": TEST_PASSWORD,
        })
        assert resp.status_code == 409

    @pytest.mark.asyncio
    async def test_register_duplicate_username(self, client):
        await _register_user(client, username="dupname")
        resp = await client.post("/auth/register", json={
            "username": "dupname",
            "email": "other@test.com",
            "password": TEST_PASSWORD,
        })
        assert resp.status_code == 409


class TestLogin:
    @pytest.mark.asyncio
    async def test_login_success(self, client):
        await _register_user(client, email="login@test.com", username="loginuser")
        resp = await client.post("/auth/login", json={
            "email": "login@test.com",
            "password": TEST_PASSWORD,
        })
        assert resp.status_code == 200
        assert "access_token" in resp.json()

    @pytest.mark.asyncio
    async def test_login_wrong_password(self, client):
        await _register_user(client, email="wp@test.com")
        resp = await client.post("/auth/login", json={
            "email": "wp@test.com",
            "password": "wrongpassword",
        })
        assert resp.status_code == 401

    @pytest.mark.asyncio
    async def test_login_nonexistent_user(self, client):
        resp = await client.post("/auth/login", json={
            "email": "ghost@test.com",
            "password": TEST_PASSWORD,
        })
        assert resp.status_code == 401


class TestRefreshToken:
    @pytest.mark.asyncio
    async def test_refresh_success(self, client):
        reg = await _register_user(client)
        resp = await client.post("/auth/refresh", json={
            "refresh_token": reg["refresh_token"],
        })
        assert resp.status_code == 200
        assert "access_token" in resp.json()

    @pytest.mark.asyncio
    async def test_refresh_invalid_token(self, client):
        resp = await client.post("/auth/refresh", json={
            "refresh_token": "invalid-token",
        })
        assert resp.status_code == 401


class TestLogout:
    @pytest.mark.asyncio
    async def test_logout_success(self, client):
        reg = await _register_user(client)
        resp = await client.post(
            "/auth/logout",
            headers=_auth_header(reg["access_token"]),
        )
        assert resp.status_code == 200
        assert "Logged out" in resp.json()["message"]


class TestMe:
    @pytest.mark.asyncio
    async def test_me_returns_user(self, client):
        reg = await _register_user(client, username="meuser", email="me@test.com")
        resp = await client.get(
            "/auth/me",
            headers=_auth_header(reg["access_token"]),
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["username"] == "meuser"
        assert data["email"] == "me@test.com"

    @pytest.mark.asyncio
    async def test_me_requires_auth(self, client):
        resp = await client.get("/auth/me")
        assert resp.status_code in (401, 403)

    @pytest.mark.asyncio
    async def test_me_invalid_token(self, client):
        resp = await client.get(
            "/auth/me",
            headers=_auth_header("bad-token"),
        )
        assert resp.status_code == 401
