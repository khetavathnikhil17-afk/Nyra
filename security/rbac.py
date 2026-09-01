"""
Security Framework — Role-Based Access Control.

Manages roles, permission inheritance, and access checks.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Set

from .interfaces import AccessCheck, Permission, Role, RoleDefinition

logger = logging.getLogger("nyra.security.rbac")


class RBACManager:
    """Role-Based Access Control manager with permission inheritance."""

    def __init__(self) -> None:
        self._roles: Dict[Role, RoleDefinition] = {}
        self._user_roles: Dict[str, Role] = {}
        self._custom_permissions: Dict[str, List[Permission]] = {}
        self._init_default_roles()

    def _init_default_roles(self) -> None:
        self._roles[Role.ANONYMOUS] = RoleDefinition(
            name=Role.ANONYMOUS,
            permissions=[],
            description="Unauthenticated user",
        )
        self._roles[Role.USER] = RoleDefinition(
            name=Role.USER,
            permissions=[
                Permission.READ_PROFILE,
                Permission.WRITE_PROFILE,
                Permission.READ_CONVERSATIONS,
                Permission.WRITE_CONVERSATIONS,
                Permission.READ_FILES,
                Permission.WRITE_FILES,
                Permission.EXPORT_DATA,
                Permission.DELETE_ACCOUNT,
            ],
            description="Standard user",
        )
        self._roles[Role.MODERATOR] = RoleDefinition(
            name=Role.MODERATOR,
            permissions=[
                Permission.DELETE_CONVERSATIONS,
                Permission.DELETE_FILES,
                Permission.VIEW_AUDIT_LOGS,
            ],
            inherits_from=Role.USER,
            description="Moderator",
        )
        self._roles[Role.ADMIN] = RoleDefinition(
            name=Role.ADMIN,
            permissions=[
                Permission.MANAGE_USERS,
                Permission.MANAGE_SETTINGS,
                Permission.VIEW_AUDIT_LOGS,
                Permission.MANAGE_ROLES,
                Permission.ADMIN_ACCESS,
                Permission.MANAGE_API_KEYS,
            ],
            inherits_from=Role.MODERATOR,
            description="Administrator",
        )
        self._roles[Role.SUPER_ADMIN] = RoleDefinition(
            name=Role.SUPER_ADMIN,
            permissions=[],
            inherits_from=Role.ADMIN,
            description="Super administrator with all permissions",
        )

    def set_user_role(self, user_id: str, role: Role) -> None:
        self._user_roles[user_id] = role
        logger.info("Set role %s for user %s", role.value, user_id)

    def get_user_role(self, user_id: str) -> Role:
        return self._user_roles.get(user_id, Role.USER)

    def define_role(
        self,
        name: Role,
        permissions: List[Permission],
        inherits_from: Optional[Role] = None,
        description: str = "",
    ) -> None:
        self._roles[name] = RoleDefinition(
            name=name,
            permissions=permissions,
            inherits_from=inherits_from,
            description=description,
            is_system=False,
        )

    def add_permission_to_role(self, role: Role, permission: Permission) -> None:
        defn = self._roles.get(role)
        if defn and permission not in defn.permissions:
            defn.permissions.append(permission)

    def remove_permission_from_role(self, role: Role, permission: Permission) -> None:
        defn = self._roles.get(role)
        if defn and permission in defn.permissions:
            defn.permissions.remove(permission)

    def add_user_permission(self, user_id: str, permission: Permission) -> None:
        perms = self._custom_permissions.setdefault(user_id, [])
        if permission not in perms:
            perms.append(permission)

    def remove_user_permission(self, user_id: str, permission: Permission) -> None:
        perms = self._custom_permissions.get(user_id, [])
        if permission in perms:
            perms.remove(permission)

    def get_role_permissions(self, role: Role) -> Set[Permission]:
        permissions: Set[Permission] = set()
        visited: Set[Role] = set()
        current: Optional[Role] = role
        while current and current not in visited:
            visited.add(current)
            defn = self._roles.get(current)
            if defn:
                permissions.update(defn.permissions)
                current = defn.inherits_from
            else:
                break
        return permissions

    def get_user_permissions(self, user_id: str) -> Set[Permission]:
        role = self.get_user_role(user_id)
        permissions = self.get_role_permissions(role)
        custom = self._custom_permissions.get(user_id, [])
        permissions.update(custom)
        return permissions

    async def check_access(
        self,
        user_id: str,
        permission: Permission,
        resource_owner_id: Optional[str] = None,
    ) -> AccessCheck:
        role = self.get_user_role(user_id)
        all_permissions = self.get_user_permissions(user_id)
        if Role.SUPER_ADMIN in (role,):
            return AccessCheck(
                user_id=user_id,
                role=role,
                permission=permission,
                resource_owner_id=resource_owner_id,
                allowed=True,
                reason="Super admin bypass",
            )
        if permission in all_permissions:
            if resource_owner_id and resource_owner_id != user_id:
                if role in (Role.ADMIN, Role.MODERATOR):
                    return AccessCheck(
                        user_id=user_id,
                        role=role,
                        permission=permission,
                        resource_owner_id=resource_owner_id,
                        allowed=True,
                        reason="Admin/moderator override",
                    )
                return AccessCheck(
                    user_id=user_id,
                    role=role,
                    permission=permission,
                    resource_owner_id=resource_owner_id,
                    allowed=False,
                    reason="Not resource owner",
                )
            return AccessCheck(
                user_id=user_id,
                role=role,
                permission=permission,
                resource_owner_id=resource_owner_id,
                allowed=True,
                reason="Permission granted",
            )
        return AccessCheck(
            user_id=user_id,
            role=role,
            permission=permission,
            resource_owner_id=resource_owner_id,
            allowed=False,
            reason=f"Role {role.value} lacks permission {permission.value}",
        )

    def get_role_definitions(self) -> Dict[str, Dict[str, Any]]:
        result: Dict[str, Dict[str, Any]] = {}
        for role, defn in self._roles.items():
            result[role.value] = {
                "name": defn.name.value,
                "permissions": [p.value for p in defn.permissions],
                "inherits_from": defn.inherits_from.value if defn.inherits_from else None,
                "description": defn.description,
                "is_system": defn.is_system,
            }
        return result

    def get_stats(self) -> Dict[str, Any]:
        return {
            "total_roles": len(self._roles),
            "total_user_assignments": len(self._user_roles),
            "roles": [r.value for r in self._roles],
        }
