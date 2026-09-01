"""Tests for api/routes/agents.py."""

import pytest
from tests.conftest import _register_user, _auth_header


class TestAgentsList:
    @pytest.mark.asyncio
    async def test_list_agents_requires_auth(self, client):
        resp = await client.get("/api/v1/agents")
        assert resp.status_code in (401, 403)

    @pytest.mark.asyncio
    async def test_list_agents_returns_data(self, client):
        reg = await _register_user(client)
        resp = await client.get(
            "/api/v1/agents",
            headers=_auth_header(reg["access_token"]),
        )
        assert resp.status_code == 200
        assert "agents" in resp.json()


class TestAgentDetail:
    @pytest.mark.asyncio
    async def test_get_agent_requires_auth(self, client):
        resp = await client.get("/api/v1/agents/test-agent")
        assert resp.status_code in (401, 403)

    @pytest.mark.asyncio
    async def test_get_agent_returns_data(self, client):
        reg = await _register_user(client)
        resp = await client.get(
            "/api/v1/agents/my-agent-id",
            headers=_auth_header(reg["access_token"]),
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["agent_id"] == "my-agent-id"
