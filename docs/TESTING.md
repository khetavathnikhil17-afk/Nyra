# Testing Guide

## Overview

Nyra uses pytest with pytest-asyncio for async test support and pytest-cov for coverage reporting. Tests are in the `tests/` directory.

---

## Running Tests

```bash
# Run all tests
python -m pytest tests/ -v

# Run specific test file
python -m pytest tests/test_services_session.py -v

# Run with coverage
python -m pytest tests/ --cov=. --cov-report=term-missing

# Run excluding known rate-limited tests
python -m pytest tests/ --ignore=tests/test_security_integration.py

# Run specific test class
python -m pytest tests/test_services_profile.py::TestProfileCreate -v

# Run with short traceback
python -m pytest tests/ --tb=short -q
```

---

## Test Structure

```
tests/
  conftest.py                          # Fixtures, factories, helpers
  test_auth.py                         # Auth endpoint tests
  test_performance_regression.py       # Performance regression tests
  test_security_hardening.py           # Security middleware tests
  test_services_media.py               # MediaService tests
  test_services_notification.py        # NotificationService tests
  test_services_session.py             # SessionService tests
  test_services_settings.py            # SettingsService tests
  test_services_profile.py             # ProfileService tests
  test_services_feature_flags.py       # FeatureFlagService tests
  test_services_analytics.py           # AnalyticsService tests
  test_services_audit.py               # AuditService tests
  test_routes_auth.py                  # Auth route tests
  test_routes_health.py                # Health route tests
  test_routes_brain.py                 # Brain route tests
  test_routes_memory.py                # Memory route tests
  test_routes_personality.py           # Personality route tests
  test_routes_voice.py                 # Voice route tests
  test_routes_agents.py                # Agents route tests
  test_routes_admin.py                 # Admin route tests
  test_flows_auth_lifecycle.py         # Auth lifecycle integration tests
  test_consent_manager.py              # ConsentManager tests
  test_error_handling.py               # Error handling tests
```

---

## Fixtures (conftest.py)

### Database Fixtures

| Fixture | Scope | Description |
|---------|-------|-------------|
| `setup_db` | function | Creates all tables before each test |
| `clean_db` | function | Deletes all data from all tables (autouse) |
| `db` | function | Fresh `AsyncSession` with rollback |

### Client Fixtures

| Fixture | Scope | Description |
|---------|-------|-------------|
| `client` | function | `AsyncClient` with ASGITransport |

### Security Fixtures

| Fixture | Scope | Description |
|---------|-------|-------------|
| `reset_threat_detector` | function | Clears threat detector state between tests (autouse) |

---

## Factories

Helper functions in `conftest.py` for creating test data:

```python
# Create a user in the database
user = await _create_user(db, username="test", email="test@test.com", is_admin=False)

# Create a notification
notif = await _create_notification(db, user_id=user.id, title="Hello")

# Create a conversation
conv = await _create_conversation(db, user_id=user.id, title="Chat")

# Create a feature flag
flag = await _create_feature_flag(db, key="my_flag", is_enabled=True)

# Register a user via the API (returns token dict)
tokens = await _register_user(client, username="apiuser", email="api@test.com")

# Create auth header
headers = _auth_header(tokens["access_token"])
```

---

## Writing Tests

### Service Tests

Service tests use the `db` fixture directly:

```python
@pytest.mark.asyncio
async def test_create_notification(self, db):
    from services.notification_service import NotificationService

    user = await _create_user(db)
    svc = NotificationService(db)
    notif = await svc.create_notification(
        user.id, type="in_app", title="Hello", body="World",
    )
    assert notif.user_id == user.id
```

### Route Tests

Route tests use the `client` fixture:

```python
@pytest.mark.asyncio
async def test_health_returns_200(self, client):
    resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "healthy"
```

### Integration Tests

Integration tests combine API calls:

```python
@pytest.mark.asyncio
async def test_register_login_refresh_logout(self, client):
    # Register
    reg = await _register_user(client, email="test@test.com")

    # Login
    login = await client.post("/auth/login", json={
        "email": "test@test.com", "password": TEST_PASSWORD,
    })
    assert login.status_code == 200

    # Refresh
    refresh = await client.post("/auth/refresh", json={
        "refresh_token": reg["refresh_token"],
    })
    assert refresh.status_code == 200

    # Logout
    logout = await client.post(
        "/auth/logout",
        headers=_auth_header(reg["access_token"]),
    )
    assert logout.status_code == 200
```

### Admin Tests

Admin tests create users via API, promote to admin in DB, then login:

```python
async def _create_admin_via_api(client) -> str:
    reg = await _register_user(client)
    async with async_session_factory() as session:
        from sqlalchemy import select
        result = await session.execute(
            select(UserModel).where(UserModel.email == reg["email"])
        )
        user = result.scalar_one()
        user.is_admin = True
        await session.commit()
    resp = await client.post("/auth/login", json={
        "email": reg["email"], "password": TEST_PASSWORD,
    })
    return resp.json()["access_token"]
```

---

## Coverage Configuration

In `pyproject.toml`:

```toml
[tool.coverage.run]
source = ["services", "api", "security", "database", "brain", "config"]
omit = ["tests/*", "*/migrations/*", "*/__pycache__/*", "skills/builtin/*"]

[tool.coverage.report]
exclude_lines = [
    "pragma: no cover",
    "if TYPE_CHECKING:",
    "raise NotImplementedError",
]
show_missing = true
```

### Current Coverage (Target Areas)

| Module | Coverage |
|--------|----------|
| `services/session_service.py` | 100% |
| `services/settings_service.py` | 100% |
| `security/consent_manager.py` | 100% |
| `services/audit_service.py` | 98% |
| `services/profile_service.py` | 97% |
| `services/notification_service.py` | 97% |
| `services/analytics_service.py` | 96% |
| `services/feature_flags.py` | 94% |
| `api/middleware.py` | 92% |
| `database/models.py` | 100% |

---

## Known Issues

### Rate Limiting

Running the full test suite triggers rate limiting (HTTP 429) because many tests make auth requests in sequence. This is expected behavior — the rate limiter works correctly.

**Workaround:** Run test files individually or in small batches:

```bash
python -m pytest tests/test_services_session.py tests/test_services_profile.py -v
```

### SQLite Locking

Concurrent writes to SQLite can cause `database is locked` errors. This is a SQLite limitation. Production uses PostgreSQL.

---

## Pre-existing Test Failures

These test files have pre-existing failures unrelated to new code:

- `tests/test_security_integration.py` — Integration test setup issues
- `tests/test_security_auth_manager.py::TestPasswordOperations::test_validate_password`
- `tests/test_security_encryption.py`
- `tests/test_security_headers.py`

---

## CI/CD Integration

```yaml
# .github/workflows/test.yml
name: Tests
on: [push, pull_request]
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.11'
      - run: pip install -r requirements.txt
      - run: python -m pytest tests/ --cov=. --cov-report=xml -q
      - uses: codecov/codecov-action@v4
        with:
          file: coverage.xml
```
