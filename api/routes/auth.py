"""
Auth API Routes — Registration, login, refresh, logout.

Uses the unified security layer (TokenManager, AuditLogger, RateLimiter).
"""

from __future__ import annotations

import hashlib
import hmac
import secrets

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from database.engine import get_db
from database.models import UserModel
from config.settings import get_settings
from api.auth import (
    get_current_user,
    get_token_manager,
    get_audit_logger,
    get_rate_limiter,
    hash_password,
    verify_password,
    _get_client_ip,
)
from security.interfaces import AuditAction, Role

router = APIRouter(prefix="/auth", tags=["auth"])


# ─── Request / Response models ───────────────────────────────────────────────


class RegisterRequest(BaseModel):
    username: str
    email: str
    password: str


class LoginRequest(BaseModel):
    email: str
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


# ─── CSRF Token Endpoint ─────────────────────────────────────────────────────


@router.post("/csrf-token")
async def get_csrf_token(request: Request, response: Response):
    """
    Generate a CSRF token using the double-submit cookie pattern.

    The token is returned in the response body AND as a cookie.
    Clients must send both the cookie and the X-CSRF-Token header
    on state-changing requests that don't use Bearer auth.
    """
    settings = get_settings()
    csrf_secret = settings.CSRF_SECRET_KEY or settings.SECRET_KEY
    token = secrets.token_hex(32)  # 64 hex chars

    # Sign the token with HMAC so we can validate it
    signed = hmac.new(
        csrf_secret.encode(), token.encode(), hashlib.sha256,
    ).hexdigest()

    response.set_cookie(
        key="csrf_token",
        value=signed,
        httponly=False,  # Must be readable by JavaScript
        secure=True,
        samesite="strict",
        max_age=3600,
    )

    return {"csrf_token": signed}


# ─── Routes ──────────────────────────────────────────────────────────────────


@router.post("/register", response_model=TokenResponse, status_code=201)
async def register(
    req: RegisterRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    # Password strength validation
    from security.encryption import PasswordManager
    pm = PasswordManager()
    strength = pm.check_password_strength(req.password)
    if not strength["valid"]:
        raise HTTPException(
            status_code=422,
            detail={"message": "Password too weak", "issues": strength["issues"]},
        )

    # Duplicate check
    existing = await db.execute(
        select(UserModel).where(
            (UserModel.email == req.email) | (UserModel.username == req.username)
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="User already exists")

    user = UserModel(
        username=req.username,
        email=req.email,
        hashed_password=hash_password(req.password),
    )
    db.add(user)
    await db.flush()

    # Create token pair via TokenManager
    tm = get_token_manager()
    tokens = await tm.create_token_pair(
        user_id=user.id,
        role=Role.ADMIN if user.is_admin else Role.USER,
    )

    # Audit log
    al = get_audit_logger()
    ip = _get_client_ip(request)
    await al.log(
        AuditAction.ACCOUNT_CREATE,
        user_id=user.id,
        resource_type="user",
        resource_id=user.id,
        ip_address=ip,
        user_agent=request.headers.get("user-agent", ""),
    )

    settings = get_settings()
    return TokenResponse(
        access_token=tokens.access_token,
        refresh_token=tokens.refresh_token,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


@router.post("/login", response_model=TokenResponse)
async def login(
    req: LoginRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(UserModel).where(UserModel.email == req.email))
    user = result.scalar_one_or_none()

    rl = get_rate_limiter()
    al = get_audit_logger()
    ip = _get_client_ip(request)

    if not user or not verify_password(req.password, user.hashed_password):
        # Record failed login for brute force detection
        if user:
            await rl.record_failed_login(user.id, ip)
        await al.log(
            AuditAction.LOGIN_FAILED,
            user_id=user.id if user else None,
            resource_type="user",
            ip_address=ip,
            user_agent=request.headers.get("user-agent", ""),
            success=False,
            details={"reason": "invalid_credentials"},
        )
        raise HTTPException(status_code=401, detail="Invalid credentials")

    # Record successful login (clears failed attempts)
    await rl.record_successful_login(user.id)

    # Create token pair via TokenManager
    tm = get_token_manager()
    tokens = await tm.create_token_pair(
        user_id=user.id,
        role=Role.ADMIN if user.is_admin else Role.USER,
    )

    await al.log(
        AuditAction.LOGIN,
        user_id=user.id,
        resource_type="session",
        ip_address=ip,
        user_agent=request.headers.get("user-agent", ""),
    )

    settings = get_settings()
    return TokenResponse(
        access_token=tokens.access_token,
        refresh_token=tokens.refresh_token,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(
    req: RefreshRequest,
    request: Request,
):
    tm = get_token_manager()
    al = get_audit_logger()
    ip = _get_client_ip(request)

    try:
        tokens = await tm.refresh_tokens(req.refresh_token)
    except ValueError as exc:
        raise HTTPException(status_code=401, detail=str(exc))

    await al.log(
        AuditAction.TOKEN_REFRESH,
        user_id=tokens.user_id,
        resource_type="token",
        ip_address=ip,
    )

    settings = get_settings()
    return TokenResponse(
        access_token=tokens.access_token,
        refresh_token=tokens.refresh_token,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


@router.post("/logout")
async def logout(
    request: Request,
    current_user: UserModel = Depends(get_current_user),
):
    tm = get_token_manager()
    al = get_audit_logger()
    ip = _get_client_ip(request)

    # Revoke all tokens for this user
    await tm.revoke_all_user_tokens(current_user.id)

    await al.log(
        AuditAction.LOGOUT,
        user_id=current_user.id,
        resource_type="session",
        ip_address=ip,
    )

    return {"message": "Logged out successfully"}


@router.get("/me")
async def get_me(current_user: UserModel = Depends(get_current_user)):
    return {
        "id": current_user.id,
        "username": current_user.username,
        "email": current_user.email,
        "is_admin": current_user.is_admin,
    }
