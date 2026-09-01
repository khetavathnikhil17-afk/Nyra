"""Tests for api/routes/health.py."""

import pytest


class TestHealthCheck:
    @pytest.mark.asyncio
    async def test_health_returns_200(self, client):
        resp = await client.get("/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "healthy"
        assert data["service"] == "nyra"
        assert "timestamp" in data

    @pytest.mark.asyncio
    async def test_liveness(self, client):
        resp = await client.get("/health/live")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "alive"

    @pytest.mark.asyncio
    async def test_readiness(self, client):
        resp = await client.get("/health/ready")
        # Returns 200 if all critical checks pass, 503 if any critical check fails or not initialized
        assert resp.status_code in (200, 503)
        data = resp.json()
        assert "status" in data
