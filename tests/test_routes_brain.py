"""Tests for api/routes/brain.py."""

import pytest
from tests.conftest import _register_user, _auth_header


class TestBrainStatus:
    @pytest.mark.asyncio
    async def test_brain_status_requires_auth(self, client):
        resp = await client.get("/api/v1/brain/status")
        assert resp.status_code in (401, 403)

    @pytest.mark.asyncio
    async def test_brain_status_returns_data(self, client):
        reg = await _register_user(client)
        resp = await client.get(
            "/api/v1/brain/status",
            headers=_auth_header(reg["access_token"]),
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "user" in data
        assert "status" in data
