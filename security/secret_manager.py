"""
Security Framework — Secret Manager.

Secure secret storage, rotation, and access control.
"""

from __future__ import annotations

import logging
import secrets
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from .encryption import EncryptionManager
from .interfaces import SecretEntry

logger = logging.getLogger("nyra.security.secret_manager")


class SecretManager:
    """Manages secrets with encryption and access control."""

    def __init__(self, encryption_manager: Optional[EncryptionManager] = None) -> None:
        self._encryption = encryption_manager or EncryptionManager()
        self._secrets: Dict[str, SecretEntry] = {}
        self._access_log: List[Dict[str, Any]] = []

    async def set_secret(
        self,
        key: str,
        value: str,
        category: str = "general",
        expires_at: Optional[datetime] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> SecretEntry:
        encrypted_value = self._encryption.encrypt_string(value, key)
        existing = self._secrets.get(key)
        version = (existing.version + 1) if existing else 1
        entry = SecretEntry(
            key=key,
            value=encrypted_value,
            category=category,
            is_encrypted=True,
            version=version,
            expires_at=expires_at,
            metadata=metadata or {},
        )
        self._secrets[key] = entry
        logger.info("Stored secret %s (v%d, category=%s)", key, version, category)
        return entry

    async def get_secret(self, key: str, accessor: str = "system") -> Optional[str]:
        entry = self._secrets.get(key)
        if not entry:
            return None
        if entry.expires_at and datetime.now(timezone.utc) > entry.expires_at:
            logger.warning("Secret %s has expired", key)
            return None
        self._access_log.append({
            "key": key,
            "accessor": accessor,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
        try:
            return self._encryption.decrypt_string(entry.value, key)
        except Exception as exc:
            logger.error("Failed to decrypt secret %s: %s", key, exc)
            return None

    async def get_secret_metadata(self, key: str) -> Optional[Dict[str, Any]]:
        entry = self._secrets.get(key)
        if not entry:
            return None
        return {
            "key": entry.key,
            "category": entry.category,
            "version": entry.version,
            "is_encrypted": entry.is_encrypted,
            "created_at": entry.created_at.isoformat(),
            "updated_at": entry.updated_at.isoformat(),
            "expires_at": entry.expires_at.isoformat() if entry.expires_at else None,
        }

    async def delete_secret(self, key: str) -> bool:
        if key in self._secrets:
            del self._secrets[key]
            logger.info("Deleted secret %s", key)
            return True
        return False

    async def rotate_secret(
        self, key: str, new_value: str, accessor: str = "system"
    ) -> Optional[SecretEntry]:
        entry = self._secrets.get(key)
        if not entry:
            return None
        old_version = entry.version
        result = await self.set_secret(key, new_value, entry.category)
        logger.info("Rotated secret %s (v%d -> v%d)", key, old_version, result.version)
        return result

    async def list_secrets(
        self,
        category: Optional[str] = None,
        include_values: bool = False,
    ) -> List[Dict[str, Any]]:
        results: List[Dict[str, Any]] = []
        for entry in self._secrets.values():
            if category and entry.category != category:
                continue
            info: Dict[str, Any] = {
                "key": entry.key,
                "category": entry.category,
                "version": entry.version,
                "created_at": entry.created_at.isoformat(),
                "expires_at": entry.expires_at.isoformat() if entry.expires_at else None,
            }
            if include_values:
                try:
                    info["value"] = self._encryption.decrypt_string(entry.value, entry.key)
                except Exception:
                    info["value"] = None
            results.append(info)
        return results

    async def generate_secret_key(
        self, length: int = 32, prefix: str = ""
    ) -> str:
        key = secrets.token_urlsafe(length)
        if prefix:
            key = f"{prefix}_{key}"
        return key

    async def cleanup_expired(self) -> int:
        now = datetime.now(timezone.utc)
        expired = [
            key for key, entry in self._secrets.items()
            if entry.expires_at and entry.expires_at < now
        ]
        for key in expired:
            del self._secrets[key]
        return len(expired)

    def get_access_log(
        self, key: Optional[str] = None, limit: int = 100
    ) -> List[Dict[str, Any]]:
        log = self._access_log
        if key:
            log = [e for e in log if e["key"] == key]
        return log[-limit:]

    def get_stats(self) -> Dict[str, Any]:
        categories: Dict[str, int] = {}
        for entry in self._secrets.values():
            categories[entry.category] = categories.get(entry.category, 0) + 1
        return {
            "total_secrets": len(self._secrets),
            "by_category": categories,
            "total_accesses": len(self._access_log),
        }
