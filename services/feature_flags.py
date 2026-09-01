"""
Feature Flags — Runtime feature toggle system.

Allow enabling/disabling features without deployment.
Supports percentage rollouts, user allowlists, and environment targeting.
"""

from __future__ import annotations

import hashlib
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import FeatureFlagModel

logger = logging.getLogger("nyra.services.feature_flags")


class FeatureFlagService:
    """Manages feature flags with rollout and targeting support."""

    def __init__(
        self,
        db: AsyncSession,
        *,
        environment: str = "development",
    ) -> None:
        self._db = db
        self._environment = environment
        self._cache: Dict[str, FeatureFlagModel] = {}

    async def initialize(self) -> None:
        """Load all feature flags into cache."""
        result = await self._db.execute(select(FeatureFlagModel))
        for flag in result.scalars().all():
            self._cache[flag.key] = flag
        logger.info("Loaded %d feature flags", len(self._cache))

    async def is_enabled(
        self,
        key: str,
        *,
        user_id: Optional[str] = None,
    ) -> bool:
        """
        Check if a feature flag is enabled for a user.

        Evaluation order:
        1. Flag exists and is globally disabled → False
        2. Environment doesn't match → False
        3. User is in denied list → False
        4. User is in allowed list → True
        5. Rollout percentage check → True/False
        6. Default → False
        """
        flag = self._cache.get(key)
        if flag is None:
            # Try DB
            result = await self._db.execute(
                select(FeatureFlagModel).where(FeatureFlagModel.key == key),
            )
            flag = result.scalar_one_or_none()
            if flag is None:
                return False
            self._cache[key] = flag

        # Global toggle
        if not flag.is_enabled:
            return False

        # Environment filter
        if flag.environment not in ("all", self._environment):
            return False

        # User deny list
        if user_id and flag.denied_user_ids:
            if user_id in flag.denied_user_ids:
                return False

        # User allow list
        if user_id and flag.allowed_user_ids:
            if user_id in flag.allowed_user_ids:
                return True

        # Percentage rollout (deterministic based on user_id + flag key)
        if flag.rollout_percentage < 100 and user_id:
            hash_input = f"{key}:{user_id}"
            hash_val = int(hashlib.md5(hash_input.encode()).hexdigest(), 16)
            bucket = hash_val % 100
            return bucket < flag.rollout_percentage

        return True

    async def get_flag(
        self,
        key: str,
    ) -> Optional[Dict[str, Any]]:
        """Get flag details."""
        flag = self._cache.get(key)
        if flag is None:
            return None
        return {
            "key": flag.key,
            "name": flag.name,
            "description": flag.description,
            "is_enabled": flag.is_enabled,
            "rollout_percentage": flag.rollout_percentage,
            "environment": flag.environment,
            "created_at": flag.created_at.isoformat(),
        }

    async def list_flags(
        self,
        *,
        enabled_only: bool = False,
    ) -> List[Dict[str, Any]]:
        """List all feature flags."""
        flags = list(self._cache.values())
        if enabled_only:
            flags = [f for f in flags if f.is_enabled]
        return [
            {
                "key": f.key,
                "name": f.name,
                "description": f.description,
                "is_enabled": f.is_enabled,
                "rollout_percentage": f.rollout_percentage,
                "environment": f.environment,
            }
            for f in flags
        ]

    async def create_flag(
        self,
        *,
        key: str,
        name: str,
        description: Optional[str] = None,
        is_enabled: bool = False,
        rollout_percentage: int = 100,
        allowed_user_ids: Optional[List[str]] = None,
        denied_user_ids: Optional[List[str]] = None,
        environment: str = "all",
    ) -> FeatureFlagModel:
        """Create a new feature flag."""
        flag = FeatureFlagModel(
            key=key,
            name=name,
            description=description,
            is_enabled=is_enabled,
            rollout_percentage=rollout_percentage,
            allowed_user_ids=allowed_user_ids,
            denied_user_ids=denied_user_ids,
            environment=environment,
        )
        self._db.add(flag)
        self._cache[key] = flag
        await self._db.flush()
        return flag

    async def update_flag(
        self,
        key: str,
        *,
        is_enabled: Optional[bool] = None,
        rollout_percentage: Optional[int] = None,
        allowed_user_ids: Optional[List[str]] = None,
        denied_user_ids: Optional[List[str]] = None,
        environment: Optional[str] = None,
    ) -> Optional[FeatureFlagModel]:
        """Update an existing feature flag."""
        flag = self._cache.get(key)
        if flag is None:
            return None

        if is_enabled is not None:
            flag.is_enabled = is_enabled
        if rollout_percentage is not None:
            flag.rollout_percentage = rollout_percentage
        if allowed_user_ids is not None:
            flag.allowed_user_ids = allowed_user_ids
        if denied_user_ids is not None:
            flag.denied_user_ids = denied_user_ids
        if environment is not None:
            flag.environment = environment

        flag.updated_at = datetime.now(timezone.utc)
        await self._db.flush()
        return flag

    async def delete_flag(self, key: str) -> bool:
        """Delete a feature flag."""
        flag = self._cache.get(key)
        if flag is None:
            return False
        await self._db.delete(flag)
        self._cache.pop(key, None)
        await self._db.flush()
        return True

    def refresh_cache(self) -> None:
        """Force cache refresh on next access."""
        self._cache.clear()
