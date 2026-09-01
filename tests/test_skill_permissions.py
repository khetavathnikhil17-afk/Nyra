"""Tests for skills.permissions module."""

import pytest
from skills.interfaces import PermissionLevel
from skills.permissions import PermissionPolicy


@pytest.fixture
def policy():
    return PermissionPolicy()


def test_default_user_level(policy):
    level = policy.get_user_level("user1")
    assert level == PermissionLevel.PUBLIC


def test_assign_role(policy):
    policy.assign_role("user1", PermissionLevel.AUTHENTICATED)
    assert policy.get_user_level("user1") == PermissionLevel.AUTHENTICATED


def test_assign_higher_role(policy):
    policy.assign_role("user1", PermissionLevel.AUTHENTICATED)
    policy.assign_role("user1", PermissionLevel.ADMINISTRATOR)
    assert policy.get_user_level("user1") == PermissionLevel.ADMINISTRATOR


def test_remove_role(policy):
    policy.assign_role("user1", PermissionLevel.AUTHENTICATED)
    assert policy.remove_role("user1", PermissionLevel.AUTHENTICATED)
    assert policy.get_user_level("user1") == PermissionLevel.PUBLIC


def test_remove_nonexistent_role(policy):
    assert not policy.remove_role("user1", PermissionLevel.AUTHENTICATED)


def test_check_permission_public(policy):
    assert policy.check_permission("anyone", [PermissionLevel.PUBLIC])


def test_check_permission_authenticated(policy):
    assert not policy.check_permission(
        "user1", [PermissionLevel.AUTHENTICATED],
    )
    policy.assign_role("user1", PermissionLevel.AUTHENTICATED)
    assert policy.check_permission(
        "user1", [PermissionLevel.AUTHENTICATED],
    )


def test_check_permission_hierarchy(policy):
    policy.assign_role("user1", PermissionLevel.ADMINISTRATOR)
    # Admin should have access to lower levels
    assert policy.check_permission(
        "user1", [PermissionLevel.PUBLIC],
    )
    assert policy.check_permission(
        "user1", [PermissionLevel.AUTHENTICATED],
    )
    assert policy.check_permission(
        "user1", [PermissionLevel.OWNER_ONLY],
    )


def test_check_permission_multiple(policy):
    policy.assign_role("user1", PermissionLevel.OWNER_ONLY)
    # Should pass if ANY of the required permissions match
    assert policy.check_permission(
        "user1",
        [PermissionLevel.AUTHENTICATED, PermissionLevel.OWNER_ONLY],
    )


def test_get_user_roles(policy):
    policy.assign_role("user1", PermissionLevel.AUTHENTICATED)
    policy.assign_role("user1", PermissionLevel.OWNER_ONLY)
    roles = policy.get_user_roles("user1")
    assert PermissionLevel.AUTHENTICATED in roles
    assert PermissionLevel.OWNER_ONLY in roles


def test_skill_override(policy):
    policy.set_skill_override("dangerous_skill", [PermissionLevel.ADMINISTRATOR])
    policy.assign_role("user1", PermissionLevel.OWNER_ONLY)
    # Without override, owner could access
    # With override, only admin can
    assert not policy.check_permission(
        "user1",
        [PermissionLevel.PUBLIC],
        skill_id="dangerous_skill",
    )


def test_get_accessible_skills(policy):
    policy.assign_role("user1", PermissionLevel.AUTHENTICATED)
    skills = {
        "public_skill": [],
        "auth_skill": [PermissionLevel.AUTHENTICATED],
        "admin_skill": [PermissionLevel.ADMINISTRATOR],
    }
    accessible = policy.get_accessible_skills("user1", skills)
    assert "public_skill" in accessible
    assert "auth_skill" in accessible
    assert "admin_skill" not in accessible
