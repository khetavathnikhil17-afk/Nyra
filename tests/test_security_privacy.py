import pytest
from security.privacy_manager import PrivacyManager
from security.consent_manager import ConsentManager
from security.interfaces import ConsentType


@pytest.fixture
def pm():
    return PrivacyManager()


@pytest.fixture
def cm():
    return ConsentManager()


@pytest.mark.asyncio
class TestPrivacySettings:
    async def test_get_default_settings(self, pm):
        settings = await pm.get_privacy_settings("u1")
        assert settings.data_collection is True
        assert settings.analytics_enabled is True

    async def test_update_settings(self, pm):
        settings = await pm.update_privacy_settings("u1", data_collection=False)
        assert settings.data_collection is False

    async def test_can_collect_data(self, pm):
        assert await pm.can_collect_data("u1", "analytics")
        await pm.update_privacy_settings("u1", analytics_enabled=False)
        assert not await pm.can_collect_data("u1", "analytics")


@pytest.mark.asyncio
class TestDataExport:
    async def test_request_export(self, pm):
        request = await pm.request_data_export("u1", format="json")
        assert request.user_id == "u1"
        assert request.status == "pending"

    async def test_complete_export(self, pm):
        request = await pm.request_data_export("u1")
        result = await pm.complete_export(request.id, "https://download.url")
        assert result.status == "completed"


@pytest.mark.asyncio
class TestAccountDeletion:
    async def test_request_deletion(self, pm):
        request = await pm.request_account_deletion("u1", "no longer needed")
        assert request.user_id == "u1"
        assert request.grace_period_days == 30

    async def test_cancel_deletion(self, pm):
        await pm.request_account_deletion("u1")
        result = await pm.cancel_account_deletion("u1")
        assert result is True


@pytest.mark.asyncio
class TestConsent:
    async def test_grant_consent(self, cm):
        record = await cm.grant_consent("u1", ConsentType.TERMS_OF_SERVICE)
        assert record.granted is True

    async def test_check_consent(self, cm):
        await cm.grant_consent("u1", ConsentType.PRIVACY_POLICY)
        assert await cm.has_consent("u1", ConsentType.PRIVACY_POLICY)
        assert not await cm.has_consent("u1", ConsentType.MARKETING_EMAILS)

    async def test_revoke_consent(self, cm):
        await cm.grant_consent("u1", ConsentType.ANALYTICS)
        result = await cm.revoke_consent("u1", ConsentType.ANALYTICS)
        assert result is True
        assert not await cm.has_consent("u1", ConsentType.ANALYTICS)

    async def test_bulk_consents(self, cm):
        records = await cm.grant_bulk_consents("u1", [
            ConsentType.TERMS_OF_SERVICE,
            ConsentType.PRIVACY_POLICY,
            ConsentType.DATA_COLLECTION,
        ])
        assert len(records) == 3

    async def test_required_consents(self, cm):
        result = await cm.check_required_consents("u1")
        assert result["terms_of_service"] is False
        await cm.grant_consent("u1", ConsentType.TERMS_OF_SERVICE)
        result = await cm.check_required_consents("u1")
        assert result["terms_of_service"] is True
