"""
Security Framework — Permission System.

Granular permission checking with resource-level access control.
"""

from __future__ import annotations

import logging
from typing import Any, Callable, Dict, List, Optional, Set

from .interfaces import AccessCheck, Permission, Role

logger = logging.getLogger("nyra.security.permissions")


class PermissionChecker:
    """Granular permission system with resource-level access control."""

    def __init__(self, rbac_manager: object) -> None:
        self._rbac = rbac_manager
        self._custom_checkers: Dict[str, Callable[..., Any]] = {}
        self._permission_groups: Dict[str, List[Permission]] = {}

    def register_custom_checker(
        self, permission_name: str, checker: Callable[..., Any]
    ) -> None:
        self._custom_checkers[permission_name] = checker

    def define_permission_group(self, group_name: str, permissions: List[Permission]) -> None:
        self._permission_groups[group_name] = permissions

    async def check(
        self,
        user_id: str,
        permission: Permission,
        resource_owner_id: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> AccessCheck:
        checker = self._custom_checkers.get(permission.value)
        if checker:
            import asyncio
            if asyncio.iscoroutinefunction(checker):
                return await checker(user_id, resource_owner_id, context)
            return checker(user_id, resource_owner_id, context)
        return await self._rbac.check_access(user_id, permission, resource_owner_id)

    async def check_any(
        self,
        user_id: str,
        permissions: List[Permission],
        resource_owner_id: Optional[str] = None,
    ) -> AccessCheck:
        for perm in permissions:
            result = await self.check(user_id, perm, resource_owner_id)
            if result.allowed:
                return result
        return AccessCheck(
            user_id=user_id,
            permission=permissions[0] if permissions else Permission.READ_PROFILE,
            allowed=False,
            reason="No matching permission found",
        )

    async def check_all(
        self,
        user_id: str,
        permissions: List[Permission],
        resource_owner_id: Optional[str] = None,
    ) -> AccessCheck:
        for perm in permissions:
            result = await self.check(user_id, perm, resource_owner_id)
            if not result.allowed:
                return result
        return AccessCheck(
            user_id=user_id,
            permission=permissions[0] if permissions else Permission.READ_PROFILE,
            allowed=True,
            reason="All permissions granted",
        )

    def get_permissions_for_group(self, group_name: str) -> List[Permission]:
        return self._permission_groups.get(group_name, [])

    async def filter_allowed_resources(
        self,
        user_id: str,
        permission: Permission,
        resource_ids: List[str],
    ) -> List[str]:
        allowed: List[str] = []
        for rid in resource_ids:
            result = await self.check(user_id, permission, rid)
            if result.allowed:
                allowed.append(rid)
        return allowed

    def get_user_effective_permissions(self, user_id: str) -> Set[Permission]:
        return self._rbac.get_user_permissions(user_id)

    def get_stats(self) -> Dict[str, Any]:
        return {
            "custom_checkers": list(self._custom_checkers.keys()),
            "permission_groups": {
                k: [p.value for p in v] for k, v in self._permission_groups.items()
            },
        }
