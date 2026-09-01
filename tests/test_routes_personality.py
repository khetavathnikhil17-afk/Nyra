"""Tests for api/routes/personality.py."""

import pytest
from tests.conftest import _register_user, _auth_header


class TestPersonalityProfile:
    @pytest.mark.asyncio
    async def test_get_profile_requires_auth(self, client):
        resp = await client.get("/api/v1/personality/profile")
        assert resp.status_code in (401, 403)

    @pytest.mark.asyncio
    async def test_get_profile_returns_data(self, client):
        reg = await _register_user(client)
        resp = await client.get(
            "/api/v1/personality/profile",
            headers=_auth_header(reg["access_token"]),
        )
        assert resp.status_code == 200
        assert "profile" in resp.json()
