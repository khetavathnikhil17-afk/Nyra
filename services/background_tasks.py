"""
Background Tasks — Async job queue for deferred processing.

Handles memory consolidation, reflection, analytics,
notifications, cleanup, and scheduled tasks.
"""

from __future__ import annotations

import asyncio
import logging
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Coroutine, Dict, List, Optional

logger = logging.getLogger("nyra.services.background_tasks")


class BackgroundTaskService:
    """
    In-process async task queue for background processing.

    Production deployments should replace this with Celery, ARQ,
    or a similar distributed task queue.
    """

    def __init__(self, *, max_concurrent: int = 5) -> None:
        self._max_concurrent = max_concurrent
        self._semaphore: Optional[asyncio.Semaphore] = None
        self._handlers: Dict[str, Callable[..., Coroutine]] = {}
        self._tasks: Dict[str, asyncio.Task] = {}
        self._job_results: Dict[str, Dict[str, Any]] = {}
        self._running = False
        self._worker_task: Optional[asyncio.Task] = None
        self._queue: asyncio.Queue = asyncio.Queue()

    async def initialize(self) -> None:
        """Start the background task worker."""
        self._semaphore = asyncio.Semaphore(self._max_concurrent)
        self._running = True
        self._worker_task = asyncio.create_task(self._worker_loop())
        logger.info(
            "Background task service started (max_concurrent=%d)",
            self._max_concurrent,
        )

    async def shutdown(self) -> None:
        """Gracefully shut down the task worker."""
        self._running = False
        if self._worker_task:
            self._worker_task.cancel()
            try:
                await self._worker_task
            except asyncio.CancelledError:
                pass
        # Cancel running tasks
        for task in self._tasks.values():
            if not task.done():
                task.cancel()
        logger.info("Background task service shut down")

    def register_handler(
        self,
        job_type: str,
        handler: Callable[..., Coroutine],
    ) -> None:
        """Register an async handler for a job type."""
        self._handlers[job_type] = handler
        logger.debug("Registered handler for job type: %s", job_type)

    async def submit(
        self,
        job_type: str,
        payload: Optional[Dict[str, Any]] = None,
        *,
        priority: int = 0,
        job_id: Optional[str] = None,
    ) -> str:
        """
        Submit a job to the background queue.

        Returns the job ID for tracking.
        """
        job_id = job_id or str(uuid.uuid4())
        job = {
            "id": job_id,
            "type": job_type,
            "payload": payload or {},
            "priority": priority,
            "status": "pending",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "attempts": 0,
        }
        self._job_results[job_id] = job
        await self._queue.put(job)
        logger.debug("Submitted job %s (type=%s)", job_id, job_type)
        return job_id

    def get_job_status(self, job_id: str) -> Optional[Dict[str, Any]]:
        """Get the status of a submitted job."""
        return self._job_results.get(job_id)

    async def cancel_job(self, job_id: str) -> bool:
        """Cancel a pending or running job."""
        task = self._tasks.get(job_id)
        if task and not task.done():
            task.cancel()
            job = self._job_results.get(job_id)
            if job:
                job["status"] = "cancelled"
            return True
        return False

    async def _worker_loop(self) -> None:
        """Main worker loop that processes jobs from the queue."""
        while self._running:
            try:
                job = await asyncio.wait_for(
                    self._queue.get(), timeout=1.0,
                )
            except asyncio.TimeoutError:
                continue
            except asyncio.CancelledError:
                break

            job_id = job["id"]
            job_type = job["type"]

            handler = self._handlers.get(job_type)
            if handler is None:
                job["status"] = "failed"
                job["error"] = f"No handler registered for job type: {job_type}"
                logger.warning("No handler for job type: %s", job_type)
                continue

            task = asyncio.create_task(
                self._execute_job(job, handler),
            )
            self._tasks[job_id] = task

    async def _execute_job(
        self,
        job: Dict[str, Any],
        handler: Callable[..., Coroutine],
    ) -> None:
        """Execute a single job with error handling."""
        job_id = job["id"]
        job["status"] = "running"
        job["started_at"] = datetime.now(timezone.utc).isoformat()
        job["attempts"] += 1

        try:
            async with self._semaphore:
                result = await handler(job["payload"])
                job["status"] = "completed"
                job["result"] = result
                job["completed_at"] = datetime.now(timezone.utc).isoformat()
                logger.debug("Job %s completed", job_id)
        except asyncio.CancelledError:
            job["status"] = "cancelled"
            raise
        except Exception as exc:
            job["status"] = "failed"
            job["error"] = str(exc)
            job["completed_at"] = datetime.now(timezone.utc).isoformat()
            logger.error("Job %s failed: %s", job_id, exc)

    @property
    def is_ready(self) -> bool:
        return self._running

    @property
    def queue_size(self) -> int:
        return self._queue.qsize()

    @property
    def active_count(self) -> int:
        return sum(1 for t in self._tasks.values() if not t.done())

    @property
    def registered_handlers(self) -> List[str]:
        return list(self._handlers.keys())
