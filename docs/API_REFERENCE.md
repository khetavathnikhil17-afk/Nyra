# API Reference

Base URL: `http://localhost:8000` (development)

All responses are JSON. Authenticated endpoints require the header:
```
Authorization: Bearer <access_token>
```

---

## Authentication

### `POST /auth/register`

Create a new user account.

**Request Body:**
| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `username` | string | yes | Unique username |
| `email` | string | yes | Unique email address |
| `password` | string | yes | Must pass strength validation (12+ chars, uppercase, lowercase, digit, special char) |

**Response (201):**
```json
{
  "access_token": "eyJ...",
  "refresh_token": "eyJ...",
  "token_type": "bearer",
  "expires_in": 900
}
```

**Errors:**
| Code | Reason |
|------|--------|
| 409 | Duplicate email or username |
| 422 | Password too weak |

---

### `POST /auth/login`

Authenticate with email and password.

**Request Body:**
| Field | Type | Required |
|-------|------|----------|
| `email` | string | yes |
| `password` | string | yes |

**Response (200):** Same as register response.

**Errors:**
| Code | Reason |
|------|--------|
| 401 | Invalid credentials |
| 429 | Too many failed attempts (brute force lockout) |

---

### `POST /auth/refresh`

Rotate refresh token and issue new token pair.

**Request Body:**
| Field | Type | Required |
|-------|------|----------|
| `refresh_token` | string | yes |

**Response (200):** Same token response format. Old refresh token is revoked.

**Errors:**
| Code | Reason |
|------|--------|
| 401 | Invalid, expired, or revoked refresh token |

---

### `POST /auth/logout`

Revoke all tokens for the current user.

**Headers:** `Authorization: Bearer <access_token>`

**Response (200):**
```json
{"message": "Logged out successfully"}
```

---

### `GET /auth/me`

Return the authenticated user's profile.

**Headers:** `Authorization: Bearer <access_token>`

**Response (200):**
```json
{
  "id": "uuid",
  "username": "string",
  "email": "string",
  "is_admin": false
}
```

---

### `POST /auth/csrf-token`

Generate a CSRF token (double-submit cookie pattern).

**Response (200):**
```json
{"csrf_token": "64-char-hex-hmac"}
```

Sets a `csrf_token` cookie. Clients must send both the cookie and `X-CSRF-Token` header on state-changing requests that don't use Bearer auth.

---

## Health

### `GET /health`

Public health check.

**Response (200):**
```json
{
  "status": "healthy",
  "service": "nyra",
  "timestamp": "2026-07-31T00:00:00+00:00"
}
```

### `GET /health/ready`

Readiness probe.

**Response (200):** `{"status": "ready"}`

---

## Brain

All brain endpoints require authentication.

### `GET /api/v1/brain/status`

Return brain module status for the current user.

**Response (200):**
```json
{
  "user": "username",
  "message": "Brain module status — placeholder"
}
```

---

## Memory

### `GET /api/v1/memory`

List memories for the current user.

**Response (200):**
```json
{"memories": [], "message": "Memory listing — placeholder"}
```

### `POST /api/v1/memory`

Create a memory entry.

**Response (200):**
```json
{"message": "Memory creation — placeholder"}
```

---

## Personality

### `GET /api/v1/personality/profile`

Get the current user's personality profile.

**Response (200):**
```json
{"profile": {}, "message": "Personality profile — placeholder"}
```

---

## Voice

### `GET /api/v1/voice/sessions`

List voice sessions for the current user.

**Response (200):**
```json
{"sessions": [], "message": "Voice session listing — placeholder"}
```

### `POST /api/v1/voice/sessions`

Create a new voice session.

**Response (200):**
```json
{"session_id": "placeholder", "message": "Voice session creation — placeholder"}
```

---

## Agents

### `GET /api/v1/agents`

List all agents for the current user.

**Response (200):**
```json
{"agents": [], "message": "Agent listing — placeholder"}
```

### `GET /api/v1/agents/{agent_id}`

Get a specific agent's details.

**Response (200):**
```json
{"agent_id": "string", "message": "Agent detail — placeholder"}
```

---

## Admin

All admin endpoints require the `is_admin` flag on the authenticated user.

### `GET /admin/health`

Detailed system health check (database connectivity).

**Response (200):**
```json
{
  "status": "healthy",
  "timestamp": "2026-07-31T00:00:00+00:00",
  "database": "healthy"
}
```

---

### `GET /admin/metrics`

System metrics and counters. Parallelized COUNT queries.

**Response (200):**
```json
{
  "users": {"total": 0, "active": 0},
  "conversations": {"total": 0},
  "files": {"total": 0},
  "notifications": {"total": 0},
  "background_jobs": {"pending": 0}
}
```

---

### `GET /admin/users`

List all users with pagination.

**Query Parameters:**
| Param | Type | Default | Description |
|-------|------|---------|-------------|
| `offset` | int | 0 | Pagination offset |
| `limit` | int | 50 | Max results (1-200) |

**Response (200):**
```json
{
  "users": [
    {
      "id": "uuid",
      "username": "string",
      "email": "string",
      "is_active": true,
      "is_verified": false,
      "is_admin": false,
      "created_at": "2026-01-01T00:00:00"
    }
  ],
  "offset": 0,
  "limit": 50
}
```

---

### `GET /admin/users/stats`

User registration and activity statistics.

**Response (200):**
```json
{
  "total_users": 0,
  "active_users": 0,
  "verified_users": 0,
  "admin_users": 0
}
```

---

### `GET /admin/analytics`

Platform-wide analytics summary.

**Response (200):**
```json
{
  "total_events": 0,
  "event_breakdown": {"click": 10, "view": 5}
}
```

---

### `GET /admin/audit`

Query audit logs with filters.

**Query Parameters:**
| Param | Type | Default | Description |
|-------|------|---------|-------------|
| `user_id` | string | - | Filter by user |
| `action` | string | - | Filter by action type |
| `resource_type` | string | - | Filter by resource type |
| `offset` | int | 0 | Pagination offset |
| `limit` | int | 100 | Max results (1-500) |

**Response (200):**
```json
{
  "logs": [
    {
      "id": "uuid",
      "user_id": "uuid",
      "action": "login",
      "resource_type": "session",
      "resource_id": null,
      "ip_address": "1.2.3.4",
      "created_at": "2026-01-01T00:00:00"
    }
  ],
  "offset": 0,
  "limit": 100
}
```

---

### `GET /admin/feature-flags`

List all feature flags.

**Response (200):**
```json
{
  "flags": [
    {
      "key": "flag_name",
      "name": "Display Name",
      "description": "...",
      "is_enabled": false,
      "rollout_percentage": 100,
      "environment": "all"
    }
  ]
}
```

---

### `POST /admin/feature-flags`

Create a new feature flag.

**Query Parameters:**
| Param | Type | Required | Description |
|-------|------|----------|-------------|
| `key` | string | yes | Unique flag key |
| `name` | string | yes | Display name |
| `description` | string | no | Description |
| `is_enabled` | bool | no (default: false) | Enable the flag |
| `rollout_percentage` | int | no (default: 100) | Percentage rollout (0-100) |

**Response (200):**
```json
{"flag": "key", "created": true}
```

---

### `PUT /admin/feature-flags/{flag_key}`

Update an existing feature flag.

**Query Parameters:**
| Param | Type | Description |
|-------|------|-------------|
| `is_enabled` | bool | Enable/disable the flag |
| `rollout_percentage` | int | Rollout percentage |

**Response (200):** `{"flag": "key", "updated": true}`

**Errors:** 404 if flag not found.

---

### `GET /admin/jobs`

List background jobs.

**Query Parameters:**
| Param | Type | Default | Description |
|-------|------|---------|-------------|
| `status` | string | - | Filter by status (pending/running/completed/failed/cancelled) |
| `offset` | int | 0 | Pagination offset |
| `limit` | int | 50 | Max results (1-200) |

**Response (200):**
```json
{
  "jobs": [
    {
      "id": "uuid",
      "type": "string",
      "status": "pending",
      "priority": 0,
      "attempts": 0,
      "created_at": "2026-01-01T00:00:00",
      "started_at": null,
      "completed_at": null
    }
  ],
  "offset": 0,
  "limit": 50
}
```

---

## Error Responses

All error responses follow this format:

```json
{"detail": "Error message"}
```

| Code | Meaning |
|------|---------|
| 400 | Bad request |
| 401 | Authentication required or token invalid |
| 403 | Insufficient permissions |
| 404 | Resource not found |
| 409 | Conflict (duplicate resource) |
| 422 | Validation error |
| 429 | Rate limit exceeded |
| 500 | Internal server error |

Rate limit responses include:
```json
{
  "detail": "Rate limit exceeded",
  "retry_after_ms": 60000
}
```

With headers: `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `Retry-After`.

---

## Sequence Diagrams

### Registration Flow

```
Client                API                 TokenManager         AuditLogger         DB
  |                    |                    |                    |                  |
  |--POST /register--->|                    |                    |                  |
  |                    |--validate password->|                    |                  |
  |                    |--check duplicates----------------------------------------->|
  |                    |--create user--------------------------------------------->|
  |                    |--create_token_pair-->|                    |                  |
  |                    |<--TokenPair---------|                    |                  |
  |                    |--log(ACCOUNT_CREATE)-------------------->|                  |
  |<--201 TokenPair----|                    |                    |                  |
```

### Login Flow

```
Client                API            RateLimiter        TokenManager        AuditLogger
  |                    |                |                    |                  |
  |--POST /login------>|                |                    |                  |
  |                    |--check_rate_limit-->|                    |                  |
  |                    |<--allowed------|                    |                  |
  |                    |--find user + verify password         |                  |
  |                    |--record_successful_login-->|                  |                  |
  |                    |--create_token_pair-------->|                  |                  |
  |                    |<--TokenPair---------------|                  |                  |
  |                    |--log(LOGIN)--------------------------------->|                  |
  |<--200 TokenPair----|                |                    |                  |
```

### Token Refresh Flow

```
Client                API            TokenManager        RedisStore
  |                    |                |                    |
  |--POST /refresh---->|                |                    |
  |                    |--refresh_tokens-->|                    |
  |                    |                |--verify JWT         |
  |                    |                |--check revocation-->|
  |                    |                |<--not revoked-------|
  |                    |                |--verify hash match  |
  |                    |                |--revoke old token   |
  |                    |                |--create new pair    |
  |                    |                |--persist to Redis-->|
  |                    |<--new TokenPair-|                    |
  |<--200 TokenPair----|                |                    |
```

### Request Middleware Chain

```
Request
  |
  v
RateLimitMiddleware  ----> 429 if exceeded
  |
  v
ThreatDetectionMiddleware  ----> 429 if IP blocked
  |
  v
SecurityHeadersMiddleware  ----> adds OWASP headers
  |
  v
CSRFMiddleware  ----> 403 if CSRF invalid (state-changing, non-Bearer)
  |
  v
RequestLoggingMiddleware  ----> logs method, path, status, latency
  |
  v
Route Handler
```

### Brain Pipeline

```
User Message
  |
  v
InputAnalyzer.analyze()  -->  InputAnalysis (intent, sentiment, entities)
  |
  v
ContextEngine.build_context()  -->  Context (memories, emotion, profile)
  |
  v
ReasoningEngine.reason()  -->  ReasoningOutput (strategy, tools needed)
  |
  v
Planner.create_plan()  -->  ExecutionPlan (ordered steps)
  |
  v
_execute_plan()  -->  tool results
  |
  v
ResponseComposer.compose()  -->  BrainResponse (text, voice, emotion_tag)
  |
  v
ReflectionEngine.reflect()  -->  ReflectionResult (memory to store, lessons)
  |
  v
MemoryStore.add()  -->  persistent memory
  |
  v
StateUpdater  -->  emotional state update
  |
  v
PipelineResult
```
