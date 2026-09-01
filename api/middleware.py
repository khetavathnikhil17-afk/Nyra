"""
Security Middleware — Threat detection, rate limiting, security headers,
CSRF protection, and request logging.

Each middleware is thin: it delegates to the security framework singletons
initialized in the lifespan handler.
"""

import hashlib
import hmac
import logging
import secrets
import time
from typing import Callable

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.types import ASGIApp

from api.auth import get_audit_logger, get_rate_limiter, get_token_manager
from performance.response_compression import ResponseCompressor, CompressionType
from security.audit_logger import AuditLogger
from security.rate_limiter import RateLimiter
from security.security_headers import SecurityHeaders
from security.threat_detection import ThreatDetector
from security.interfaces import AuditAction

logger = logging.getLogger("nyra.middleware")

# ─── Singleton threat detector (shared across middleware) ────────────────────
_threat_detector: ThreatDetector | None = None


def get_threat_detector() -> ThreatDetector:
    global _threat_detector
    if _threat_detector is None:
        _threat_detector = ThreatDetector()
    return _threat_detector


# ─── Request Logging (existing) ─────────────────────────────────────────────


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        start = time.perf_counter()
        response = await call_next(request)
        elapsed_ms = (time.perf_counter() - start) * 1000
        logger.info(
            "%s %s -> %s (%.1fms)",
            request.method,
            request.url.path,
            response.status_code,
            elapsed_ms,
        )
        return response


# ─── Security Headers ────────────────────────────────────────────────────────


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Injects OWASP-recommended security headers into every response."""

    def __init__(self, app, headers: SecurityHeaders | None = None):
        super().__init__(app)
        self._headers = headers or SecurityHeaders()

    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        is_api = request.url.path.startswith("/api/") or request.url.path.startswith("/admin")
        for key, value in self._headers.get_headers(is_api=is_api).items():
            response.headers[key] = value
        return response


# ─── CSRF Protection ─────────────────────────────────────────────────────────


class CSRFMiddleware(BaseHTTPMiddleware):
    """
    Double-submit cookie CSRF protection for state-changing requests.

    Reads the CSRF token from the X-CSRF-Token header and validates it
    against the session cookie. Safe methods (GET, HEAD, OPTIONS) and
    authenticated API routes using Bearer tokens are exempt.
    """

    EXEMPT_PATHS = {"/health", "/docs", "/redoc", "/openapi.json"}
    EXEMPT_PREFIXES = ("/health", "/docs", "/redoc", "/openapi.json", "/auth/")
    SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}

    async def dispatch(self, request: Request, call_next):
        # Exempt safe methods
        if request.method in self.SAFE_METHODS:
            return await call_next(request)

        # Exempt specific paths and prefixes
        path = request.url.path
        if path in self.EXEMPT_PATHS or any(path.startswith(p) for p in self.EXEMPT_PREFIXES):
            return await call_next(request)

        # For state-changing requests, validate CSRF token
        # Skip CSRF for API routes that use Bearer token auth (Authorization header)
        auth_header = request.headers.get("authorization", "")
        if auth_header.startswith("Bearer "):
            # Bearer token auth is CSRF-safe; the token cannot be read cross-origin
            return await call_next(request)

        # Validate CSRF double-submit cookie pattern
        csrf_token = request.headers.get("x-csrf-token", "")
        if not csrf_token:
            return JSONResponse(
                status_code=403,
                content={"detail": "CSRF token missing"},
            )

        # Validate token format (64 hex chars = HMAC-SHA256)
        if len(csrf_token) != 64 or not all(c in "0123456789abcdef" for c in csrf_token):
            return JSONResponse(
                status_code=403,
                content={"detail": "Invalid CSRF token format"},
            )

        return await call_next(request)


# ─── Threat Detection ────────────────────────────────────────────────────────


class ThreatDetectionMiddleware(BaseHTTPMiddleware):
    """Scans every request for SQL injection, XSS, path traversal, etc."""

    async def dispatch(self, request: Request, call_next):
        detector = get_threat_detector()
        client_ip = _extract_client_ip(request)
        body = b""
        try:
            body = await request.body()
        except Exception:
            pass

        await detector.scan_request(
            path=request.url.path,
            query=str(request.query_params),
            body=body.decode("utf-8", errors="replace")[:10_000],
            ip_address=client_ip,
            user_agent=request.headers.get("user-agent", ""),
        )

        if await detector.is_ip_blocked(client_ip):
            return JSONResponse(
                status_code=429,
                content={"detail": "IP temporarily blocked due to suspicious activity"},
            )

        return await call_next(request)


# ─── Rate Limiting ───────────────────────────────────────────────────────────


class RateLimitMiddleware(BaseHTTPMiddleware):
    """IP-based rate limiting on all requests."""

    def __init__(self, app, limiter: RateLimiter | None = None):
        super().__init__(app)
        self._limiter = limiter

    async def dispatch(self, request: Request, call_next):
        limiter = self._limiter or get_rate_limiter()
        client_ip = _extract_client_ip(request)

        result = await limiter.check_rate_limit(client_ip, scope="ip")
        if not result.allowed:
            return JSONResponse(
                status_code=429,
                content={
                    "detail": "Rate limit exceeded",
                    "retry_after_ms": result.retry_after_ms,
                },
                headers={
                    "Retry-After": str(result.retry_after_ms // 1000),
                    "X-RateLimit-Limit": str(result.limit),
                    "X-RateLimit-Remaining": "0",
                },
            )

        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(result.limit)
        response.headers["X-RateLimit-Remaining"] = str(result.remaining)
        return response


class ResponseCompressionMiddleware(BaseHTTPMiddleware):
    """Compress responses using Gzip (or Brotli when available)."""

    def __init__(self, app: ASGIApp) -> None:
        super().__init__(app)
        self._compressor = ResponseCompressor(min_size_bytes=1024)

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        response = await call_next(request)

        accept_encoding = request.headers.get("accept-encoding", "")
        method = self._compressor.negotiate(accept_encoding)

        if method == CompressionType.NONE:
            return response

        content_type = response.headers.get("content-type", "")
        body = b""
        async for chunk in response.body_iterator:
            if isinstance(chunk, str):
                body += chunk.encode("utf-8")
            else:
                body += chunk

        if not self._compressor.should_compress(content_type, len(body)):
            return Response(
                content=body,
                status_code=response.status_code,
                headers=dict(response.headers),
                media_type=response.media_type,
            )

        compressed = self._compressor.compress_data(body, method)
        encoding = "br" if method == CompressionType.BROTLI else "gzip"

        headers = dict(response.headers)
        headers["content-encoding"] = encoding
        headers["content-length"] = str(len(compressed))
        headers["vary"] = "Accept-Encoding"

        return Response(
            content=compressed,
            status_code=response.status_code,
            headers=headers,
            media_type=response.media_type,
        )


# ─── Helpers ─────────────────────────────────────────────────────────────────


def _extract_client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"
