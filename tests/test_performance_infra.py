"""Tests for performance.connection_pool, database_optimizer, streaming, workers."""

import asyncio
import pytest
from performance.connection_pool import DatabaseConnectionPool
from performance.database_optimizer import DatabaseOptimizer, _normalize_query
from performance.streaming import SSEProducer, StreamingResponseBuilder, StreamingManager, SSEEvent, _format_sse
from performance.background_workers import AsyncTaskQueue, WorkerPool, BackgroundWorkerService, TaskInfo, TaskPriority, TaskState


class TestDatabaseOptimizer:
    def setup_method(self):
        self.optimizer = DatabaseOptimizer(slow_query_threshold_ms=100)

    def test_record_query(self):
        self.optimizer.record_query("SELECT * FROM users", 50)
        stats = self.optimizer.get_query_stats()
        assert stats["total_unique_queries"] == 1

    def test_slow_query_detection(self):
        self.optimizer.record_query("SELECT * FROM users", 200)
        slow = self.optimizer.get_slow_queries()
        assert len(slow) == 1
        assert slow[0].duration_ms == 200

    def test_normalize_query(self):
        q1 = "SELECT * FROM users WHERE id = 1"
        q2 = "SELECT * FROM users WHERE id = 2"
        assert _normalize_query(q1) == _normalize_query(q2)

    def test_reset_stats(self):
        self.optimizer.record_query("SELECT 1", 10)
        self.optimizer.reset_stats()
        stats = self.optimizer.get_query_stats()
        assert stats["total_unique_queries"] == 0

    def test_top_queries(self):
        for _ in range(5):
            self.optimizer.record_query("SELECT a", 10)
        self.optimizer.record_query("SELECT b", 50)
        stats = self.optimizer.get_query_stats()
        assert len(stats["top_by_count"]) >= 1


class TestStreamingManager:
    @pytest.mark.asyncio
    async def test_sse_subscribe(self):
        mgr = StreamingManager()
        cid, queue = await mgr.sse.subscribe()
        assert cid is not None
        assert await mgr.sse.get_active_clients() == 1

    @pytest.mark.asyncio
    async def test_sse_unsubscribe(self):
        mgr = StreamingManager()
        cid, _ = await mgr.sse.subscribe()
        await mgr.sse.unsubscribe(cid)
        assert await mgr.sse.get_active_clients() == 0

    @pytest.mark.asyncio
    async def test_sse_publish(self):
        mgr = StreamingManager()
        cid, queue = await mgr.sse.subscribe()
        await mgr.broadcast_json({"msg": "hello"})
        event = await asyncio.wait_for(queue.get(), timeout=1)
        assert event is not None

    @pytest.mark.asyncio
    async def test_broadcast(self):
        mgr = StreamingManager()
        cid, queue = await mgr.sse.subscribe()
        event = SSEEvent(event="test", data="payload")
        await mgr.broadcast(event)
        got = await asyncio.wait_for(queue.get(), timeout=1)
        assert got.data == "payload"

    @pytest.mark.asyncio
    async def test_shutdown(self):
        mgr = StreamingManager()
        cid, _ = await mgr.sse.subscribe()
        await mgr.shutdown()
        assert await mgr.sse.get_active_clients() == 0

    @pytest.mark.asyncio
    async def test_get_stats(self):
        mgr = StreamingManager()
        cid, _ = await mgr.sse.subscribe()
        stats = await mgr.get_stats()
        assert stats["active_sse_clients"] == 1


class TestFormatSSE:
    def test_basic(self):
        event = SSEEvent(event="msg", data="hello")
        result = _format_sse(event)
        assert "event: msg" in result
        assert "data: hello" in result

    def test_with_id(self):
        event = SSEEvent(data="d", id="123")
        result = _format_sse(event)
        assert "id: 123" in result

    def test_with_retry(self):
        event = SSEEvent(data="d", retry=5000)
        result = _format_sse(event)
        assert "retry: 5000" in result

    def test_multiline_data(self):
        event = SSEEvent(data="line1\nline2")
        result = _format_sse(event)
        assert "data: line1" in result
        assert "data: line2" in result


class TestStreamingResponseBuilder:
    @pytest.mark.asyncio
    async def test_sse_stream(self):
        queue = asyncio.Queue()
        queue.put_nowait(SSEEvent(data="hello"))
        queue.put_nowait(None)
        chunks = []
        async for chunk in StreamingResponseBuilder.sse_stream(queue):
            chunks.append(chunk)
        assert len(chunks) == 1
        assert "hello" in chunks[0]

    @pytest.mark.asyncio
    async def test_json_stream(self):
        async def gen():
            yield {"a": 1}
            yield {"b": 2}
        chunks = []
        async for chunk in StreamingResponseBuilder.json_stream(gen()):
            chunks.append(chunk)
        assert len(chunks) == 2


class TestAsyncTaskQueue:
    @pytest.mark.asyncio
    async def test_enqueue_dequeue(self):
        q = AsyncTaskQueue()
        task = TaskInfo(task_id="1", task_type="test", priority=TaskPriority.NORMAL)
        await q.enqueue(task)
        assert await q.get_queue_depth() == 1
        dequeued = await q.dequeue()
        assert dequeued is not None
        assert dequeued.task_id == "1"

    @pytest.mark.asyncio
    async def test_priority_ordering(self):
        q = AsyncTaskQueue()
        low = TaskInfo(task_id="low", task_type="test", priority=TaskPriority.LOW)
        high = TaskInfo(task_id="high", task_type="test", priority=TaskPriority.HIGH)
        await q.enqueue(low)
        await q.enqueue(high)
        first = await q.dequeue()
        assert first.task_id == "high"

    @pytest.mark.asyncio
    async def test_complete(self):
        q = AsyncTaskQueue()
        task = TaskInfo(task_id="1", task_type="test")
        await q.enqueue(task)
        await q.dequeue()
        await q.complete("1", result="done")
        t = q.get_task("1")
        assert t.state == TaskState.COMPLETED
        assert t.result == "done"

    @pytest.mark.asyncio
    async def test_fail(self):
        q = AsyncTaskQueue()
        task = TaskInfo(task_id="1", task_type="test", max_retries=0)
        await q.enqueue(task)
        await q.dequeue()
        await q.fail("1", "error")
        t = q.get_task("1")
        assert t.state == TaskState.FAILED

    @pytest.mark.asyncio
    async def test_retry(self):
        q = AsyncTaskQueue()
        task = TaskInfo(task_id="1", task_type="test", max_retries=2)
        await q.enqueue(task)
        await q.dequeue()
        await q.fail("1", "error")
        t = q.get_task("1")
        assert t.state == TaskState.RETRY
        assert t.retries == 1

    @pytest.mark.asyncio
    async def test_cancel(self):
        q = AsyncTaskQueue()
        task = TaskInfo(task_id="1", task_type="test")
        await q.enqueue(task)
        assert await q.cancel("1") is True
        t = q.get_task("1")
        assert t.state == TaskState.CANCELLED

    @pytest.mark.asyncio
    async def test_dead_letter(self):
        q = AsyncTaskQueue()
        task = TaskInfo(task_id="1", task_type="test", max_retries=0)
        await q.enqueue(task)
        await q.dequeue()
        await q.fail("1", "fatal")
        dl = q.get_dead_letter()
        assert len(dl) == 1


class TestWorkerPool:
    @pytest.mark.asyncio
    async def test_start_stop(self):
        q = AsyncTaskQueue()
        pool = WorkerPool(q, max_workers=2)
        await pool.start()
        assert len(pool.get_worker_infos()) == 2
        await pool.stop()

    @pytest.mark.asyncio
    async def test_scale(self):
        q = AsyncTaskQueue()
        pool = WorkerPool(q, max_workers=1)
        await pool.start()
        new_size = await pool.scale(3)
        assert new_size == 3
        await pool.stop()

    @pytest.mark.asyncio
    async def test_stats(self):
        q = AsyncTaskQueue()
        pool = WorkerPool(q, max_workers=2)
        stats = pool.get_stats()
        assert stats["total_workers"] == 0


class TestBackgroundWorkerService:
    @pytest.mark.asyncio
    async def test_submit_and_status(self):
        svc = BackgroundWorkerService(max_workers=0)
        task_id = await svc.submit("test", payload={"a": 1})
        state = await svc.get_task_status(task_id)
        assert state == TaskState.QUEUED

    def test_stats(self):
        svc = BackgroundWorkerService(max_workers=2)
        stats = svc.get_stats()
        assert stats["total_workers"] == 0
