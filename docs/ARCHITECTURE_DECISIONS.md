# Architecture Decision Records

## ADR-001: FastAPI as Web Framework

**Status:** Accepted

**Context:** Need a modern Python web framework with async support, OpenAPI docs, and type safety.

**Decision:** FastAPI with Uvicorn ASGI server.

**Rationale:**
- Native async/await support
- Automatic OpenAPI/Swagger documentation
- Pydantic integration for request/response validation
- Dependency injection system
- High performance (on par with Node.js/Go)

**Consequences:**
- Must use async drivers for all I/O (aiosqlite, asyncpg, httpx)
- Sync blocking code degrades performance
- Learning curve for dependency injection system

---

## ADR-002: SQLAlchemy 2.0 Async ORM

**Status:** Accepted

**Context:** Need async database access with ORM capabilities.

**Decision:** SQLAlchemy 2.0 with `async_sessionmaker` and `AsyncSession`.

**Rationale:**
- Mature ORM with proven track record
- 2.0 async API is production-ready
- Supports both SQLite (dev) and PostgreSQL (prod)
- Alembic for migrations

**Consequences:**
- All DB operations must be `await`ed
- Connection pool tuning needed for asyncpg (pool_size=20, pool_pre_ping=True)
- JSON column mutations require explicit reassignment for dirty detection

---

## ADR-003: Protocol-Based Module Contracts

**Status:** Accepted

**Context:** Need to decouple brain, emotion, memory, and personality modules.

**Decision:** Define all inter-module contracts as `typing.Protocol` classes in `interfaces.py` files.

**Rationale:**
- Structural subtyping (duck typing with type safety)
- No inheritance required — any class with matching methods satisfies the protocol
- Enables mocking in tests without complex setup
- Runtime-checkable via `@runtime_checkable`

**Consequences:**
- Must maintain protocol interfaces when changing implementations
- New modules must implement the full protocol
- Benefits outweigh the overhead of interface maintenance

---

## ADR-004: Redis-Optional Security State

**Status:** Accepted

**Context:** Security state (tokens, sessions, rate limits) needs persistence across restarts in production, but Redis shouldn't be required for development.

**Decision:** Redis-backed state with automatic in-memory fallback.

**Rationale:**
- Development works without Redis (zero config)
- Production gets persistence and multi-instance support
- Same code path for both modes
- Graceful degradation on Redis failure

**Consequences:**
- Every security operation must check Redis first, then fall back to memory
- In-memory state is lost on restart (acceptable for dev)
- Rate limiting is per-instance without Redis (acceptable for single-instance)

---

## ADR-005: Middleware Chain Order

**Status:** Accepted

**Context:** Security middleware must execute in the correct order to be effective.

**Decision:** CORS -> CSRF -> Security Headers -> Threat Detection -> Rate Limiting -> Request Logging -> Route

**Rationale:**
- CORS must be outermost to handle preflight correctly
- CSRF must run before route handlers
- Threat detection blocks malicious requests before rate counting
- Rate limiting prevents abuse before route execution
- Logging is innermost to capture final status

**Consequences:**
- Changing middleware order can break security
- New middleware must be inserted at the correct position
- CORS exemptions must be tested carefully

---

## ADR-006: JWT with Refresh Token Rotation

**Status:** Accepted

**Context:** Need stateless authentication with the ability to revoke compromised sessions.

**Decision:** Short-lived access tokens (15 min) with rotating refresh tokens (3 days).

**Rationale:**
- Access tokens are stateless (no DB lookup on every request)
- Refresh tokens enable session revocation
- Rotation prevents token reuse if leaked
- Hash-based verification prevents token replay

**Consequences:**
- Refresh token storage required (Redis or memory)
- Token revocation adds latency to refresh flow
- Must handle concurrent refresh requests (race condition)

---

## ADR-007: SQLite for Development, PostgreSQL for Production

**Status:** Accepted

**Context:** Need a database that works everywhere without setup, but scales in production.

**Decision:** SQLite with aiosqlite for development, PostgreSQL with asyncpg for production.

**Rationale:**
- SQLite requires zero configuration
- Same SQLAlchemy models work with both
- Production gets connection pooling, concurrent writes, and better JSON support
- Alembic migrations work with both

**Consequences:**
- Cannot use PostgreSQL-specific features in queries (use portable SQL)
- SQLite locking under concurrent writes (acceptable for dev)
- Must test with both backends

---

## ADR-008: Service Layer Pattern

**Status:** Accepted

**Context:** Business logic needs to be separated from route handlers for testability.

**Decision:** Services receive `AsyncSession` via constructor, encapsulate business logic.

**Rationale:**
- Route handlers stay thin (validation + delegation)
- Services are independently testable
- Same service can be used from routes, background tasks, or CLI
- Clear ownership of business rules

**Consequences:**
- Must pass `db` session to service constructors
- Services must not commit (let the dependency injection handle it)
- Transaction boundaries are at the route level

---

## ADR-009: Brain Pipeline Architecture

**Status:** Accepted

**Context:** Need a structured way to process user messages through analysis, reasoning, and response generation.

**Decision:** Sequential pipeline: InputAnalyzer -> ContextEngine -> ReasoningEngine -> Planner -> ResponseComposer -> ReflectionEngine.

**Rationale:**
- Each step has a single responsibility
- Steps communicate through typed dataclasses
- Pipeline is testable at each stage
- Timeout protection at the orchestrator level

**Consequences:**
- Pipeline latency is the sum of all steps
- Each step must be fast (<5s) to meet overall timeout
- Errors in early steps propagate to later steps

---

## ADR-010: Comprehensive Audit Logging

**Status:** Accepted

**Context:** Need to track all security-relevant actions for compliance and forensics.

**Decision:** Log all authentication, authorization, and data access events to the `audit_logs` table.

**Rationale:**
- Compliance requirement (GDPR, SOC2)
- Forensic capability after security incidents
- Performance monitoring (failed logins, rate limits)
- User activity tracking

**Consequences:**
- Audit logging adds write latency (mitigated by async)
- Log retention policy needed (cleanup after 90 days)
- Audit logs contain sensitive data (must be protected)
