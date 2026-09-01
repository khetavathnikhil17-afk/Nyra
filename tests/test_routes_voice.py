"""Tests for api/routes/voice.py."""

import pytest
from tests.conftest import _register_user, _auth_header


class TestVoiceSessions:
    @pytest.mark.asyncio
    async def test_list_sessions_requires_auth(self, client):
        resp = await client.get("/api/v1/voice/sessions")
        assert resp.status_code in (401, 403)

    @pytest.mark.asyncio
    async def test_list_sessions_returns_data(self, client):
        reg = await _register_user(client)
        resp = await client.get(
            "/api/v1/voice/sessions",
            headers=_auth_header(reg["access_token"]),
        )
        assert resp.status_code == 200
        assert "sessions" in resp.json()

    @pytest.mark.asyncio
    async def test_create_session_requires_auth(self, client):
        resp = await client.post("/api/v1/voice/sessions")
        assert resp.status_code in (401, 403)

    @pytest.mark.asyncio
    async def test_create_session_returns_data(self, client):
        reg = await _register_user(client)
        resp = await client.post(
            "/api/v1/voice/sessions",
            headers=_auth_header(reg["access_token"]),
        )
        assert resp.status_code == 200
        assert "session_id" in resp.json()
