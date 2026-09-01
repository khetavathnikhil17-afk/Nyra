# Security Architecture

## Overview

Nyra implements defense-in-depth security across four layers: network, application, authentication, and data. Every request passes through a middleware chain before reaching route handlers.

---

## Middleware Stack

Requests flow through middleware in this order (outermost first):

```
Request
  -> CORSMiddleware (FastAPI built-in)
  -> CSRFMiddleware
  -> SecurityHeadersMiddleware
  -> ThreatDetectionMiddleware
  -> RateLimitMiddleware
  -> RequestLoggingMiddleware
  -> Route Handler
```

### CORS

Configured via `Settings.CORS_ORIGINS`. Defaults to localhost development origins. Credentials are allowed. Exposed headers: `X-Request-ID`, `X-RateLimit-Limit`, `X-RateLimit-Remaining`.

### CSRF Protection

Double-submit cookie pattern. Exemptions:
- Safe methods (GET, HEAD, OPTIONS)
- Auth paths (`/auth/*`)
- Health/docs paths
- Requests with `Authorization: Bearer` header (token can't be read cross-origin)

### Security Headers (OWASP)

Every response includes:
| Header | Value |
|--------|-------|
| `Strict-Transport-Security` | `max-age=31536000; includeSubDomains` |
| `X-Content-Type-Options` | `nosniff` |
| `X-Frame-Options` | `DENY` |
| `X-XSS-Protection` | `1; mode=block` |
| `Referrer-Policy` | `strict-origin-when-cross-origin` |
| `Content-Security-Policy` | `default-src 'self'` (API) |
| `Permissions-Policy` | `camera=(), microphone=(), geolocation=()` |
| `Cache-Control` | `no-store, no-cache, must-revalidate` |
| `Cross-Origin-Embedder-Policy` | `require-corp` |
| `Cross-Origin-Opener-Policy` | `same-origin` |
| `Cross-Origin-Resource-Policy` | `same-origin` |

### Threat Detection

Scans every request for:
- SQL injection patterns
- XSS attack vectors
- Path traversal attempts
- Command injection
- SSRF payloads
- Suspicious user agents
- Large payloads

Blocked IPs are temporarily banned (configurable duration).

### Rate Limiting

IP-based rate limiting on all requests. Default: 100 requests/60 seconds. Returns `429` with `Retry-After` header when exceeded.

---

## Authentication

### JWT Token System

- **Access tokens**: HS256, 15-minute expiry, stateless
- **Refresh tokens**: HS256, 3-day expiry, stored with hash for rotation
- **Rotation**: Every refresh rotates the refresh token (old one is revoked)
- **Revocation**: JTIs are tracked in Redis (primary) or memory (fallback)

### Token Claims

```json
{
  "sub": "user_id",
  "jti": "unique-token-id",
  "token_type": "access|refresh",
  "role": "user|admin|...",
  "device_id": "",
  "session_id": "",
  "iat": 1700000000,
  "exp": 1700000900
}
```

### Password Policy

| Rule | Requirement |
|------|-------------|
| Minimum length | 12 characters |
| Uppercase | Required |
| Lowercase | Required |
| Digit | Required |
| Special character | Required |
| Repeated chars | Max 3 consecutive |
| Sequential chars | Detected and flagged |
| Common passwords | Blocked |
| Entropy | Minimum 50 bits |

Hashing: bcrypt with 12 rounds.

### Brute Force Protection

| Config | Default |
|--------|---------|
| Max attempts | 5 |
| Window | 900 seconds (15 min) |
| Lockout | 1800 seconds (30 min) |

After 5 failed login attempts within 15 minutes, the account is locked for 30 minutes. Successful login clears the counter.

---

## Authorization (RBAC)

### Roles

| Role | Description |
|------|-------------|
| `anonymous` | Unauthenticated |
| `user` | Regular user |
| `moderator` | Content moderation |
| `admin` | Platform administration |
| `super_admin` | Full system access |

### Permissions

`read_profile`, `write_profile`, `read_conversations`, `write_conversations`, `delete_conversations`, `read_files`, `write_files`, `delete_files`, `manage_users`, `manage_settings`, `view_audit_logs`, `manage_roles`, `admin_access`, `export_data`, `delete_account`, `manage_api_keys`

### Admin Enforcement

Admin endpoints use the `require_admin` dependency which checks `UserModel.is_admin`. Non-admin users receive `403 Forbidden`.

---

## Session Management

- Max 10 concurrent sessions per user
- Session timeout: 60 minutes inactivity
- Absolute timeout: 24 hours
- Sessions tracked by token hash (SHA-256)
- Revocation cascades to all user sessions

---

## Consent Management

Tracks user consent for data processing with versioning:

| Consent Type | Required |
|-------------|----------|
| `terms_of_service` | Yes |
| `privacy_policy` | Yes |
| `data_collection` | No |
| `analytics` | No |
| `marketing_emails` | No |
| `third_party_sharing` | No |
| `voice_recording` | No |
| `personalization` | No |

Consent records include IP address, user agent, version, and timestamps. History is preserved for audit.

---

## Audit Logging

Every security-relevant action is logged:

| Action | Description |
|--------|-------------|
| `login` | Successful login |
| `login_failed` | Failed login attempt |
| `logout` | User logout |
| `account_create` | New account |
| `password_change` | Password changed |
| `token_refresh` | Token rotated |
| `session.create` | New session |
| `session.revoke` | Session revoked |
| `admin_action` | Admin operation |
| `rate_limit_hit` | Rate limit triggered |
| `threat_detected` | Security threat blocked |

Logs are stored in the `audit_logs` database table with optional Redis persistence.

---

## Data Security

### Encryption at Rest

- AES-256-GCM for sensitive data
- ChaCha20-Poly1305 alternative
- Key versioning for rotation

### Redis Security Store

When `REDIS_URL` is configured, the following state is persisted in Redis:
- Revoked token JTIs
- Refresh token records
- Active sessions
- Rate limit counters
- Brute force blocks
- Audit log entries

When Redis is unavailable, all state falls back to in-memory dictionaries (lost on restart).

### Terminal Sandboxing

The terminal skill runs in a restricted environment:
- Command whitelist: `ls`, `pwd`, `echo`, `cat`, `wc`, `head`, `tail`, `grep`, `find`, `date`, `whoami`, `id`
- Blocked patterns: `rm -rf`, `sudo`, `curl`, `wget`, `python -c`, shell expansions
- Restricted paths: `/etc/passwd`, `/etc/shadow`, `/root/`, `/var/log/`
- Timeout: 30 seconds
- Max output: 100KB
- Clean environment (no secrets in `PATH` or env vars)

---

## Security Architecture Diagram

```
                    ┌─────────────────────────┐
                    │      Client Request      │
                    └────────────┬────────────┘
                                 │
                    ┌────────────▼────────────┐
                    │     CORS Middleware      │
                    └────────────┬────────────┘
                                 │
                    ┌────────────▼────────────┐
                    │     CSRF Middleware      │
                    └────────────┬────────────┘
                                 │
                    ┌────────────▼────────────┐
                    │  Security Headers        │
                    └────────────┬────────────┘
                                 │
                    ┌────────────▼────────────┐
                    │  Threat Detection        │
                    │  - SQL injection         │
                    │  - XSS                   │
                    │  - Path traversal        │
                    │  - IP blocking           │
                    └────────────┬────────────┘
                                 │
                    ┌────────────▼────────────┐
                    │  Rate Limiting           │
                    │  - 100 req/min per IP    │
                    │  - Brute force detection │
                    └────────────┬────────────┘
                                 │
                    ┌────────────▼────────────┐
                    │  Request Logging         │
                    └────────────┬────────────┘
                                 │
                    ┌────────────▼────────────┐
                    │  Route Handler           │
                    │  - JWT verification      │
                    │  - RBAC check            │
                    │  - Consent check         │
                    └────────────┬────────────┘
                                 │
                    ┌────────────▼────────────┐
                    │  Audit Logger            │
                    │  - All security events   │
                    │  - DB + Redis            │
                    └─────────────────────────┘
```

---

## Configuration

All security settings are in `config/settings.py`:

| Setting | Default | Description |
|---------|---------|-------------|
| `SECRET_KEY` | required | JWT signing secret |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | 15 | Access token lifetime |
| `REFRESH_TOKEN_EXPIRE_DAYS` | 3 | Refresh token lifetime |
| `ALGORITHM` | HS256 | JWT algorithm |
| `REDIS_URL` | "" | Redis for security state |
| `CSRF_SECRET_KEY` | "" | CSRF signing (falls back to SECRET_KEY) |
| `TERMINAL_TIMEOUT_SECONDS` | 30 | Terminal command timeout |
| `TERMINAL_MAX_OUTPUT_BYTES` | 102400 | Terminal output limit |
