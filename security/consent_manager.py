"""
Security Framework — Consent Manager.

Tracks user consent for data processing, marketing,
and third-party sharing with versioning.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from .interfaces import ConsentRecord, ConsentType

logger = logging.getLogger("nyra.security.consent_manager")


class ConsentManager:
    """Manages user consent records with versioning."""

    def __init__(self) -> None:
        self._consents: Dict[str, List[ConsentRecord]] = {}
        self._current_versions: Dict[ConsentType, str] = {
            ConsentType.TERMS_OF_SERVICE: "1.0",
            ConsentType.PRIVACY_POLICY: "1.0",
            ConsentType.DATA_COLLECTION: "1.0",
            ConsentType.ANALYTICS: "1.0",
            ConsentType.MARKETING_EMAILS: "1.0",
            ConsentType.THIRD_PARTY_SHARING: "1.0",
            ConsentType.VOICE_RECORDING: "1.0",
            ConsentType.PERSONALIZATION: "1.0",
        }

    async def grant_consent(
        self,
        user_id: str,
        consent_type: ConsentType,
        ip_address: str = "",
        user_agent: str = "",
        version: Optional[str] = None,
    ) -> ConsentRecord:
        existing = self.get_active_consent(user_id, consent_type)
        if existing:
            existing.granted = True
            existing.created_at = datetime.now(timezone.utc)
            return existing
        record = ConsentRecord(
            user_id=user_id,
            consent_type=consent_type,
            granted=True,
            version=version or self._current_versions.get(consent_type, "1.0"),
            ip_address=ip_address,
            user_agent=user_agent,
        )
        user_consents = self._consents.setdefault(user_id, [])
        user_consents.append(record)
        logger.info("Consent granted: user=%s, type=%s", user_id, consent_type.value)
        return record

    async def revoke_consent(
        self,
        user_id: str,
        consent_type: ConsentType,
    ) -> bool:
        record = self.get_active_consent(user_id, consent_type)
        if not record:
            return False
        record.granted = False
        record.revoked_at = datetime.now(timezone.utc)
        logger.info("Consent revoked: user=%s, type=%s", user_id, consent_type.value)
        return True

    def get_active_consent(
        self, user_id: str, consent_type: ConsentType
    ) -> Optional[ConsentRecord]:
        consents = self._consents.get(user_id, [])
        for record in reversed(consents):
            if record.consent_type == consent_type:
                return record
        return None

    async def has_consent(
        self,
        user_id: str,
        consent_type: ConsentType,
    ) -> bool:
        record = self.get_active_consent(user_id, consent_type)
        return record is not None and record.granted

    async def get_all_consents(self, user_id: str) -> Dict[str, bool]:
        result: Dict[str, bool] = {}
        for ct in ConsentType:
            result[ct.value] = await self.has_consent(user_id, ct)
        return result

    async def get_consent_history(
        self, user_id: str, consent_type: Optional[ConsentType] = None
    ) -> List[ConsentRecord]:
        consents = self._consents.get(user_id, [])
        if consent_type:
            consents = [c for c in consents if c.consent_type == consent_type]
        return consents

    async def grant_bulk_consents(
        self,
        user_id: str,
        consent_types: List[ConsentType],
        ip_address: str = "",
        user_agent: str = "",
    ) -> List[ConsentRecord]:
        records: List[ConsentRecord] = []
        for ct in consent_types:
            record = await self.grant_consent(user_id, ct, ip_address, user_agent)
            records.append(record)
        return records

    async def check_required_consents(self, user_id: str) -> Dict[str, bool]:
        required = [
            ConsentType.TERMS_OF_SERVICE,
            ConsentType.PRIVACY_POLICY,
        ]
        result: Dict[str, bool] = {}
        for ct in required:
            result[ct.value] = await self.has_consent(user_id, ct)
        return result

    async def update_consent_version(
        self, consent_type: ConsentType, new_version: str
    ) -> None:
        self._current_versions[consent_type] = new_version
        logger.info("Updated consent version: %s -> %s", consent_type.value, new_version)

    def get_stats(self, user_id: Optional[str] = None) -> Dict[str, Any]:
        if user_id:
            consents = self._consents.get(user_id, [])
            granted = sum(1 for c in consents if c.granted)
            return {
                "user_id": user_id,
                "total_consents": len(consents),
                "granted": granted,
                "revoked": len(consents) - granted,
            }
        total_users = len(self._consents)
        total_records = sum(len(v) for v in self._consents.values())
        return {
            "total_users": total_users,
            "total_records": total_records,
            "current_versions": {k.value: v for k, v in self._current_versions.items()},
        }
