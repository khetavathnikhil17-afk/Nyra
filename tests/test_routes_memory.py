"""Tests for api/routes/memory.py."""

import pytest
from tests.conftest import _register_user, _auth_header


class TestMemoryList:
    @pytest.mark.asyncio
    async def test_list_memories_requires_auth(self, client):
        resp = await client.get("/api/v1/memory")
        assert resp.status_code in (401, 403)

    @pytest.mark.asyncio
    async def test_list_memories_returns_data(self, client):
        reg = await _register_user(client)
        resp = await client.get(
            "/api/v1/memory",
            headers=_auth_header(reg["access_token"]),
        )
        assert resp.status_code == 200
        assert "memories" in resp.json()


class TestMemoryAdd:
    @pytest.mark.asyncio
    async def test_add_memory_requires_auth(self, client):
        resp = await client.post("/api/v1/memory")
        assert resp.status_code in (401, 403)

    @pytest.mark.asyncio
    async def test_add_memory_returns_data(self, client):
        reg = await _register_user(client)
        resp = await client.post(
            "/api/v1/memory?content=test_message",
            headers=_auth_header(reg["access_token"]),
        )
        assert resp.status_code == 200
        assert "message" in resp.json()
