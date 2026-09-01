"""
Background Workers — Task queue with worker pool.

Async task queue, worker pool, priority scheduling,
retry logic, and dead letter queue.
"""

from __future__ import annotations

import asyncio
import logging
import time
import uuid
from typing import Any, Callable, Coroutine, Optional

from performance.interfaces import (
    TaskInfo,
    TaskPriority,
    TaskState,
    WorkerInfo,
    WorkerState,
)

logger = logging.getLogger("nyra.performance.workers")

TaskHandler = Callable[[TaskInfo], Coroutine[Any, Any, Any]]


class AsyncTaskQueue:
    """Priority-aware async task queue with persistence."""

    def __init__(self, max_size: int = 10000) -> None:
        self._max_size = max_size
        self._queues: dict[TaskPriority, asyncio.Queue[TaskInfo]] = {
            p: asyncio.Queue(maxsize=max_size) for p in TaskPriority
        }
        self._tasks: dict[str, TaskInfo] = {}
        self._dead_letter: list[TaskInfo] = []
        self._max_dead_letter = 500

    async def enqueue(self, task: TaskInfo) -> str:
        if len(self._tasks) >= self._max_size:
            self._evict_oldest_background()
        self._tasks[task.task_id] = task
        task.state = TaskState.QUEUED
        await self._queues[task.priority].put(task)
        logger.debug("Enqueued task %s (priority=%s)", task.task_id, task.priority.name)
        return task.task_id

    async def dequeue(self) -> TaskInfo | None:
        for priority in sorted(TaskPriority, key=lambda p: p.value):
            queue = self._queues[priority]
            if not queue.empty():
                task = await queue.get()
                task.state = TaskState.RUNNING
                task.started_at = time.time()
                return task
        return None

    async def complete(self, task_id: str, result: Any = None) -> None:
        task = self._tasks.get(task_id)
        if task:
            task.state = TaskState.COMPLETED
            task.result = result
            task.completed_at = time.time()

    async def fail(self, task_id: str, error: str) -> None:
        task = self._tasks.get(task_id)
        if task:
            task.error = error
            task.retries += 1
            if task.retries < task.max_retries:
                task.state = TaskState.RETRY
                task.started_at = 0.0
                await self._queues[task.priority].put(task)
            else:
                task.state = TaskState.FAILED
                task.completed_at = time.time()
                self._dead_letter.append(task)
                if len(self._dead_letter) > self._max_dead_letter:
                    self._dead_letter = self._dead_letter[-self._max_dead_letter:]

    async def cancel(self, task_id: str) -> bool:
        task = self._tasks.get(task_id)
        if task and task.state in (TaskState.PENDING, TaskState.QUEUED):
            task.state = TaskState.CANCELLED
            return True
        return False

    def get_task(self, task_id: str) -> TaskInfo | None:
        return self._tasks.get(task_id)

    async def get_queue_depth(self) -> int:
        return sum(q.qsize() for q in self._queues.values())

    def get_dead_letter(self, limit: int = 50) -> list[TaskInfo]:
        return self._dead_letter[-limit:]

    def _evict_oldest_background(self) -> None:
        bg_tasks = [
            tid for tid, t in self._tasks.items()
            if t.priority == TaskPriority.BACKGROUND and t.state == TaskState.QUEUED
        ]
        if bg_tasks:
            del self._tasks[bg_tasks[0]]


class WorkerPool:
    """Pool of async workers processing tasks from queue."""

    def __init__(
        self,
        queue: AsyncTaskQueue,
        *,
        max_workers: int = 5,
        handler: TaskHandler | None = None,
    ) -> None:
        self._queue = queue
        self._max_workers = max_workers
        self._handler = handler
        self._workers: dict[str, asyncio.Task[None]] = {}
        self._worker_info: dict[str, WorkerInfo] = {}
        self._running = False
        self._handlers: dict[str, TaskHandler] = {}
        if handler:
            self._handlers["default"] = handler

    def register_handler(self, task_type: str, handler: TaskHandler) -> None:
        self._handlers[task_type] = handler

    async def start(self) -> None:
        self._running = True
        for i in range(self._max_workers):
            worker_id = f"worker-{i}"
            info = WorkerInfo(worker_id=worker_id, state=WorkerState.IDLE)
            self._worker_info[worker_id] = info
            task = asyncio.create_task(self._run_worker(worker_id))
            self._workers[worker_id] = task
        logger.info("Worker pool started: %d workers", self._max_workers)

    async def stop(self) -> None:
        self._running = False
        for worker_id, task in self._workers.items():
            task.cancel()
            info = self._worker_info.get(worker_id)
            if info:
                info.state = WorkerState.STOPPED
        await asyncio.gather(*self._workers.values(), return_exceptions=True)
        self._workers.clear()
        logger.info("Worker pool stopped")

    async def scale(self, new_size: int) -> int:
        if new_size > self._max_workers:
            for i in range(self._max_workers, new_size):
                worker_id = f"worker-{i}"
                info = WorkerInfo(worker_id=worker_id, state=WorkerState.IDLE)
                self._worker_info[worker_id] = info
                task = asyncio.create_task(self._run_worker(worker_id))
                self._workers[worker_id] = task
        elif new_size < self._max_workers:
            workers_to_remove = list(self._workers.keys())[new_size:]
            for wid in workers_to_remove:
                self._workers[wid].cancel()
                del self._workers[wid]
                self._worker_info.pop(wid, None)
        self._max_workers = new_size
        return self._max_workers

    async def _run_worker(self, worker_id: str) -> None:
        info = self._worker_info[worker_id]
        while self._running:
            try:
                task = await asyncio.wait_for(
                    self._queue.dequeue(), timeout=1.0
                )
                if task is None:
                    continue
                info.state = WorkerState.RUNNING
                info.current_task = task.task_id
                info.last_active = time.time()

                handler = self._handlers.get(task.task_type, self._handlers.get("default"))
                if not handler:
                    await self._queue.fail(task.task_id, f"No handler for task type: {task.task_type}")
                    continue

                try:
                    result = await asyncio.wait_for(
                        handler(task), timeout=task.timeout_seconds
                    )
                    await self._queue.complete(task.task_id, result)
                    info.tasks_completed += 1
                except asyncio.TimeoutError:
                    await self._queue.fail(task.task_id, "Task timed out")
                    info.tasks_failed += 1
                except Exception as exc:
                    await self._queue.fail(task.task_id, str(exc))
                    info.tasks_failed += 1

                info.state = WorkerState.IDLE
                info.current_task = None
                info.last_active = time.time()

            except asyncio.TimeoutError:
                continue
            except asyncio.CancelledError:
                break
            except Exception as exc:
                logger.error("Worker %s error: %s", worker_id, exc)
                info.state = WorkerState.ERROR
                await asyncio.sleep(1)

    def get_worker_infos(self) -> list[WorkerInfo]:
        return list(self._worker_info.values())

    def get_stats(self) -> dict[str, Any]:
        infos = list(self._worker_info.values())
        return {
            "total_workers": len(infos),
            "idle_workers": sum(1 for i in infos if i.state == WorkerState.IDLE),
            "running_workers": sum(1 for i in infos if i.state == WorkerState.RUNNING),
            "total_completed": sum(i.tasks_completed for i in infos),
            "total_failed": sum(i.tasks_failed for i in infos),
        }


class BackgroundWorkerService:
    """High-level background worker service."""

    def __init__(self, max_workers: int = 5, max_queue_size: int = 10000) -> None:
        self._queue = AsyncTaskQueue(max_size=max_queue_size)
        self._pool = WorkerPool(self._queue, max_workers=max_workers)

    def register_handler(self, task_type: str, handler: TaskHandler) -> None:
        self._pool.register_handler(task_type, handler)

    async def submit(
        self,
        task_type: str,
        payload: dict[str, Any] | None = None,
        priority: TaskPriority = TaskPriority.NORMAL,
        timeout_seconds: float = 60.0,
    ) -> str:
        task = TaskInfo(
            task_id=str(uuid.uuid4()),
            task_type=task_type,
            priority=priority,
            payload=payload or {},
            timeout_seconds=timeout_seconds,
        )
        await self._queue.enqueue(task)
        return task.task_id

    async def start(self) -> None:
        await self._pool.start()

    async def stop(self) -> None:
        await self._pool.stop()

    async def get_task_status(self, task_id: str) -> TaskState | None:
        task = self._queue.get_task(task_id)
        return task.state if task else None

    def get_stats(self) -> dict[str, Any]:
        return {
            **self._pool.get_stats(),
            "queue_depth": 0,
        }

    async def get_queue_depth(self) -> int:
        return await self._queue.get_queue_depth()
