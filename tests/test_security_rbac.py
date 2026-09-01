import pytest
from security.rbac import RBACManager
from security.interfaces import Permission, Role


@pytest.fixture
def rbac():
    return RBACManager()


@pytest.mark.asyncio
class TestRBAC:
    async def test_default_user_role(self, rbac):
        rbac.set_user_role("u1", Role.USER)
        role = rbac.get_user_role("u1")
        assert role == Role.USER

    async def test_user_has_basic_permissions(self, rbac):
        rbac.set_user_role("u1", Role.USER)
        perms = rbac.get_user_permissions("u1")
        assert Permission.READ_PROFILE in perms
        assert Permission.WRITE_PROFILE in perms

    async def test_admin_has_admin_permissions(self, rbac):
        rbac.set_user_role("u1", Role.ADMIN)
        perms = rbac.get_user_permissions("u1")
        assert Permission.MANAGE_USERS in perms
        assert Permission.ADMIN_ACCESS in perms

    async def test_inherited_permissions(self, rbac):
        rbac.set_user_role("u1", Role.MODERATOR)
        perms = rbac.get_user_permissions("u1")
        assert Permission.READ_PROFILE in perms
        assert Permission.DELETE_CONVERSATIONS in perms

    async def test_check_access_allowed(self, rbac):
        rbac.set_user_role("u1", Role.USER)
        result = await rbac.check_access("u1", Permission.READ_PROFILE)
        assert result.allowed

    async def test_check_access_denied(self, rbac):
        rbac.set_user_role("u1", Role.USER)
        result = await rbac.check_access("u1", Permission.MANAGE_USERS)
        assert not result.allowed

    async def test_admin_resource_override(self, rbac):
        rbac.set_user_role("u1", Role.ADMIN)
        result = await rbac.check_access(
            "u1", Permission.DELETE_CONVERSATIONS, resource_owner_id="other_user",
        )
        assert result.allowed

    async def test_custom_role(self, rbac):
        rbac.define_role(
            Role.MODERATOR,
            [Permission.READ_PROFILE, Permission.VIEW_AUDIT_LOGS],
            description="Custom mod",
        )
        perms = rbac.get_role_permissions(Role.MODERATOR)
        assert Permission.VIEW_AUDIT_LOGS in perms

    async def test_user_permission_override(self, rbac):
        rbac.set_user_role("u1", Role.USER)
        rbac.add_user_permission("u1", Permission.MANAGE_USERS)
        result = await rbac.check_access("u1", Permission.MANAGE_USERS)
        assert result.allowed
