"""
Skills Framework — Permission System.

Implements role-based access control for skills,
supporting multiple permission levels and custom policies.
"""

from __future__ import annotations

import logging
from typing import Dict, List, Optional, Set

from skills.interfaces import PermissionLevel

logger = logging.getLogger("nyra.skills.permissions")


class PermissionPolicy:
    """
    Defines permission requirements for skill access.

    Supports role hierarchy, custom policies, and
    per-skill permission overrides.
    """

    # Permission hierarchy (higher includes lower)
    HIERARCHY: Dict[PermissionLevel, int] = {
        PermissionLevel.PUBLIC: 0,
        PermissionLevel.AUTHENTICATED: 1,
        PermissionLevel.OWNER_ONLY: 2,
        PermissionLevel.DANGEROUS: 3,
        PermissionLevel.ADMINISTRATOR: 4,
    }

    def __init__(self) -> None:
        self._user_roles: Dict[str, Set[PermissionLevel]] = {}
        self._skill_overrides: Dict[str, List[PermissionLevel]] = {}

    def assign_role(
        self,
        user_id: str,
        role: PermissionLevel,
    ) -> None:
        """Assign a role to a user."""
        if user_id not in self._user_roles:
            self._user_roles[user_id] = set()
        self._user_roles[user_id].add(role)
        logger.debug("Assigned role %s to user %s", role.value, user_id)

    def remove_role(
        self,
        user_id: str,
        role: PermissionLevel,
    ) -> bool:
        """Remove a role from a user."""
        if user_id in self._user_roles:
            if role in self._user_roles[user_id]:
                self._user_roles[user_id].discard(role)
                return True
        return False

    def get_user_level(self, user_id: str) -> PermissionLevel:
        """Get the highest permission level a user has."""
        roles = self._user_roles.get(user_id, set())
        if not roles:
            return PermissionLevel.PUBLIC

        highest = PermissionLevel.PUBLIC
        for role in roles:
            if self.HIERARCHY.get(role, 0) > self.HIERARCHY.get(highest, 0):
                highest = role
        return highest

    def get_user_roles(self, user_id: str) -> Set[PermissionLevel]:
        """Get all roles for a user."""
        return self._user_roles.get(user_id, set()).copy()

    def set_skill_override(
        self,
        skill_id: str,
        required: List[PermissionLevel],
    ) -> None:
        """Override permissions for a specific skill."""
        self._skill_overrides[skill_id] = required

    def check_permission(
        self,
        user_id: str,
        required_permissions: List[PermissionLevel],
        skill_id: Optional[str] = None,
    ) -> bool:
        """
        Check if a user has permission to use a skill.

        A user needs at least ONE of the required permissions.
        If no permissions are required, access is granted.
        """
        # Check for skill-specific overrides
        if skill_id and skill_id in self._skill_overrides:
            required_permissions = self._skill_overrides[skill_id]

        if not required_permissions:
            return True

        user_level = self.HIERARCHY.get(self.get_user_level(user_id), 0)

        for required in required_permissions:
            required_level = self.HIERARCHY.get(required, 0)
            if user_level >= required_level:
                return True

        logger.warning(
            "Permission denied: user=%s required=%s",
            user_id,
            [p.value for p in required_permissions],
        )
        return False

    def check_skill_access(
        self,
        user_id: str,
        skill_id: str,
        required_permissions: List[PermissionLevel],
    ) -> bool:
        """Check if a user can access a specific skill."""
        return self.check_permission(
            user_id, required_permissions, skill_id,
        )

    def get_accessible_skills(
        self,
        user_id: str,
        skill_permissions: Dict[str, List[PermissionLevel]],
    ) -> List[str]:
        """Get all skill IDs a user can access."""
        accessible = []
        for skill_id, required in skill_permissions.items():
            if self.check_permission(user_id, required, skill_id):
                accessible.append(skill_id)
        return accessible
