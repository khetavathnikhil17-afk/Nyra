"""Tests for api/routes/admin.py — full coverage."""

import pytest
from tests.conftest import _create_user, _register_user, _auth_header, TEST_PASSWORD
from database.engine import async_session_factory
from database.models import UserModel
from api.auth import hash_password


async def _create_admin_via_api(client) -> str:
    """Register a user via API, promote to admin in DB, login to get token."""
    username = f"admin_{__import__('uuid').uuid4().hex[:8]}"
    email = f"{username}@test.com"

    # Register via API
    reg = await _register_user(client, username=username, email=email)

    # Promote to admin directly in DB
    async with async_session_factory() as session:
        from sqlalchemy import select
        result = await session.execute(
            select(UserModel).where(UserModel.email == email)
        )
        user = result.scalar_one()
        user.is_admin = True
        await session.commit()

    # Login to get token (now sees admin=True)
    resp = await client.post("/auth/login", json={
        "email": email, "password": TEST_PASSWORD,
    })
    assert resp.status_code == 200
    return resp.json()["access_token"]


class TestAdminRequireAdmin:
    @pytest.mark.asyncio
    async def test_admin_endpoints_require_auth(self, client):
        endpoints = [
            "/admin/health",
            "/admin/metrics",
            "/admin/users",
            "/admin/users/stats",
            "/admin/analytics",
            "/admin/audit",
            "/admin/feature-flags",
            "/admin/jobs",
        ]
        for path in endpoints:
            resp = await client.get(path)
            assert resp.status_code in (401, 403), f"{path} should require auth"

    @pytest.mark.asyncio
    async def test_admin_endpoints_require_admin_role(self, client):
        reg = await _register_user(client)
        token = reg["access_token"]

        endpoints = [
            "/admin/health",
            "/admin/metrics",
            "/admin/users",
            "/admin/users/stats",
            "/admin/analytics",
            "/admin/audit",
            "/admin/feature-flags",
            "/admin/jobs",
        ]
        for path in endpoints:
            resp = await client.get(path, headers=_auth_header(token))
            assert resp.status_code == 403, f"{path} should require admin"


class TestAdminHealth:
    @pytest.mark.asyncio
    async def test_admin_health_success(self, client):
        token = await _create_admin_via_api(client)
        resp = await client.get("/admin/health", headers=_auth_header(token))
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] in ("healthy", "degraded")
        assert "database" in data


class TestAdminMetrics:
    @pytest.mark.asyncio
    async def test_admin_metrics_returns_counts(self, client):
        token = await _create_admin_via_api(client)
        resp = await client.get("/admin/metrics", headers=_auth_header(token))
        assert resp.status_code == 200
        data = resp.json()
        assert "users" in data
        assert "conversations" in data
        assert "files" in data
        assert "notifications" in data
        assert "background_jobs" in data


class TestAdminUsers:
    @pytest.mark.asyncio
    async def test_list_users(self, client):
        token = await _create_admin_via_api(client)
        resp = await client.get("/admin/users", headers=_auth_header(token))
        assert resp.status_code == 200
        data = resp.json()
        assert "users" in data
        assert "offset" in data
        assert "limit" in data

    @pytest.mark.asyncio
    async def test_user_stats(self, client):
        token = await _create_admin_via_api(client)
        resp = await client.get("/admin/users/stats", headers=_auth_header(token))
        assert resp.status_code == 200
        data = resp.json()
        assert "total_users" in data
        assert "active_users" in data
        assert "verified_users" in data
        assert "admin_users" in data


class TestAdminAnalytics:
    @pytest.mark.asyncio
    async def test_platform_analytics(self, client):
        token = await _create_admin_via_api(client)
        resp = await client.get("/admin/analytics", headers=_auth_header(token))
        assert resp.status_code == 200
        data = resp.json()
        assert "total_events" in data
        assert "event_breakdown" in data


class TestAdminAudit:
    @pytest.mark.asyncio
    async def test_get_audit_logs(self, client):
        token = await _create_admin_via_api(client)
        resp = await client.get("/admin/audit", headers=_auth_header(token))
        assert resp.status_code == 200
        data = resp.json()
        assert "logs" in data

    @pytest.mark.asyncio
    async def test_get_audit_logs_with_filters(self, client):
        token = await _create_admin_via_api(client)
        resp = await client.get(
            "/admin/audit",
            params={"limit": 10},
            headers=_auth_header(token),
        )
        assert resp.status_code == 200


class TestAdminFeatureFlags:
    @pytest.mark.asyncio
    async def test_list_feature_flags(self, client):
        token = await _create_admin_via_api(client)
        resp = await client.get("/admin/feature-flags", headers=_auth_header(token))
        assert resp.status_code == 200
        assert "flags" in resp.json()

    @pytest.mark.asyncio
    async def test_create_feature_flag(self, client):
        token = await _create_admin_via_api(client)
        resp = await client.post(
            "/admin/feature-flags",
            params={"key": "test_flag", "name": "Test Flag"},
            headers=_auth_header(token),
        )
        assert resp.status_code == 200
        assert resp.json()["created"] is True

    @pytest.mark.asyncio
    async def test_update_feature_flag(self, client):
        token = await _create_admin_via_api(client)

        # Create a flag first
        await client.post(
            "/admin/feature-flags",
            params={"key": "upd_flag", "name": "Upd Flag"},
            headers=_auth_header(token),
        )

        # Update it
        resp = await client.put(
            "/admin/feature-flags/upd_flag",
            params={"is_enabled": True},
            headers=_auth_header(token),
        )
        assert resp.status_code == 200
        assert resp.json()["updated"] is True

    @pytest.mark.asyncio
    async def test_update_feature_flag_not_found(self, client):
        token = await _create_admin_via_api(client)
        resp = await client.put(
            "/admin/feature-flags/nonexistent",
            params={"is_enabled": True},
            headers=_auth_header(token),
        )
        assert resp.status_code == 404


class TestAdminJobs:
    @pytest.mark.asyncio
    async def test_list_jobs(self, client):
        token = await _create_admin_via_api(client)
        resp = await client.get("/admin/jobs", headers=_auth_header(token))
        assert resp.status_code == 200
        assert "jobs" in resp.json()
