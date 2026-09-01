import os
import uuid
os.environ.setdefault("SECRET_KEY", "test-secret-key-for-testing-only-32chars!!")
os.environ.setdefault("ACCESS_TOKEN_EXPIRE_MINUTES", "15")
os.environ.setdefault("REFRESH_TOKEN_EXPIRE_DAYS", "3")

import pytest
from httpx import AsyncClient, ASGITransport
from nyra.main import app
from database.engine import init_db, async_session_factory
from database.models import (
    UserModel,
    NotificationModel,
    ConversationModel,
    FeatureFlagModel,
)
from sqlalchemy import delete, text
from sqlalchemy.ext.asyncio import AsyncSession
from api.auth import hash_password

# Initialize security services for test environment (lifespan doesn't run in tests)
from api.auth import init_security_services
init_security_services()

# Initialize observability stack for test environment (lifespan doesn't run in tests)
from observability.health_checks import (
    HealthCheckRegistry,
    default_database_check,
    default_cache_check,
)
from observability.ai_tracing import AITracer
from observability.memory_metrics import MemoryMetricsCollector
from observability.tool_metrics import ToolMetricsCollector
from observability.metrics_collector import MetricsCollector
from observability.diagnostics import DiagnosticsCollector
from observability.graceful_shutdown import GracefulShutdownManager

_health_registry = HealthCheckRegistry()
_health_registry.register("database", default_database_check, critical=True)
_health_registry.register("cache", default_cache_check, critical=False)

from services.cache_service import CacheService
from services.background_tasks import BackgroundTaskService

_cache_service = CacheService(redis_url=None, default_ttl_seconds=300)

app.state.health_registry = _health_registry
app.state.ai_tracer = AITracer()
app.state.memory_metrics = MemoryMetricsCollector()
app.state.tool_metrics = ToolMetricsCollector()
app.state.metrics_collector = MetricsCollector(
    ai_tracer=app.state.ai_tracer,
    memory_metrics=app.state.memory_metrics,
    tool_metrics=app.state.tool_metrics,
    health_registry=_health_registry,
)
app.state.diagnostics_collector = DiagnosticsCollector()
app.state.shutdown_manager = GracefulShutdownManager()
app.state.cache_service = _cache_service
app.state.background_tasks = BackgroundTaskService(max_concurrent=4)

# Clear the threat detector singleton between tests to prevent IP blocking
import api.middleware as _mw


@pytest.fixture(autouse=True)
async def setup_db():
    """Ensure tables exist before each test."""
    await init_db()
    yield


@pytest.fixture(autouse=True)
async def clean_db(setup_db):
    """Clean all tables before each test (depends on setup_db)."""
    async with async_session_factory() as session:
        # Delete from all tables in dependency order
        tables = [
            "ai_conversation_summaries",
            "ai_memory_metadata",
            "ai_state",
            "analytics_events",
            "audit_logs",
            "background_jobs",
            "user_sessions",
            "notifications",
            "file_uploads",
            "conversation_messages",
            "conversations",
            "user_settings",
            "user_profiles",
            "feature_flags",
            "users",
        ]
        for table in tables:
            try:
                await session.execute(text(f"DELETE FROM {table}"))
            except Exception:
                pass  # Table may not exist yet
        await session.commit()
    yield


@pytest.fixture(autouse=True)
async def reset_threat_detector():
    """Reset threat detector state between tests to prevent IP auto-blocking."""
    detector = _mw.get_threat_detector()
    detector._events.clear()
    detector._ip_threats.clear()
    detector._user_threats.clear()
    detector._blocked_ips.clear()
    yield
    detector = _mw.get_threat_detector()
    detector._events.clear()
    detector._ip_threats.clear()
    detector._user_threats.clear()
    detector._blocked_ips.clear()


@pytest.fixture(autouse=True)
def reset_rate_limiter():
    """Reset rate limiter state between tests to prevent 429 cascade."""
    from api.auth import get_rate_limiter
    rl = get_rate_limiter()
    rl._request_counts.clear()
    rl._block_until.clear()
    rl._login_attempts.clear()
    yield
    rl = get_rate_limiter()
    rl._request_counts.clear()
    rl._block_until.clear()
    rl._login_attempts.clear()


@pytest.fixture
async def db():
    """Provide a fresh database session for service tests."""
    async with async_session_factory() as session:
        yield session
        await session.rollback()


@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


# ═══════════════════════════════════════════════════════════════════════════════
# Factories
# ═══════════════════════════════════════════════════════════════════════════════


TEST_PASSWORD = "Xy#9kL!mN2@bQ"


async def _create_user(
    db: AsyncSession,
    *,
    username: str | None = None,
    email: str | None = None,
    password: str = TEST_PASSWORD,
    is_admin: bool = False,
    is_active: bool = True,
) -> UserModel:
    user = UserModel(
        username=username or f"user_{uuid.uuid4().hex[:8]}",
        email=email or f"{uuid.uuid4().hex[:8]}@test.com",
        hashed_password=hash_password(password),
        is_admin=is_admin,
        is_active=is_active,
    )
    db.add(user)
    await db.flush()
    return user


async def _create_notification(
    db: AsyncSession,
    *,
    user_id: str,
    type: str = "in_app",
    title: str = "Test Notification",
    body: str = "Test body",
    is_read: bool = False,
) -> NotificationModel:
    notif = NotificationModel(
        user_id=user_id,
        type=type,
        title=title,
        body=body,
        is_read=is_read,
    )
    db.add(notif)
    await db.flush()
    return notif


async def _create_conversation(
    db: AsyncSession,
    *,
    user_id: str,
    title: str = "Test Conversation",
    message_count: int = 0,
) -> ConversationModel:
    conv = ConversationModel(
        user_id=user_id,
        title=title,
        message_count=message_count,
    )
    db.add(conv)
    await db.flush()
    return conv


async def _create_feature_flag(
    db: AsyncSession,
    *,
    key: str | None = None,
    name: str = "Test Flag",
    is_enabled: bool = True,
    rollout_percentage: int = 100,
    environment: str = "all",
    allowed_user_ids: list | None = None,
    denied_user_ids: list | None = None,
) -> FeatureFlagModel:
    flag = FeatureFlagModel(
        key=key or f"flag_{uuid.uuid4().hex[:8]}",
        name=name,
        is_enabled=is_enabled,
        rollout_percentage=rollout_percentage,
        environment=environment,
        allowed_user_ids=allowed_user_ids,
        denied_user_ids=denied_user_ids,
    )
    db.add(flag)
    await db.flush()
    return flag


async def _register_user(client: AsyncClient, **overrides) -> dict:
    """Register a user via the API and return the response JSON."""
    data = {
        "username": overrides.get("username", f"apiuser_{uuid.uuid4().hex[:8]}"),
        "email": overrides.get("email", f"api_{uuid.uuid4().hex[:8]}@test.com"),
        "password": overrides.get("password", TEST_PASSWORD),
    }
    resp = await client.post("/auth/register", json=data)
    assert resp.status_code == 201, f"Register failed: {resp.text}"
    return resp.json()


def _auth_header(access_token: str) -> dict:
    return {"Authorization": f"Bearer {access_token}"}
