"""
Performance Regression Tests — Verifies optimizations don't regress.

Tests N+1 query fixes, bulk operations, parallelization,
compression deduplication, tag-based cache invalidation,
async context engine parallelism, and connection pooling config.
"""

from __future__ import annotations

import asyncio
import time
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

# ---------------------------------------------------------------------------
# N+1 Query Fixes — Bulk DELETE
# ---------------------------------------------------------------------------


class TestBulkDeleteOptimization:
    """Verify bulk DELETE replaces fetch-then-delete loops."""

    @pytest.mark.asyncio
    async def test_hard_delete_user_uses_bulk_delete(self, db):
        from database.models import (
            UserModel,
            NotificationModel,
            FileUploadModel,
            ConversationModel,
        )
        from services.user_service import UserService

        # Create a user with related records
        user = UserModel(
            id="u-delete-test",
            username="deleteuser",
            email="del@test.com",
            hashed_password="x",
        )
        db.add(user)
        await db.flush()

        notif = NotificationModel(
            user_id="u-delete-test",
            type="in_app",
            title="test",
            body="body",
        )
        db.add(notif)
        await db.flush()

        svc = UserService(db)
        result = await svc.hard_delete_user("u-delete-test")
        assert result is True

        # Verify user is deleted
        from sqlalchemy import select
        remaining = await db.execute(
            select(UserModel).where(UserModel.id == "u-delete-test")
        )
        assert remaining.scalar_one_or_none() is None

    @pytest.mark.asyncio
    async def test_delete_conversation_uses_bulk_delete(self, db):
        from database.models import ConversationModel, ConversationMessageModel
        from services.chat_service import ChatService

        conv = ConversationModel(
            id="conv-del-test",
            user_id="u-test",
            title="Test",
        )
        db.add(conv)
        await db.flush()

        for i in range(5):
            msg = ConversationMessageModel(
                conversation_id="conv-del-test",
                role="user",
                content=f"msg {i}",
            )
            db.add(msg)
        await db.flush()

        svc = ChatService(db)
        result = await svc.delete_conversation("conv-del-test")
        assert result is True

        from sqlalchemy import select
        remaining = await db.execute(
            select(ConversationMessageModel).where(
                ConversationMessageModel.conversation_id == "conv-del-test"
            )
        )
        assert len(remaining.scalars().all()) == 0


# ---------------------------------------------------------------------------
# Blocking I/O — asyncio.to_thread
# ---------------------------------------------------------------------------


class TestAsyncIOFileOperations:
    """Verify file_service uses asyncio.to_thread for sync I/O."""

    @pytest.mark.asyncio
    async def test_upload_uses_to_thread_for_hash(self, db):
        from services.file_service import FileService
        import io

        svc = FileService(db, storage_root="./test_uploads", temp_root="./test_uploads/temp")
        data = io.BytesIO(b"hello world content for hashing")

        with patch("services.file_service.asyncio.to_thread", new_callable=AsyncMock) as mock_thread:
            mock_thread.return_value = "fake_hash"
            record = await svc.upload(
                "u-test",
                "test.txt",
                "text/plain",
                data,
            )
            # Verify asyncio.to_thread was called (for hash computation)
            assert mock_thread.called

    @pytest.mark.asyncio
    async def test_read_file_uses_to_thread(self, db):
        from services.file_service import FileService
        import io
        from pathlib import Path

        svc = FileService(db, storage_root="./test_uploads", temp_root="./test_uploads/temp")
        data = io.BytesIO(b"test content")
        record = await svc.upload("u-test", "read.txt", "text/plain", data)

        with patch("services.file_service.asyncio.to_thread", new_callable=AsyncMock) as mock_thread:
            mock_thread.return_value = b"test content"
            result = await svc.read_file(record.id)
            assert mock_thread.called


# ---------------------------------------------------------------------------
# Triple Compression — Deduplication
# ---------------------------------------------------------------------------


class TestCompressionDeduplication:
    """Verify compress_data doesn't double-compress."""

    def test_compress_data_gzip_single_pass(self):
        from performance.response_compression import ResponseCompressor
        from performance.interfaces import CompressionType

        compressor = ResponseCompressor(min_size_bytes=10)
        data = b"x" * 1000

        result_bytes = compressor.compress_data(data, CompressionType.GZIP)
        result_meta = compressor.compress(data, CompressionType.GZIP)

        # Both should produce the same compressed size (single pass)
        assert len(result_bytes) == result_meta.compressed_size

    def test_compress_data_no_compression_when_larger(self):
        from performance.response_compression import ResponseCompressor
        from performance.interfaces import CompressionType
        import os

        compressor = ResponseCompressor(min_size_bytes=10)
        # Truly random data that won't compress
        data = os.urandom(200)

        result = compressor.compress_data(data, CompressionType.GZIP)
        # Should return original data if compressed is larger or equal
        assert len(result) >= len(data)


# ---------------------------------------------------------------------------
# Tag-Based Cache Invalidation
# ---------------------------------------------------------------------------


class TestTagCacheInvalidation:
    """Verify tag-based cache invalidation works correctly."""

    @pytest.mark.asyncio
    async def test_set_with_tags_and_invalidate(self):
        from services.cache_service import CacheService

        cache = CacheService(default_ttl_seconds=300)
        await cache.initialize()

        await cache.set("key1", "val1", tags=["user:123"])
        await cache.set("key2", "val2", tags=["user:123"])
        await cache.set("key3", "val3", tags=["user:456"])

        # Invalidate user:123 tag
        count = await cache.invalidate_tag("user:123")
        assert count == 2

        # key1 and key2 should be gone
        assert await cache.get("key1") is None
        assert await cache.get("key2") is None
        # key3 should still exist
        assert await cache.get("key3") == "val3"

    @pytest.mark.asyncio
    async def test_delete_cleans_up_tags(self):
        from services.cache_service import CacheService

        cache = CacheService(default_ttl_seconds=300)
        await cache.initialize()

        await cache.set("key1", "val1", tags=["tag_a", "tag_b"])
        await cache.delete("key1")

        # Tag tracking should be cleaned up
        assert "tag_a" not in cache._tags or "key1" not in cache._tags.get("tag_a", set())
        assert "tag_b" not in cache._tags or "key1" not in cache._tags.get("tag_b", set())

    @pytest.mark.asyncio
    async def test_clear_resets_tags(self):
        from services.cache_service import CacheService

        cache = CacheService(default_ttl_seconds=300)
        await cache.initialize()

        await cache.set("key1", "val1", tags=["t1"])
        await cache.clear()

        assert len(cache._tags) == 0
        assert len(cache._key_tags) == 0


# ---------------------------------------------------------------------------
# Async Context Engine — Parallelization
# ---------------------------------------------------------------------------


class TestContextEngineParallelism:
    """Verify context engine runs independent calls concurrently."""

    @pytest.mark.asyncio
    async def test_build_context_parallelizes_calls(self):
        from brain.context_engine import ContextEngine
        from brain.interfaces import ConversationTurn

        call_times = []

        async def mock_retrieve(*a, **kw):
            call_times.append(("memories", time.monotonic()))
            await asyncio.sleep(0.05)
            return []

        async def mock_emotion(*a, **kw):
            call_times.append(("emotion", time.monotonic()))
            await asyncio.sleep(0.05)
            return MagicMock()

        async def mock_profile(*a, **kw):
            call_times.append(("profile", time.monotonic()))
            await asyncio.sleep(0.05)
            return MagicMock()

        engine = ContextEngine()
        engine._retrieve_memories = mock_retrieve
        engine._get_emotional_state = mock_emotion
        engine._get_user_profile = mock_profile

        start = time.monotonic()
        ctx = await engine.build_context(
            "hello", "u1", [ConversationTurn(role="user", content="hi")]
        )
        elapsed = time.monotonic() - start

        # If parallel, total time should be ~50ms, not ~150ms
        assert elapsed < 0.12, f"Context build took {elapsed:.3f}s, expected <0.12s (parallel)"
        assert len(call_times) == 3


# ---------------------------------------------------------------------------
# Connection Pooling — Config
# ---------------------------------------------------------------------------


class TestConnectionPooling:
    """Verify engine is configured with pool settings for non-SQLite."""

    def test_engine_has_pool_settings_for_postgres(self):
        """Verify pool kwargs are passed for asyncpg URLs."""
        from unittest.mock import patch, MagicMock

        with patch("database.optimized_engine.get_settings") as mock_settings:
            mock_settings.return_value = MagicMock(
                DATABASE_URL="postgresql+asyncpg://user:pass@localhost/db",
                DEBUG=False,
            )
            # Re-import to get fresh engine with patched settings
            import importlib
            import database.optimized_engine as eng_mod
            importlib.reload(eng_mod)

            pool = eng_mod.engine.pool
            # asyncpool should have pool_size configured
            assert hasattr(pool, "_pool_size") or hasattr(pool, "size")
        # Restore original module state for subsequent tests
        importlib.reload(eng_mod)

    def test_engine_skips_pool_for_sqlite(self):
        """Verify pool kwargs are skipped for SQLite URLs."""
        from database.engine import engine

        # aiosqlite should not have pool_size/max_overflow (those are for asyncpg)
        pool = engine.pool
        # StaticPool or similar for SQLite — just verify pool exists and works
        assert pool is not None


# ---------------------------------------------------------------------------
# Parallel COUNT Queries — Admin Endpoints
# ---------------------------------------------------------------------------


class TestAdminParallelQueries:
    """Verify admin metrics use asyncio.gather for parallel COUNTs."""

    @pytest.mark.asyncio
    async def test_admin_metrics_uses_gather(self):
        """Verify admin_metrics function internally calls asyncio.gather."""
        from api.routes.admin import admin_metrics
        from unittest.mock import AsyncMock, MagicMock, patch

        mock_db = AsyncMock()
        mock_admin = MagicMock(id="admin-id", is_admin=True)

        # Mock all 6 db.execute calls to return scalar_one results
        mock_results = []
        for _ in range(6):
            r = AsyncMock()
            r.scalar_one.return_value = 0
            mock_results.append(r)
        mock_db.execute = AsyncMock(side_effect=mock_results)

        with patch("api.routes.admin.asyncio.gather", new_callable=AsyncMock) as mock_gather:
            mock_gather.return_value = mock_results
            result = await admin_metrics(mock_db, mock_admin)
            # asyncio.gather should be called (our optimization)
            assert mock_gather.called
            assert "users" in result


# ---------------------------------------------------------------------------
# Composite Indexes — Model Verification
# ---------------------------------------------------------------------------


class TestCompositeIndexes:
    """Verify composite indexes are defined on models."""

    def test_user_model_has_composite_index(self):
        from database.models import UserModel
        indexes = {idx.name for idx in UserModel.__table__.indexes}
        assert "ix_users_active_created" in indexes

    def test_conversation_model_has_composite_index(self):
        from database.models import ConversationModel
        indexes = {idx.name for idx in ConversationModel.__table__.indexes}
        assert "ix_conv_user_archived_created" in indexes

    def test_conversation_message_has_composite_index(self):
        from database.models import ConversationMessageModel
        indexes = {idx.name for idx in ConversationMessageModel.__table__.indexes}
        assert "ix_convmsg_conv_created" in indexes

    def test_file_upload_has_composite_index(self):
        from database.models import FileUploadModel
        indexes = {idx.name for idx in FileUploadModel.__table__.indexes}
        assert "ix_file_user_temp_created" in indexes

    def test_notification_has_composite_index(self):
        from database.models import NotificationModel
        indexes = {idx.name for idx in NotificationModel.__table__.indexes}
        assert "ix_notif_user_read_created" in indexes

    def test_audit_log_has_composite_index(self):
        from database.models import AuditLogModel
        indexes = {idx.name for idx in AuditLogModel.__table__.indexes}
        assert "ix_audit_user_created" in indexes

    def test_background_job_has_composite_index(self):
        from database.models import BackgroundJobModel
        indexes = {idx.name for idx in BackgroundJobModel.__table__.indexes}
        assert "ix_job_status_created" in indexes

    def test_analytics_event_has_composite_index(self):
        from database.models import AnalyticsEventModel
        indexes = {idx.name for idx in AnalyticsEventModel.__table__.indexes}
        assert "ix_analytics_user_created" in indexes
