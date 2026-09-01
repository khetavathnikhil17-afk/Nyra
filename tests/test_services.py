"""Tests for user, profile, chat, session, notification, settings, analytics, audit services."""

import io
import pytest
from datetime import datetime, timezone

from database.models import (
    UserModel,
)
from services.user_service import UserService
from services.profile_service import ProfileService
from services.chat_service import ChatService
from services.session_service import SessionService
from services.file_service import FileService
from services.notification_service import NotificationService
from services.settings_service import SettingsService
from services.feature_flags import FeatureFlagService
from services.analytics_service import AnalyticsService
from services.audit_service import AuditService


# ===========================================================
# Fixtures
# ===========================================================


@pytest.fixture
async def user_service(db):
    return UserService(db)


@pytest.fixture
async def profile_service(db):
    return ProfileService(db)


@pytest.fixture
async def chat_service(db):
    return ChatService(db)


@pytest.fixture
async def session_service(db):
    return SessionService(db)


@pytest.fixture
async def file_service(db, tmp_path):
    return FileService(db, storage_root=str(tmp_path / "files"), temp_root=str(tmp_path / "temp"))


@pytest.fixture
async def notification_service(db):
    return NotificationService(db)


@pytest.fixture
async def settings_service(db):
    return SettingsService(db)


@pytest.fixture
async def feature_flag_service(db):
    svc = FeatureFlagService(db)
    await svc.initialize()
    return svc


@pytest.fixture
async def analytics_service(db):
    return AnalyticsService(db)


@pytest.fixture
async def audit_service(db):
    return AuditService(db)


# ===========================================================
# UserService Tests
# ===========================================================


@pytest.mark.asyncio
async def test_user_crud(user_service, db):
    user = UserModel(
        username="testuser",
        email="test@example.com",
        hashed_password="hashed",
    )
    db.add(user)
    await db.flush()

    found = await user_service.get_user(user.id)
    assert found is not None
    assert found.username == "testuser"

    by_email = await user_service.get_user_by_email("test@example.com")
    assert by_email is not None

    by_name = await user_service.get_user_by_username("testuser")
    assert by_name is not None


@pytest.mark.asyncio
async def test_user_update(user_service, db):
    user = UserModel(
        username="upduser",
        email="upd@example.com",
        hashed_password="hashed",
    )
    db.add(user)
    await db.flush()

    updated = await user_service.update_user(
        user.id, username="newname",
    )
    assert updated is not None
    assert updated.username == "newname"


@pytest.mark.asyncio
async def test_user_soft_delete(user_service, db):
    user = UserModel(
        username="deluser",
        email="del@example.com",
        hashed_password="hashed",
    )
    db.add(user)
    await db.flush()

    result = await user_service.delete_user(user.id)
    assert result is True

    found = await user_service.get_user(user.id)
    assert found.is_active is False


@pytest.mark.asyncio
async def test_user_list(user_service, db):
    for i in range(3):
        db.add(UserModel(
            username=f"listuser{i}",
            email=f"list{i}@example.com",
            hashed_password="h",
        ))
    await db.flush()

    users = await user_service.list_users(limit=10)
    assert len(users) >= 3


@pytest.mark.asyncio
async def test_user_count(user_service, db):
    count_before = await user_service.count_users()
    db.add(UserModel(
        username="cntuser",
        email="cnt@example.com",
        hashed_password="h",
    ))
    await db.flush()
    count_after = await user_service.count_users()
    assert count_after == count_before + 1


@pytest.mark.asyncio
async def test_user_search(user_service, db):
    db.add(UserModel(
        username="searchable_user",
        email="searchable@example.com",
        hashed_password="h",
    ))
    await db.flush()

    results = await user_service.search_users("searchable")
    assert len(results) >= 1


@pytest.mark.asyncio
async def test_user_export(user_service, db):
    user = UserModel(
        username="exportuser",
        email="export@example.com",
        hashed_password="hashed",
    )
    db.add(user)
    await db.flush()

    export = await user_service.export_user_data(user.id)
    assert export is not None
    assert export["user"]["username"] == "exportuser"
    assert "conversations" in export
    assert "files" in export


# ===========================================================
# ProfileService Tests
# ===========================================================


@pytest.mark.asyncio
async def test_profile_create(profile_service, db):
    user = UserModel(
        username="profuser",
        email="prof@example.com",
        hashed_password="h",
    )
    db.add(user)
    await db.flush()

    profile = await profile_service.create_profile(
        user.id, display_name="Test User",
    )
    assert profile.display_name == "Test User"


@pytest.mark.asyncio
async def test_profile_get_or_create(profile_service, db):
    user = UserModel(
        username="goruser",
        email="gor@example.com",
        hashed_password="h",
    )
    db.add(user)
    await db.flush()

    p1 = await profile_service.get_or_create_profile(user.id)
    p2 = await profile_service.get_or_create_profile(user.id)
    assert p1.id == p2.id


@pytest.mark.asyncio
async def test_profile_update(profile_service, db):
    user = UserModel(
        username="upfuser",
        email="upf@example.com",
        hashed_password="h",
    )
    db.add(user)
    await db.flush()

    await profile_service.create_profile(user.id)
    updated = await profile_service.update_profile(
        user.id, bio="Hello world",
    )
    assert updated.bio == "Hello world"


@pytest.mark.asyncio
async def test_profile_preferences(profile_service, db):
    user = UserModel(
        username="prefuser",
        email="pref@example.com",
        hashed_password="h",
    )
    db.add(user)
    await db.flush()

    await profile_service.update_preferences(
        user.id, {"theme": "dark", "lang": "en"},
    )
    prefs = await profile_service.get_preferences(user.id)
    assert prefs["theme"] == "dark"


@pytest.mark.asyncio
async def test_public_profile(profile_service, db):
    user = UserModel(
        username="pubuser",
        email="pub@example.com",
        hashed_password="h",
    )
    db.add(user)
    await db.flush()

    await profile_service.create_profile(
        user.id, display_name="Public", bio="Bio",
    )
    pub = await profile_service.get_public_profile(user.id)
    assert pub["display_name"] == "Public"


# ===========================================================
# ChatService Tests
# ===========================================================


@pytest.mark.asyncio
async def test_conversation_crud(chat_service, db):
    user = UserModel(
        username="chatuser",
        email="chat@example.com",
        hashed_password="h",
    )
    db.add(user)
    await db.flush()

    conv = await chat_service.create_conversation(
        user.id, title="Test Chat",
    )
    assert conv.title == "Test Chat"

    found = await chat_service.get_conversation(conv.id)
    assert found is not None

    updated = await chat_service.update_conversation(
        conv.id, title="Updated",
    )
    assert updated.title == "Updated"


@pytest.mark.asyncio
async def test_conversation_pin(chat_service, db):
    user = UserModel(
        username="pinuser",
        email="pin@example.com",
        hashed_password="h",
    )
    db.add(user)
    await db.flush()

    conv = await chat_service.create_conversation(user.id)
    pinned = await chat_service.pin_conversation(conv.id, pinned=True)
    assert pinned.is_pinned is True


@pytest.mark.asyncio
async def test_conversation_archive(chat_service, db):
    user = UserModel(
        username="arcuser",
        email="arc@example.com",
        hashed_password="h",
    )
    db.add(user)
    await db.flush()

    conv = await chat_service.create_conversation(user.id)
    archived = await chat_service.archive_conversation(conv.id)
    assert archived.is_archived is True

    convs = await chat_service.list_conversations(user.id)
    assert len(convs) == 0


@pytest.mark.asyncio
async def test_messages(chat_service, db):
    user = UserModel(
        username="msguser",
        email="msg@example.com",
        hashed_password="h",
    )
    db.add(user)
    await db.flush()

    conv = await chat_service.create_conversation(user.id)
    msg = await chat_service.add_message(
        conv.id, role="user", content="Hello",
    )
    assert msg.content == "Hello"

    messages = await chat_service.get_messages(conv.id)
    assert len(messages) == 1


@pytest.mark.asyncio
async def test_message_search(chat_service, db):
    user = UserModel(
        username="srchuser",
        email="srch@example.com",
        hashed_password="h",
    )
    db.add(user)
    await db.flush()

    conv = await chat_service.create_conversation(user.id)
    await chat_service.add_message(
        conv.id, role="user", content="unique_searchable_phrase",
    )

    results = await chat_service.search_messages(user.id, "unique_searchable")
    assert len(results) >= 1


@pytest.mark.asyncio
async def test_export_conversation(chat_service, db):
    user = UserModel(
        username="expcuser",
        email="expc@example.com",
        hashed_password="h",
    )
    db.add(user)
    await db.flush()

    conv = await chat_service.create_conversation(user.id)
    await chat_service.add_message(conv.id, role="user", content="Hi")

    export = await chat_service.export_conversation(conv.id)
    assert export is not None
    assert len(export["messages"]) == 1


# ===========================================================
# SessionService Tests
# ===========================================================


@pytest.mark.asyncio
async def test_session_create_and_get(session_service, db):
    user = UserModel(
        username="sessuser",
        email="sess@example.com",
        hashed_password="h",
    )
    db.add(user)
    await db.flush()

    session = await session_service.create_session(
        user.id, "test-token-123",
        ip_address="127.0.0.1",
    )
    assert session.is_active is True

    found = await session_service.get_session_by_token("test-token-123")
    assert found is not None


@pytest.mark.asyncio
async def test_session_revoke(session_service, db):
    user = UserModel(
        username="revuser",
        email="rev@example.com",
        hashed_password="h",
    )
    db.add(user)
    await db.flush()

    session = await session_service.create_session(user.id, "token-rev")
    result = await session_service.revoke_session(session.id)
    assert result is True

    found = await session_service.get_session(session.id)
    assert found.is_active is False


@pytest.mark.asyncio
async def test_revoke_all_sessions(session_service, db):
    user = UserModel(
        username="revall",
        email="revall@example.com",
        hashed_password="h",
    )
    db.add(user)
    await db.flush()

    await session_service.create_session(user.id, "t1")
    await session_service.create_session(user.id, "t2")
    count = await session_service.revoke_all_user_sessions(user.id)
    assert count == 2


# ===========================================================
# FileService Tests
# ===========================================================


@pytest.mark.asyncio
async def test_file_upload(file_service, db):
    user = UserModel(
        username="fileuser",
        email="file@example.com",
        hashed_password="h",
    )
    db.add(user)
    await db.flush()

    data = io.BytesIO(b"test file content")
    file_record = await file_service.upload(
        user.id,
        "test.txt",
        "text/plain",
        data,
    )
    assert file_record.original_filename == "test.txt"
    assert file_record.file_size > 0


@pytest.mark.asyncio
async def test_file_read(file_service, db):
    user = UserModel(
        username="fread",
        email="fread@example.com",
        hashed_password="h",
    )
    db.add(user)
    await db.flush()

    data = io.BytesIO(b"readable content")
    record = await file_service.upload(user.id, "read.txt", "text/plain", data)
    content = await file_service.read_file(record.id)
    assert content == b"readable content"


@pytest.mark.asyncio
async def test_file_delete(file_service, db):
    user = UserModel(
        username="fdel",
        email="fdel@example.com",
        hashed_password="h",
    )
    db.add(user)
    await db.flush()

    data = io.BytesIO(b"delete me")
    record = await file_service.upload(user.id, "del.txt", "text/plain", data)
    result = await file_service.delete_file(record.id)
    assert result is True


@pytest.mark.asyncio
async def test_file_invalid_type(file_service, db):
    user = UserModel(
        username="finv",
        email="finv@example.com",
        hashed_password="h",
    )
    db.add(user)
    await db.flush()

    data = io.BytesIO(b"bad")
    with pytest.raises(ValueError, match="Unsupported"):
        await file_service.upload(user.id, "bad.exe", "application/x-msdownload", data)


# ===========================================================
# NotificationService Tests
# ===========================================================


@pytest.mark.asyncio
async def test_notification_crud(notification_service, db):
    user = UserModel(
        username="notifuser",
        email="notif@example.com",
        hashed_password="h",
    )
    db.add(user)
    await db.flush()

    notif = await notification_service.create_notification(
        user.id,
        type="in_app",
        title="Test",
        body="Hello",
    )
    assert notif.title == "Test"

    unread = await notification_service.count_unread(user.id)
    assert unread == 1

    await notification_service.mark_read(notif.id)
    unread = await notification_service.count_unread(user.id)
    assert unread == 0


@pytest.mark.asyncio
async def test_mark_all_read(notification_service, db):
    user = UserModel(
        username="mread",
        email="mread@example.com",
        hashed_password="h",
    )
    db.add(user)
    await db.flush()

    await notification_service.create_notification(
        user.id, type="in_app", title="A", body="a",
    )
    await notification_service.create_notification(
        user.id, type="in_app", title="B", body="b",
    )
    count = await notification_service.mark_all_read(user.id)
    assert count == 2


# ===========================================================
# SettingsService Tests
# ===========================================================


@pytest.mark.asyncio
async def test_settings_get_or_create(settings_service, db):
    user = UserModel(
        username="setuser",
        email="set@example.com",
        hashed_password="h",
    )
    db.add(user)
    await db.flush()

    settings = await settings_service.get_settings(user.id)
    assert settings.theme == "dark"


@pytest.mark.asyncio
async def test_settings_update(settings_service, db):
    user = UserModel(
        username="supd",
        email="supd@example.com",
        hashed_password="h",
    )
    db.add(user)
    await db.flush()

    await settings_service.update_settings(
        user.id, {"theme": "light", "voice_enabled": False},
    )
    settings = await settings_service.get_settings(user.id)
    assert settings.theme == "light"
    assert settings.voice_enabled is False


@pytest.mark.asyncio
async def test_settings_reset(settings_service, db):
    user = UserModel(
        username="sreset",
        email="sreset@example.com",
        hashed_password="h",
    )
    db.add(user)
    await db.flush()

    await settings_service.update_settings(user.id, {"theme": "light"})
    await settings_service.reset_settings(user.id)
    settings = await settings_service.get_settings(user.id)
    assert settings.theme == "dark"


@pytest.mark.asyncio
async def test_voice_settings(settings_service, db):
    user = UserModel(
        username="voice",
        email="voice@example.com",
        hashed_password="h",
    )
    db.add(user)
    await db.flush()

    voice = await settings_service.get_voice_settings(user.id)
    assert "voice_enabled" in voice
    assert "voice_speed" in voice


# ===========================================================
# FeatureFlagService Tests
# ===========================================================


@pytest.mark.asyncio
async def test_feature_flag_create_and_check(feature_flag_service, db):
    await feature_flag_service.create_flag(
        key="test_feature",
        name="Test Feature",
        is_enabled=True,
    )
    assert await feature_flag_service.is_enabled("test_feature")
    assert not await feature_flag_service.is_enabled("nonexistent")


@pytest.mark.asyncio
async def test_feature_flag_rollout(feature_flag_service, db):
    await feature_flag_service.create_flag(
        key="partial_rollout",
        name="Partial",
        is_enabled=True,
        rollout_percentage=0,
    )
    # With 0% rollout, no user should see it
    assert not await feature_flag_service.is_enabled(
        "partial_rollout", user_id="user1",
    )


@pytest.mark.asyncio
async def test_feature_flag_deny_list(feature_flag_service, db):
    await feature_flag_service.create_flag(
        key="denied_feature",
        name="Denied",
        is_enabled=True,
        denied_user_ids=["bad_user"],
    )
    assert not await feature_flag_service.is_enabled(
        "denied_feature", user_id="bad_user",
    )
    assert await feature_flag_service.is_enabled(
        "denied_feature", user_id="good_user",
    )


@pytest.mark.asyncio
async def test_feature_flag_update(feature_flag_service, db):
    await feature_flag_service.create_flag(
        key="updatable", name="Updatable", is_enabled=False,
    )
    await feature_flag_service.update_flag("updatable", is_enabled=True)
    assert await feature_flag_service.is_enabled("updatable")


@pytest.mark.asyncio
async def test_feature_flag_list(feature_flag_service, db):
    await feature_flag_service.create_flag(
        key="flag_a", name="A", is_enabled=True,
    )
    flags = await feature_flag_service.list_flags()
    assert len(flags) >= 1


# ===========================================================
# AnalyticsService Tests
# ===========================================================


@pytest.mark.asyncio
async def test_analytics_track_and_query(analytics_service, db):
    user = UserModel(
        username="anuser",
        email="an@example.com",
        hashed_password="h",
    )
    db.add(user)
    await db.flush()

    await analytics_service.track_event(
        user_id=user.id,
        event_type="interaction",
        event_name="message_sent",
    )

    events = await analytics_service.get_user_events(user.id)
    assert len(events) == 1


@pytest.mark.asyncio
async def test_analytics_event_counts(analytics_service, db):
    user = UserModel(
        username="ancnt",
        email="ancnt@example.com",
        hashed_password="h",
    )
    db.add(user)
    await db.flush()

    for _ in range(3):
        await analytics_service.track_event(
            user_id=user.id,
            event_type="test",
            event_name="counted_event",
        )

    counts = await analytics_service.get_event_counts(event_type="test")
    assert any(c["name"] == "counted_event" for c in counts)


@pytest.mark.asyncio
async def test_analytics_user_engagement(analytics_service, db):
    user = UserModel(
        username="aneng",
        email="aneng@example.com",
        hashed_password="h",
    )
    db.add(user)
    await db.flush()

    await analytics_service.track_event(
        user_id=user.id,
        event_type="engagement",
        event_name="session_start",
    )

    engagement = await analytics_service.get_user_engagement(user.id)
    assert engagement["total_events"] >= 1


@pytest.mark.asyncio
async def test_analytics_platform_stats(analytics_service, db):
    stats = await analytics_service.get_platform_stats()
    assert "total_events" in stats


# ===========================================================
# AuditService Tests
# ===========================================================


@pytest.mark.asyncio
async def test_audit_log_and_query(audit_service, db):
    entry = await audit_service.log(
        action="user.login",
        resource_type="auth",
        ip_address="127.0.0.1",
    )
    assert entry.action == "user.login"

    logs = await audit_service.get_logs(action="user.login")
    assert len(logs) >= 1


@pytest.mark.asyncio
async def test_audit_user_activity(audit_service, db):
    user = UserModel(
        username="auduser",
        email="aud@example.com",
        hashed_password="h",
    )
    db.add(user)
    await db.flush()

    await audit_service.log(
        user_id=user.id,
        action="profile.update",
        resource_type="profile",
    )

    activity = await audit_service.get_user_activity(user.id)
    assert len(activity) >= 1


@pytest.mark.asyncio
async def test_audit_security_events(audit_service, db):
    await audit_service.log(
        action="user.login",
        resource_type="auth",
    )
    await audit_service.log(
        action="message.send",
        resource_type="chat",
    )

    security = await audit_service.get_security_events(days=1)
    assert len(security) >= 1
    assert all(e.action.startswith("user.") for e in security)
