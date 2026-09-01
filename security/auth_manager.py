"""
Security Framework — Auth Manager.

Central orchestrator integrating all security modules into
a unified authentication and authorization pipeline.
"""

from __future__ import annotations

import logging
from typing import Any, Callable, Dict, List, Optional

from .audit_logger import AuditLogger
from .consent_manager import ConsentManager
from .encryption import EncryptionManager, PasswordManager, SecureComparator
from .interfaces import (
    AuditAction,
    ConsentType,
    DeviceSession,
    PasswordPolicy,
    Permission,
    PrivacySettings,
    Role,
    TokenPair,
    TokenClaims,
)
from .privacy_manager import PrivacyManager
from .rate_limiter import RateLimiter
from .rbac import RBACManager
from .secret_manager import SecretManager
from .security_headers import InputValidator, OutputSanitizer, SecurityHeaders
from .session_manager import SessionManager
from .threat_detection import ThreatDetector
from .token_manager import TokenManager

logger = logging.getLogger("nyra.security.auth_manager")


class AuthManager:
    """Central orchestrator for all security operations."""

    def __init__(
        self,
        *,
        secret_key: str = "",
        algorithm: str = "HS256",
        access_expire_minutes: int = 30,
        refresh_expire_days: int = 7,
        max_sessions_per_user: int = 10,
        password_policy: Optional[PasswordPolicy] = None,
    ) -> None:
        self._token_manager = TokenManager(
            secret_key=secret_key,
            algorithm=algorithm,
            access_expire_minutes=access_expire_minutes,
            refresh_expire_days=refresh_expire_days,
        )
        self._session_manager = SessionManager(
            max_sessions_per_user=max_sessions_per_user,
        )
        self._rbac = RBACManager()
        self._password_manager = PasswordManager()
        self._encryption = EncryptionManager()
        self._secret_manager = SecretManager(self._encryption)
        self._privacy_manager = PrivacyManager()
        self._consent_manager = ConsentManager()
        self._audit_logger = AuditLogger()
        self._rate_limiter = RateLimiter()
        self._security_headers = SecurityHeaders()
        self._threat_detector = ThreatDetector()
        self._input_validator = InputValidator()
        self._output_sanitizer = OutputSanitizer()
        self._password_policy = password_policy or PasswordPolicy()

    @property
    def token_manager(self) -> TokenManager:
        return self._token_manager

    @property
    def session_manager(self) -> SessionManager:
        return self._session_manager

    @property
    def rbac(self) -> RBACManager:
        return self._rbac

    @property
    def encryption(self) -> EncryptionManager:
        return self._encryption

    @property
    def secrets(self) -> SecretManager:
        return self._secret_manager

    @property
    def privacy(self) -> PrivacyManager:
        return self._privacy_manager

    @property
    def consent(self) -> ConsentManager:
        return self._consent_manager

    @property
    def audit(self) -> AuditLogger:
        return self._audit_logger

    @property
    def rate_limiter(self) -> RateLimiter:
        return self._rate_limiter

    @property
    def security_headers(self) -> SecurityHeaders:
        return self._security_headers

    @property
    def threat_detector(self) -> ThreatDetector:
        return self._threat_detector

    @property
    def input_validator(self) -> InputValidator:
        return self._input_validator

    @property
    def output_sanitizer(self) -> OutputSanitizer:
        return self._output_sanitizer

    @property
    def password_manager(self) -> PasswordManager:
        return self._password_manager

    async def authenticate(
        self,
        user_id: str,
        password: str,
        hashed_password: str,
        ip_address: str = "",
        user_agent: str = "",
        device_id: str = "",
    ) -> Optional[TokenPair]:
        blocked = await self._rate_limiter.check_brute_force(user_id)
        if not blocked.allowed:
            await self._audit_logger.log(
                AuditAction.LOGIN_FAILED,
                user_id=user_id,
                ip_address=ip_address,
                user_agent=user_agent,
                success=False,
                details={"reason": "account_locked"},
            )
            return None
        if not self._password_manager.verify_password(password, hashed_password):
            result = await self._rate_limiter.record_failed_login(user_id, ip_address)
            await self._audit_logger.log(
                AuditAction.LOGIN_FAILED,
                user_id=user_id,
                ip_address=ip_address,
                user_agent=user_agent,
                success=False,
                details={"reason": "invalid_password"},
            )
            return None
        await self._rate_limiter.record_successful_login(user_id)
        role = self._rbac.get_user_role(user_id)
        tokens = await self._token_manager.create_token_pair(
            user_id, role, device_id,
        )
        session = await self._session_manager.create_session(
            user_id, ip_address, user_agent, device_id,
        )
        await self._audit_logger.log(
            AuditAction.LOGIN,
            user_id=user_id,
            resource_type="session",
            resource_id=session.id,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        return tokens

    async def refresh_auth(
        self,
        refresh_token: str,
        ip_address: str = "",
        user_agent: str = "",
    ) -> Optional[TokenPair]:
        try:
            tokens = await self._token_manager.refresh_tokens(refresh_token)
            await self._audit_logger.log(
                AuditAction.TOKEN_REFRESH,
                user_id=tokens.user_id,
                ip_address=ip_address,
                user_agent=user_agent,
            )
            return tokens
        except ValueError:
            return None

    async def logout(
        self,
        user_id: str,
        session_id: str = "",
        ip_address: str = "",
    ) -> bool:
        await self._token_manager.revoke_all_user_tokens(user_id)
        if session_id:
            await self._session_manager.revoke_session(session_id)
        else:
            await self._session_manager.revoke_all_user_sessions(user_id)
        await self._audit_logger.log(
            AuditAction.LOGOUT,
            user_id=user_id,
            resource_type="session",
            resource_id=session_id,
            ip_address=ip_address,
        )
        return True

    async def check_permission(
        self,
        user_id: str,
        permission: Permission,
        resource_owner_id: Optional[str] = None,
    ) -> bool:
        from .interfaces import AccessCheck
        result = await self._rbac.check_access(user_id, permission, resource_owner_id)
        return result.allowed

    async def validate_input(self, value: str, **kwargs: Any) -> bool:
        result = self._input_validator.validate_input(value, **kwargs)
        if not result["valid"]:
            return False
        threats = self._input_validator.scan_threats(value)
        if threats:
            from .interfaces import ThreatType
            threat_type = ThreatType(threats[0]) if threats[0] in [t.value for t in ThreatType] else ThreatType.XSS_ATTACK
            await self._threat_detector.report_threat(
                threat_type=threat_type,
                payload=value,
            )
            return False
        return True

    def validate_password(self, password: str) -> Dict[str, Any]:
        return self._password_manager.check_password_strength(password)

    def hash_password(self, password: str) -> str:
        return self._password_manager.hash_password(password)

    def verify_password(self, password: str, hashed: str) -> bool:
        return self._password_manager.verify_password(password, hashed)

    async def scan_request(
        self,
        path: str,
        query: str = "",
        body: str = "",
        ip_address: str = "",
        user_agent: str = "",
        user_id: Optional[str] = None,
    ) -> bool:
        threats = await self._threat_detector.scan_request(
            path, query, body, ip_address, user_agent, user_id,
        )
        return len(threats) == 0

    def get_security_headers(self, is_api: bool = False) -> Dict[str, str]:
        return self._security_headers.get_headers(is_api)

    def sanitize_output(self, text: str) -> str:
        return self._output_sanitizer.escape_html(text)

    async def initialize(self) -> None:
        logger.info("AuthManager initialized")

    async def shutdown(self) -> None:
        logger.info("AuthManager shutdown")
