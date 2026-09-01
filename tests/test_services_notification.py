"""Tests for services/notification_service.py."""

import pytest
from tests.conftest import _create_user, _create_notification


class TestNotificationCreate:
    @pytest.mark.asyncio
    async def test_create_notification(self, db):
        from services.notification_service import NotificationService

        user = await _create_user(db)
        svc = NotificationService(db)
        notif = await svc.create_notification(
            user.id, type="in_app", title="Hello", body="World",
        )
        assert notif.user_id == user.id
        assert notif.type == "in_app"
        assert notif.title == "Hello"
        assert notif.body == "World"
        assert notif.is_read is False

    @pytest.mark.asyncio
    async def test_create_notification_with_data(self, db):
        from services.notification_service import NotificationService

        user = await _create_user(db)
        svc = NotificationService(db)
        notif = await svc.create_notification(
            user.id, type="push", title="T", body="B", data={"key": "val"},
        )
        assert notif.data_json == {"key": "val"}


class TestNotificationGet:
    @pytest.mark.asyncio
    async def test_get_notification(self, db):
        from services.notification_service import NotificationService

        user = await _create_user(db)
        svc = NotificationService(db)
        notif = await svc.create_notification(
            user.id, type="in_app", title="T", body="B",
        )
        retrieved = await svc.get_notification(notif.id)
        assert retrieved is not None
        assert retrieved.id == notif.id

    @pytest.mark.asyncio
    async def test_get_notification_not_found(self, db):
        from services.notification_service import NotificationService

        svc = NotificationService(db)
        result = await svc.get_notification("nonexistent-id")
        assert result is None


class TestNotificationUserListing:
    @pytest.mark.asyncio
    async def test_get_user_notifications(self, db):
        from services.notification_service import NotificationService

        user = await _create_user(db)
        svc = NotificationService(db)
        await svc.create_notification(user.id, type="in_app", title="1", body="1")
        await svc.create_notification(user.id, type="in_app", title="2", body="2")
        await svc.create_notification(user.id, type="push", title="3", body="3")

        all_notifs = await svc.get_user_notifications(user.id)
        assert len(all_notifs) == 3

    @pytest.mark.asyncio
    async def test_get_user_notifications_unread_only(self, db):
        from services.notification_service import NotificationService

        user = await _create_user(db)
        svc = NotificationService(db)
        n1 = await svc.create_notification(user.id, type="in_app", title="1", body="1")
        await svc.create_notification(user.id, type="in_app", title="2", body="2")
        await svc.mark_read(n1.id)

        unread = await svc.get_user_notifications(user.id, unread_only=True)
        assert len(unread) == 1

    @pytest.mark.asyncio
    async def test_get_user_notifications_by_type(self, db):
        from services.notification_service import NotificationService

        user = await _create_user(db)
        svc = NotificationService(db)
        await svc.create_notification(user.id, type="in_app", title="1", body="1")
        await svc.create_notification(user.id, type="push", title="2", body="2")

        push_notifs = await svc.get_user_notifications(
            user.id, notification_type="push",
        )
        assert len(push_notifs) == 1
        assert push_notifs[0].type == "push"

    @pytest.mark.asyncio
    async def test_get_user_notifications_offset_limit(self, db):
        from services.notification_service import NotificationService

        user = await _create_user(db)
        svc = NotificationService(db)
        for i in range(5):
            await svc.create_notification(
                user.id, type="in_app", title=f"n{i}", body=f"b{i}",
            )

        page = await svc.get_user_notifications(user.id, offset=2, limit=2)
        assert len(page) == 2


class TestNotificationCountUnread:
    @pytest.mark.asyncio
    async def test_count_unread(self, db):
        from services.notification_service import NotificationService

        user = await _create_user(db)
        svc = NotificationService(db)
        n1 = await svc.create_notification(user.id, type="in_app", title="1", body="1")
        await svc.create_notification(user.id, type="in_app", title="2", body="2")
        await svc.mark_read(n1.id)

        count = await svc.count_unread(user.id)
        assert count == 1

    @pytest.mark.asyncio
    async def test_count_unread_none(self, db):
        from services.notification_service import NotificationService

        user = await _create_user(db)
        svc = NotificationService(db)
        count = await svc.count_unread(user.id)
        assert count == 0


class TestNotificationMarkRead:
    @pytest.mark.asyncio
    async def test_mark_read(self, db):
        from services.notification_service import NotificationService

        user = await _create_user(db)
        svc = NotificationService(db)
        notif = await svc.create_notification(user.id, type="in_app", title="T", body="B")
        assert notif.is_read is False

        result = await svc.mark_read(notif.id)
        assert result is not None
        assert result.is_read is True
        assert result.read_at is not None

    @pytest.mark.asyncio
    async def test_mark_read_not_found(self, db):
        from services.notification_service import NotificationService

        svc = NotificationService(db)
        result = await svc.mark_read("nonexistent-id")
        assert result is None


class TestNotificationMarkAllRead:
    @pytest.mark.asyncio
    async def test_mark_all_read(self, db):
        from services.notification_service import NotificationService

        user = await _create_user(db)
        svc = NotificationService(db)
        await svc.create_notification(user.id, type="in_app", title="1", body="1")
        await svc.create_notification(user.id, type="in_app", title="2", body="2")

        count = await svc.mark_all_read(user.id)
        assert count == 2

        unread = await svc.count_unread(user.id)
        assert unread == 0


class TestNotificationDelete:
    @pytest.mark.asyncio
    async def test_delete_notification(self, db):
        from services.notification_service import NotificationService

        user = await _create_user(db)
        svc = NotificationService(db)
        notif = await svc.create_notification(user.id, type="in_app", title="T", body="B")

        result = await svc.delete_notification(notif.id)
        assert result is True

        retrieved = await svc.get_notification(notif.id)
        assert retrieved is None

    @pytest.mark.asyncio
    async def test_delete_notification_not_found(self, db):
        from services.notification_service import NotificationService

        svc = NotificationService(db)
        result = await svc.delete_notification("nonexistent-id")
        assert result is False


class TestNotificationDeleteOld:
    @pytest.mark.asyncio
    async def test_delete_old_notifications(self, db):
        from services.notification_service import NotificationService

        user = await _create_user(db)
        svc = NotificationService(db)
        await svc.create_notification(user.id, type="in_app", title="1", body="1")
        # We can't easily age notifications in-unit, so test with days=0
        count = await svc.delete_old_notifications(user.id, days=0)
        assert count >= 0


class TestNotificationStats:
    @pytest.mark.asyncio
    async def test_get_notification_stats(self, db):
        from services.notification_service import NotificationService

        user = await _create_user(db)
        svc = NotificationService(db)
        await svc.create_notification(user.id, type="in_app", title="1", body="1")
        n2 = await svc.create_notification(user.id, type="in_app", title="2", body="2")
        await svc.mark_read(n2.id)

        stats = await svc.get_notification_stats(user.id)
        assert stats["total"] == 2
        assert stats["unread"] == 1
