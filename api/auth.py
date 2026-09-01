"""
Unified Authentication Layer.

Uses the security framework's TokenManager for JWT lifecycle,
AuditLogger for event tracking, and RateLimiter for brute force protection.
Supports Redis-backed state when available.
"""

from datetime import timedelta
from typing import Optional

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from config.settings import get_settings
from database.engine import get_db
from database.models import UserModel
from security.token_manager import TokenManager
from security.audit_logger import AuditLogger
from security.rate_limiter import RateLimiter
from security.session_manager import SessionManager
from security.redis_store import RedisSecurityStore
from security.interfaces import (
    AuditAction,
    BruteForceConfig,
    Role,
    TokenClaims,
    TokenPair,
)

import bcrypt as _bcrypt

pwd_context = None  # Deprecated: use hash_password/verify_password directly
security = HTTPBearer()

# ─── Singleton security services (initialized in lifespan) ───────────────────

_token_manager: Optional[TokenManager] = None
_audit_logger: Optional[AuditLogger] = None
_rate_limiter: Optional[RateLimiter] = None
_session_manager: Optional[SessionManager] = None
_redis_store: Optional[RedisSecurityStore] = None


def get_token_manager() -> TokenManager:
    assert _token_manager is not None, "TokenManager not initialized"
    return _token_manager


def get_audit_logger() -> AuditLogger:
    assert _audit_logger is not None, "AuditLogger not initialized"
    return _audit_logger


def get_rate_limiter() -> RateLimiter:
    assert _rate_limiter is not None, "RateLimiter not initialized"
    return _rate_limiter


def get_session_manager() -> SessionManager:
    assert _session_manager is not None, "SessionManager not initialized"
    return _session_manager


def get_redis_store() -> Optional[RedisSecurityStore]:
    return _redis_store


def init_security_services(redis_url: str = "") -> tuple[TokenManager, AuditLogger, RateLimiter]:
    """Called once during app lifespan. Returns the singletons."""
    global _token_manager, _audit_logger, _rate_limiter, _session_manager, _redis_store
    settings = get_settings()

    # Initialize Redis store if URL provided
    redis_client = None
    if redis_url:
        try:
            import redis.asyncio as aioredis
            redis_client = aioredis.from_url(
                redis_url,
                decode_responses=True,
                socket_connect_timeout=5,
            )
            _redis_store = RedisSecurityStore(redis_client=redis_client)
            import logging
            logging.getLogger("nyra.security").info(
                "Redis security store connected: %s", redis_url
            )
        except Exception as exc:
            import logging
            logging.getLogger("nyra.security").warning(
                "Redis unavailable for security store, using in-memory: %s", exc
            )
            _redis_store = None
    else:
        _redis_store = None

    _token_manager = TokenManager(
        secret_key=settings.SECRET_KEY,
        algorithm=settings.ALGORITHM,
        access_expire_minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES,
        refresh_expire_days=settings.REFRESH_TOKEN_EXPIRE_DAYS,
        redis_store=_redis_store,
    )
    _audit_logger = AuditLogger(redis_store=_redis_store)
    _rate_limiter = RateLimiter(
        default_rate_limit=100,
        default_window_seconds=60,
        brute_force_config=BruteForceConfig(
            max_attempts=5,
            window_seconds=900,
            lockout_seconds=1800,
        ),
        redis_store=_redis_store,
    )
    _session_manager = SessionManager(
        max_sessions_per_user=10,
        session_timeout_minutes=60,
        absolute_timeout_hours=24,
        redis_store=_redis_store,
    )
    return _token_manager, _audit_logger, _rate_limiter


# ─── Password utilities (bcrypt — kept for backwards compat) ─────────────────


def hash_password(password: str) -> str:
    return _bcrypt.hashpw(password.encode("utf-8"), _bcrypt.gensalt(rounds=12)).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    return _bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))


# ─── Dependency: get_current_user ────────────────────────────────────────────


def _get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: AsyncSession = Depends(get_db),
    request: Request = None,
) -> UserModel:
    """Verify access token via TokenManager (with revocation check) and return user."""
    tm = get_token_manager()
    try:
        claims: TokenClaims = await tm.verify_access_token(credentials.credentials)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
            headers={"WWW-Authenticate": "Bearer"},
        )

    result = await db.execute(select(UserModel).where(UserModel.id == claims.sub))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=401, detail="User not found")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account disabled")
    return user
