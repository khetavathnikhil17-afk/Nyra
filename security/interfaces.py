"""
Security Framework — Interfaces and Data Structures.

All security modules communicate through these dataclasses, enums, and protocols.
No concrete implementations live here — only contracts.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Protocol, runtime_checkable


# ─── Enums ────────────────────────────────────────────────────────────────────

class TokenType(str, Enum):
    ACCESS = "access"
    REFRESH = "refresh"
    RESET_PASSWORD = "reset_password"
    EMAIL_VERIFY = "email_verify"


class Role(str, Enum):
    ANONYMOUS = "anonymous"
    USER = "user"
    MODERATOR = "moderator"
    ADMIN = "admin"
    SUPER_ADMIN = "super_admin"


class Permission(str, Enum):
    READ_PROFILE = "read_profile"
    WRITE_PROFILE = "write_profile"
    READ_CONVERSATIONS = "read_conversations"
    WRITE_CONVERSATIONS = "write_conversations"
    DELETE_CONVERSATIONS = "delete_conversations"
    READ_FILES = "read_files"
    WRITE_FILES = "write_files"
    DELETE_FILES = "delete_files"
    MANAGE_USERS = "manage_users"
    MANAGE_SETTINGS = "manage_settings"
    VIEW_AUDIT_LOGS = "view_audit_logs"
    MANAGE_ROLES = "manage_roles"
    ADMIN_ACCESS = "admin_access"
    EXPORT_DATA = "export_data"
    DELETE_ACCOUNT = "delete_account"
    MANAGE_API_KEYS = "manage_api_keys"


class ConsentType(str, Enum):
    TERMS_OF_SERVICE = "terms_of_service"
    PRIVACY_POLICY = "privacy_policy"
    DATA_COLLECTION = "data_collection"
    ANALYTICS = "analytics"
    MARKETING_EMAILS = "marketing_emails"
    THIRD_PARTY_SHARING = "third_party_sharing"
    VOICE_RECORDING = "voice_recording"
    PERSONALIZATION = "personalization"


class AuditAction(str, Enum):
    LOGIN = "login"
    LOGOUT = "logout"
    LOGIN_FAILED = "login_failed"
    PASSWORD_CHANGE = "password_change"
    PASSWORD_RESET = "password_reset"
    TOKEN_REFRESH = "token_refresh"
    ACCOUNT_CREATE = "account_create"
    ACCOUNT_DELETE = "account_delete"
    PROFILE_UPDATE = "profile_update"
    ROLE_CHANGE = "role_change"
    PERMISSION_GRANT = "permission_grant"
    PERMISSION_REVOKE = "permission_revoke"
    DATA_EXPORT = "data_export"
    CONSENT_UPDATE = "consent_update"
    SESSION_CREATE = "session_create"
    SESSION_REVOKE = "session_revoke"
    API_KEY_CREATE = "api_key_create"
    API_KEY_REVOKE = "api_key_revoke"
    FILE_UPLOAD = "file_upload"
    FILE_DELETE = "file_delete"
    ADMIN_ACTION = "admin_action"
    RATE_LIMIT_HIT = "rate_limit_hit"
    THREAT_DETECTED = "threat_detected"


class ThreatType(str, Enum):
    SQL_INJECTION = "sql_injection"
    XSS_ATTACK = "xss_attack"
    CSRF_ATTACK = "csrf_attack"
    BRUTE_FORCE = "brute_force"
    PATH_TRAVERSAL = "path_traversal"
    COMMAND_INJECTION = "command_injection"
    SSRF = "ssrf"
    LARGE_PAYLOAD = "large_payload"
    SUSPICIOUS_UA = "suspicious_user_agent"
    RATE_LIMIT_ABUSE = "rate_limit_abuse"


class EncryptionAlgorithm(str, Enum):
    AES_256_GCM = "aes_256_gcm"
    AES_256_CBC = "aes_256_cbc"
    CHACHA20_POLY1305 = "chacha20_poly1305"


# ─── Dataclasses — Token ─────────────────────────────────────────────────────

@dataclass
class TokenPair:
    access_token: str = ""
    refresh_token: str = ""
    access_expires_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    refresh_expires_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    token_type: str = "Bearer"
    user_id: str = ""
    device_id: str = ""


@dataclass
class TokenClaims:
    sub: str = ""
    exp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    iat: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    jti: str = field(default_factory=lambda: str(uuid.uuid4()))
    token_type: TokenType = TokenType.ACCESS
    role: Role = Role.USER
    device_id: str = ""
    session_id: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class RefreshTokenRecord:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str = ""
    token_hash: str = ""
    device_id: str = ""
    session_id: str = ""
    is_revoked: bool = False
    expires_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    replaced_by: Optional[str] = None


# ─── Dataclasses — Session ───────────────────────────────────────────────────

@dataclass
class DeviceSession:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str = ""
    device_id: str = ""
    device_fingerprint: str = ""
    device_name: str = ""
    ip_address: str = ""
    user_agent: str = ""
    is_active: bool = True
    last_activity_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    expires_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


# ─── Dataclasses — RBAC ──────────────────────────────────────────────────────

@dataclass
class RoleDefinition:
    name: Role = Role.USER
    permissions: List[Permission] = field(default_factory=list)
    inherits_from: Optional[Role] = None
    description: str = ""
    is_system: bool = True


@dataclass
class AccessCheck:
    user_id: str = ""
    role: Role = Role.USER
    permission: Permission = Permission.READ_PROFILE
    resource_owner_id: Optional[str] = None
    allowed: bool = False
    reason: str = ""


# ─── Dataclasses — Encryption ────────────────────────────────────────────────

@dataclass
class EncryptedData:
    ciphertext: bytes = b""
    nonce: bytes = b""
    tag: bytes = b""
    algorithm: EncryptionAlgorithm = EncryptionAlgorithm.AES_256_GCM
    key_version: int = 0
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class SecretEntry:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    key: str = ""
    value: str = ""
    category: str = "general"
    is_encrypted: bool = True
    version: int = 1
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    expires_at: Optional[datetime] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


# ─── Dataclasses — Privacy ───────────────────────────────────────────────────

@dataclass
class PrivacySettings:
    user_id: str = ""
    data_collection: bool = True
    analytics_enabled: bool = True
    profile_visibility: str = "private"
    third_party_sharing: bool = False
    marketing_emails: bool = False
    voice_recording: bool = True
    personalization: bool = True
    data_retention_days: int = 365
    anonymize_on_delete: bool = True


@dataclass
class DataExportRequest:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str = ""
    status: str = "pending"
    format: str = "json"
    includes: List[str] = field(default_factory=list)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    completed_at: Optional[datetime] = None
    download_url: Optional[str] = None


@dataclass
class AccountDeletionRequest:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str = ""
    status: str = "pending"
    reason: str = ""
    grace_period_days: int = 30
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    scheduled_deletion_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


# ─── Dataclasses — Consent ───────────────────────────────────────────────────

@dataclass
class ConsentRecord:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str = ""
    consent_type: ConsentType = ConsentType.TERMS_OF_SERVICE
    granted: bool = False
    version: str = "1.0"
    ip_address: str = ""
    user_agent: str = ""
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    revoked_at: Optional[datetime] = None


# ─── Dataclasses — Audit ─────────────────────────────────────────────────────

@dataclass
class AuditEntry:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    user_id: Optional[str] = None
    action: AuditAction = AuditAction.LOGIN
    resource_type: str = ""
    resource_id: Optional[str] = None
    details: Dict[str, Any] = field(default_factory=dict)
    ip_address: str = ""
    user_agent: str = ""
    success: bool = True
    threat_level: str = "none"
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


# ─── Dataclasses — Rate Limiting ─────────────────────────────────────────────

@dataclass
class RateLimitResult:
    allowed: bool = True
    limit: int = 0
    remaining: int = 0
    reset_at: Optional[datetime] = None
    retry_after_ms: int = 0
    reason: str = ""


@dataclass
class RateLimitRule:
    name: str = ""
    max_requests: int = 100
    window_seconds: int = 60
    scope: str = "ip"
    block_duration_seconds: int = 0
    enabled: bool = True


# ─── Dataclasses — Security Headers ──────────────────────────────────────────

@dataclass
class SecurityHeaderConfig:
    strict_transport_security: str = "max-age=31536000; includeSubDomains"
    content_type_options: str = "nosniff"
    x_frame_options: str = "DENY"
    x_content_type_options: str = "nosniff"
    x_xss_protection: str = "1; mode=block"
    referrer_policy: str = "strict-origin-when-cross-origin"
    content_security_policy: str = "default-src 'self'"
    permissions_policy: str = "camera=(), microphone=(), geolocation=()"
    cache_control: str = "no-store, no-cache, must-revalidate"
    feature_policy: str = ""


# ─── Dataclasses — Threat Detection ──────────────────────────────────────────

@dataclass
class ThreatEvent:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    threat_type: ThreatType = ThreatType.XSS_ATTACK
    severity: str = "medium"
    source_ip: str = ""
    user_id: Optional[str] = None
    path: str = ""
    payload: str = ""
    blocked: bool = False
    details: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass
class ValidationRule:
    name: str = ""
    pattern: str = ""
    max_length: int = 10000
    min_length: int = 0
    allowed_patterns: List[str] = field(default_factory=list)
    blocked_patterns: List[str] = field(default_factory=list)


# ─── Dataclasses — Password Policy ───────────────────────────────────────────

@dataclass
class PasswordPolicy:
    min_length: int = 12
    max_length: int = 128
    require_uppercase: bool = True
    require_lowercase: bool = True
    require_digit: bool = True
    require_special: bool = True
    min_unique_chars: int = 4
    max_repeated_chars: int = 3
    check_breached: bool = True
    history_count: int = 5


# ─── Dataclasses — Brute Force ───────────────────────────────────────────────

@dataclass
class BruteForceConfig:
    max_attempts: int = 5
    window_seconds: int = 900
    lockout_seconds: int = 1800
    reset_after_seconds: int = 3600
    notify_after_attempts: int = 3


# ─── Protocols ────────────────────────────────────────────────────────────────

@runtime_checkable
class TokenService(Protocol):
    async def create_token_pair(self, user_id: str, role: Role, device_id: str) -> TokenPair: ...
    async def verify_access_token(self, token: str) -> TokenClaims: ...
    async def refresh_tokens(self, refresh_token: str) -> TokenPair: ...
    async def revoke_token(self, token_jti: str) -> bool: ...
    async def revoke_all_user_tokens(self, user_id: str) -> int: ...


@runtime_checkable
class SessionService(Protocol):
    async def create_session(self, user_id: str, ip_address: str, user_agent: str, device_id: str) -> DeviceSession: ...
    async def get_session(self, session_id: str) -> Optional[DeviceSession]: ...
    async def revoke_session(self, session_id: str) -> bool: ...
    async def revoke_all_user_sessions(self, user_id: str) -> int: ...
    async def get_active_sessions(self, user_id: str) -> List[DeviceSession]: ...


@runtime_checkable
class AuditService(Protocol):
    async def log(self, entry: AuditEntry) -> str: ...
    async def query(self, user_id: Optional[str], action: Optional[AuditAction], limit: int) -> List[AuditEntry]: ...


# ─── Protocols — Storage Backends ─────────────────────────────────────────────

@runtime_checkable
class RedisStoreProtocol(Protocol):
    """Contract for Redis security store backends."""

    @property
    def is_available(self) -> bool: ...

    async def add_revoked_jti(self, jti: str, expires_at: datetime) -> bool: ...
    async def is_jti_revoked(self, jti: str) -> bool: ...
    async def store_refresh_record(self, record: RefreshTokenRecord) -> bool: ...
    async def get_refresh_record(self, token_hash: str) -> Optional[RefreshTokenRecord]: ...
    async def delete_refresh_record(self, token_hash: str) -> bool: ...
    async def store_session(self, session: DeviceSession) -> bool: ...
    async def get_session(self, session_id: str) -> Optional[DeviceSession]: ...
    async def delete_session(self, session_id: str) -> bool: ...
    async def get_user_sessions(self, user_id: str) -> List[DeviceSession]: ...
    async def increment_rate_limit(self, key: str, window_seconds: int) -> int: ...
    async def get_rate_limit_count(self, key: str) -> int: ...
    async def set_brute_force_block(self, key: str, block_seconds: int) -> bool: ...
    async def is_brute_force_blocked(self, key: str) -> bool: ...
    async def append_audit_entry(self, entry: AuditEntry) -> bool: ...
    async def get_audit_entries(self, user_id: Optional[str] = None, limit: int = 100) -> List[AuditEntry]: ...
    async def shutdown(self) -> None: ...
