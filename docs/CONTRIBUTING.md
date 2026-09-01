# Contributing to Nyra

## Getting Started

1. Fork the repository
2. Clone your fork
3. Create a feature branch: `git checkout -b feature/my-feature`
4. Set up the development environment (see below)
5. Make your changes
6. Run tests
7. Submit a pull request

---

## Development Setup

```bash
# Clone
git clone <your-fork-url>
cd nyra

# Virtual environment
python -m venv .venv
.venv\Scripts\activate  # Windows
source .venv/bin/activate  # Linux/Mac

# Install dependencies
pip install -r requirements.txt

# Configure
cp .env.example .env
# Edit .env — set SECRET_KEY

# Run
python -m uvicorn nyra.main:app --reload
```

---

## Project Structure

```
nyra/
├── api/                    # FastAPI routes and middleware
│   ├── auth.py             # JWT, bcrypt, dependencies
│   ├── middleware.py        # Security middleware chain
│   └── routes/             # Route handlers
├── brain/                  # Cognitive pipeline
│   ├── interfaces.py       # Protocols and dataclasses
│   ├── orchestrator.py     # Pipeline coordinator
│   ├── input_analyzer.py   # Intent/sentiment analysis
│   ├── context_engine.py   # Context assembly
│   ├── reasoning_engine.py # Strategy selection
│   ├── planner.py          # Step planning
│   ├── response_composer.py# Response generation
│   └── reflection.py       # Post-conversation reflection
├── config/
│   └── settings.py         # Pydantic Settings (env config)
├── database/
│   ├── engine.py           # Async SQLAlchemy engine
│   └── models.py           # ORM models
├── security/               # Security framework
│   ├── interfaces.py       # All security types and protocols
│   ├── token_manager.py    # JWT lifecycle
│   ├── rate_limiter.py     # Rate limiting + brute force
│   ├── session_manager.py  # Session tracking
│   ├── audit_logger.py     # Audit logging
│   ├── consent_manager.py  # User consent tracking
│   ├── encryption.py       # Password hashing, data encryption
│   ├── threat_detection.py # Request scanning
│   ├── security_headers.py # OWASP headers
│   ├── redis_store.py      # Redis persistence
│   ├── rbac.py             # Role-based access control
│   └── permissions.py      # Permission definitions
├── services/               # Business logic services
│   ├── media_service.py    # Image processing
│   ├── notification_service.py # Notifications
│   ├── session_service.py  # Session tracking
│   ├── settings_service.py # User settings
│   ├── profile_service.py  # User profiles
│   ├── feature_flags.py    # Feature toggles
│   ├── analytics_service.py # Event tracking
│   └── audit_service.py    # Compliance audit
├── emotion/                # Emotion engine
├── memory/                 # Memory system
├── personality/            # Personality engine
├── skills/                 # Skills framework
├── agent_framework/        # Multi-agent system
├── learning/               # Adaptive learning
├── observability/          # Monitoring and tracing
├── performance/            # Optimization utilities
├── tests/                  # Test suite
└── docs/                   # Documentation
```

---

## Code Conventions

### Python Style

- Python 3.10+ (use `str | None` not `Optional[str]`)
- Type hints on all public methods
- Docstrings on all public classes and functions
- No comments unless explicitly requested
- f-strings for formatting
- `async/await` throughout (no sync I/O in async context)

### Naming

- `snake_case` for functions and variables
- `PascalCase` for classes
- `UPPER_SNAKE_CASE` for constants
- `_prefix` for private attributes
- Test files: `test_<module>.py`
- Test classes: `TestClassName`
- Test functions: `test_<description>`

### File Organization

- One primary class per file
- Imports: stdlib, third-party, local (separated by blank lines)
- `__init__.py` for package exports
- Type imports in `TYPE_CHECKING` block when needed

---

## Architecture Principles

### Protocol-Based Contracts

Modules communicate through `Protocol` classes defined in `interfaces.py`. No concrete implementations in interface files.

```python
@runtime_checkable
class MemoryStoreProtocol(Protocol):
    async def search(self, query: str, user_id: str, limit: int = 10) -> List[Dict[str, Any]]: ...
    async def add(self, content: str, user_id: str, importance: float = 0.5) -> Any: ...
```

### Dependency Injection

FastAPI `Depends()` for all external dependencies:

```python
async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: AsyncSession = Depends(get_db),
) -> UserModel: ...
```

### Service Layer

Business logic lives in `services/`. Services receive `AsyncSession` via constructor:

```python
class NotificationService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def create_notification(self, user_id: str, ...) -> NotificationModel:
        ...
```

### Error Handling

- Raise `HTTPException` in route handlers
- Use `BrainError` hierarchy in brain modules
- Log warnings for non-fatal errors (don't crash the pipeline)
- Return fallback responses on timeout

---

## Adding a New API Route

1. Create route file in `api/routes/`:

```python
from fastapi import APIRouter, Depends
from api.auth import get_current_user
from database.models import UserModel

router = APIRouter(prefix="/api/v1/my-feature", tags=["my-feature"])

@router.get("")
async def my_endpoint(user: UserModel = Depends(get_current_user)):
    return {"data": "value"}
```

2. Register in `nyra/main.py`:

```python
from api.routes import my_feature
app.include_router(my_feature.router)
```

3. Add tests in `tests/test_routes_my_feature.py`

---

## Adding a New Service

1. Create `services/my_service.py`:

```python
from sqlalchemy.ext.asyncio import AsyncSession

class MyService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def do_something(self, user_id: str) -> dict:
        ...
```

2. Add tests in `tests/test_services_my_service.py`
3. Use the `db` fixture for database tests

---

## Adding a New Security Component

1. Define interfaces in `security/interfaces.py` (enums, dataclasses, protocols)
2. Implement in `security/my_component.py`
3. Initialize in `api/auth.py::init_security_services()`
4. Add tests in `tests/test_security_my_component.py`

---

## Testing Requirements

- Every new feature must include tests
- Service tests use the `db` fixture
- Route tests use the `client` fixture
- Run `python -m pytest tests/ -v` before committing
- Aim for 90%+ coverage on new code

---

## Pull Request Process

1. Update documentation if changing public interfaces
2. Add tests for new functionality
3. Ensure all existing tests pass
4. Run `python -m pytest tests/ --cov=. --cov-report=term-missing`
5. Request review from maintainers

---

## Commit Messages

Use conventional commits:

```
feat: add notification batch sending
fix: resolve N+1 query in user listing
docs: update API reference for admin endpoints
test: add consent manager tests
refactor: extract audit logging to service
chore: update dependencies
```
