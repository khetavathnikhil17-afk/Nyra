"""
Security Framework — Privacy Manager.

GDPR/CCPA privacy controls, data export, account deletion,
and data retention policies.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from .interfaces import AccountDeletionRequest, DataExportRequest, PrivacySettings

logger = logging.getLogger("nyra.security.privacy_manager")


class PrivacyManager:
    """Manages user privacy, data export, and account deletion."""

    def __init__(self) -> None:
        self._settings: Dict[str, PrivacySettings] = {}
        self._export_requests: Dict[str, DataExportRequest] = {}
        self._deletion_requests: Dict[str, AccountDeletionRequest] = {}

    async def get_privacy_settings(self, user_id: str) -> PrivacySettings:
        if user_id not in self._settings:
            self._settings[user_id] = PrivacySettings(user_id=user_id)
        return self._settings[user_id]

    async def update_privacy_settings(
        self,
        user_id: str,
        **kwargs: Any,
    ) -> PrivacySettings:
        settings = await self.get_privacy_settings(user_id)
        for key, value in kwargs.items():
            if hasattr(settings, key):
                setattr(settings, key, value)
        self._settings[user_id] = settings
        logger.info("Updated privacy settings for user %s", user_id)
        return settings

    async def request_data_export(
        self,
        user_id: str,
        format: str = "json",
        includes: Optional[List[str]] = None,
    ) -> DataExportRequest:
        request = DataExportRequest(
            user_id=user_id,
            format=format,
            includes=includes or [
                "profile", "conversations", "files", "settings", "consent",
            ],
        )
        self._export_requests[request.id] = request
        logger.info("Data export requested by user %s (format=%s)", user_id, format)
        return request

    async def get_export_request(self, request_id: str) -> Optional[DataExportRequest]:
        return self._export_requests.get(request_id)

    async def complete_export(
        self, request_id: str, download_url: str
    ) -> Optional[DataExportRequest]:
        request = self._export_requests.get(request_id)
        if not request:
            return None
        request.status = "completed"
        request.download_url = download_url
        request.completed_at = datetime.now(timezone.utc)
        return request

    async def request_account_deletion(
        self,
        user_id: str,
        reason: str = "",
        grace_period_days: int = 30,
    ) -> AccountDeletionRequest:
        existing = [
            r for r in self._deletion_requests.values()
            if r.user_id == user_id and r.status == "pending"
        ]
        if existing:
            return existing[0]
        from datetime import timedelta
        request = AccountDeletionRequest(
            user_id=user_id,
            reason=reason,
            grace_period_days=grace_period_days,
            scheduled_deletion_at=datetime.now(timezone.utc) + timedelta(days=grace_period_days),
        )
        self._deletion_requests[request.id] = request
        logger.info(
            "Account deletion requested by user %s (grace=%d days)",
            user_id, grace_period_days,
        )
        return request

    async def cancel_account_deletion(self, user_id: str) -> bool:
        for request in self._deletion_requests.values():
            if request.user_id == user_id and request.status == "pending":
                request.status = "cancelled"
                logger.info("Account deletion cancelled for user %s", user_id)
                return True
        return False

    async def get_deletion_request(
        self, user_id: str
    ) -> Optional[AccountDeletionRequest]:
        for request in self._deletion_requests.values():
            if request.user_id == user_id and request.status == "pending":
                return request
        return None

    async def execute_deletion(self, request_id: str) -> bool:
        request = self._deletion_requests.get(request_id)
        if not request or request.status != "pending":
            return False
        now = datetime.now(timezone.utc)
        if request.scheduled_deletion_at and now < request.scheduled_deletion_at:
            logger.warning(
                "Cannot delete account yet: grace period not over for user %s",
                request.user_id,
            )
            return False
        request.status = "completed"
        request.completed_at = now
        logger.info("Account deletion executed for user %s", request.user_id)
        return True

    async def check_data_retention(self, user_id: str) -> Dict[str, Any]:
        settings = await self.get_privacy_settings(user_id)
        return {
            "user_id": user_id,
            "retention_days": settings.data_retention_days,
            "data_collection": settings.data_collection,
            "analytics_enabled": settings.analytics_enabled,
            "third_party_sharing": settings.third_party_sharing,
        }

    async def can_collect_data(self, user_id: str, data_type: str) -> bool:
        settings = await self.get_privacy_settings(user_id)
        if data_type == "analytics":
            return settings.analytics_enabled
        if data_type == "voice":
            return settings.voice_recording
        if data_type == "personalization":
            return settings.personalization
        return settings.data_collection

    def get_stats(self) -> Dict[str, Any]:
        return {
            "total_users_with_settings": len(self._settings),
            "pending_exports": sum(
                1 for r in self._export_requests.values() if r.status == "pending"
            ),
            "pending_deletions": sum(
                1 for r in self._deletion_requests.values() if r.status == "pending"
            ),
        }
