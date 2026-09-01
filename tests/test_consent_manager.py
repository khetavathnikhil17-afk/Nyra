"""Tests for security/consent_manager.py."""

import pytest
from security.consent_manager import ConsentManager
from security.interfaces import ConsentType


class TestConsentGrant:
    @pytest.mark.asyncio
    async def test_grant_consent(self):
        cm = ConsentManager()
        record = await cm.grant_consent(
            "user-1", ConsentType.TERMS_OF_SERVICE, ip_address="1.2.3.4",
        )
        assert record.granted is True
        assert record.user_id == "user-1"
        assert record.consent_type == ConsentType.TERMS_OF_SERVICE

    @pytest.mark.asyncio
    async def test_grant_consent_re_grant(self):
        cm = ConsentManager()
        r1 = await cm.grant_consent("user-1", ConsentType.ANALYTICS)
        r2 = await cm.grant_consent("user-1", ConsentType.ANALYTICS)
        assert r1.id == r2.id
        assert r2.granted is True

    @pytest.mark.asyncio
    async def test_grant_bulk_consents(self):
        cm = ConsentManager()
        records = await cm.grant_bulk_consents(
            "user-1",
            [ConsentType.TERMS_OF_SERVICE, ConsentType.PRIVACY_POLICY, ConsentType.ANALYTICS],
        )
        assert len(records) == 3


class TestConsentRevoke:
    @pytest.mark.asyncio
    async def test_revoke_consent(self):
        cm = ConsentManager()
        await cm.grant_consent("user-1", ConsentType.MARKETING_EMAILS)
        result = await cm.revoke_consent("user-1", ConsentType.MARKETING_EMAILS)
        assert result is True

        has = await cm.has_consent("user-1", ConsentType.MARKETING_EMAILS)
        assert has is False

    @pytest.mark.asyncio
    async def test_revoke_nonexistent(self):
        cm = ConsentManager()
        result = await cm.revoke_consent("user-1", ConsentType.MARKETING_EMAILS)
        assert result is False


class TestConsentCheck:
    @pytest.mark.asyncio
    async def test_has_consent_true(self):
        cm = ConsentManager()
        await cm.grant_consent("user-1", ConsentType.DATA_COLLECTION)
        assert await cm.has_consent("user-1", ConsentType.DATA_COLLECTION) is True

    @pytest.mark.asyncio
    async def test_has_consent_false(self):
        cm = ConsentManager()
        assert await cm.has_consent("user-1", ConsentType.DATA_COLLECTION) is False

    @pytest.mark.asyncio
    async def test_get_all_consents(self):
        cm = ConsentManager()
        await cm.grant_consent("user-1", ConsentType.TERMS_OF_SERVICE)
        await cm.grant_consent("user-1", ConsentType.PRIVACY_POLICY)

        all_consents = await cm.get_all_consents("user-1")
        assert all_consents[ConsentType.TERMS_OF_SERVICE.value] is True
        assert all_consents[ConsentType.PRIVACY_POLICY.value] is True
        assert all_consents[ConsentType.ANALYTICS.value] is False

    @pytest.mark.asyncio
    async def test_check_required_consents(self):
        cm = ConsentManager()
        result = await cm.check_required_consents("user-1")
        assert result[ConsentType.TERMS_OF_SERVICE.value] is False
        assert result[ConsentType.PRIVACY_POLICY.value] is False

        await cm.grant_consent("user-1", ConsentType.TERMS_OF_SERVICE)
        result = await cm.check_required_consents("user-1")
        assert result[ConsentType.TERMS_OF_SERVICE.value] is True
        assert result[ConsentType.PRIVACY_POLICY.value] is False


class TestConsentHistory:
    @pytest.mark.asyncio
    async def test_get_consent_history(self):
        cm = ConsentManager()
        await cm.grant_consent("user-1", ConsentType.TERMS_OF_SERVICE)
        await cm.grant_consent("user-1", ConsentType.ANALYTICS)
        await cm.revoke_consent("user-1", ConsentType.TERMS_OF_SERVICE)

        history = await cm.get_consent_history("user-1")
        # 2 grants + 1 revoke = 2 unique consent types tracked
        assert len(history) == 2

    @pytest.mark.asyncio
    async def test_get_consent_history_filtered(self):
        cm = ConsentManager()
        await cm.grant_consent("user-1", ConsentType.TERMS_OF_SERVICE)
        await cm.grant_consent("user-1", ConsentType.ANALYTICS)

        history = await cm.get_consent_history("user-1", ConsentType.ANALYTICS)
        assert len(history) == 1


class TestConsentVersioning:
    @pytest.mark.asyncio
    async def test_update_consent_version(self):
        cm = ConsentManager()
        await cm.update_consent_version(ConsentType.TERMS_OF_SERVICE, "2.0")

        record = await cm.grant_consent("user-1", ConsentType.TERMS_OF_SERVICE)
        assert record.version == "2.0"

    @pytest.mark.asyncio
    async def test_grant_with_custom_version(self):
        cm = ConsentManager()
        record = await cm.grant_consent(
            "user-1", ConsentType.PRIVACY_POLICY, version="3.1",
        )
        assert record.version == "3.1"


class TestConsentStats:
    @pytest.mark.asyncio
    async def test_get_stats_user(self):
        cm = ConsentManager()
        await cm.grant_consent("user-1", ConsentType.TERMS_OF_SERVICE)
        await cm.grant_consent("user-1", ConsentType.ANALYTICS)
        await cm.revoke_consent("user-1", ConsentType.ANALYTICS)

        stats = cm.get_stats("user-1")
        assert stats["user_id"] == "user-1"
        assert stats["total_consents"] == 2
        assert stats["granted"] == 1
        assert stats["revoked"] == 1

    @pytest.mark.asyncio
    async def test_get_stats_global(self):
        cm = ConsentManager()
        await cm.grant_consent("user-1", ConsentType.TERMS_OF_SERVICE)
        await cm.grant_consent("user-2", ConsentType.ANALYTICS)

        stats = cm.get_stats()
        assert stats["total_users"] == 2
        assert stats["total_records"] == 2
        assert "current_versions" in stats
