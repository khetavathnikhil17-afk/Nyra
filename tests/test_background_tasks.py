"""Tests for background task service."""

import asyncio
import pytest
from services.background_tasks import BackgroundTaskService


@pytest.fixture
async def bg_service():
    svc = BackgroundTaskService(max_concurrent=3)
    await svc.initialize()
    yield svc
    await svc.shutdown()


@pytest.mark.asyncio
async def test_submit_and_complete(bg_service):
    results = []

    async def handler(payload):
        results.append(payload.get("data"))
        return {"done": True}

    bg_service.register_handler("test_job", handler)
    job_id = await bg_service.submit("test_job", {"data": "hello"})

    # Wait for processing
    await asyncio.sleep(0.2)

    status = bg_service.get_job_status(job_id)
    assert status is not None
    assert status["status"] == "completed"
    assert results == ["hello"]


@pytest.mark.asyncio
async def test_handler_not_found(bg_service):
    job_id = await bg_service.submit("nonexistent_job")
    await asyncio.sleep(0.2)

    status = bg_service.get_job_status(job_id)
    assert status["status"] == "failed"
    assert "No handler" in status.get("error", "")


@pytest.mark.asyncio
async def test_job_failure(bg_service):
    async def failing_handler(payload):
        raise ValueError("Intentional failure")

    bg_service.register_handler("fail_job", failing_handler)
    job_id = await bg_service.submit("fail_job")
    await asyncio.sleep(0.2)

    status = bg_service.get_job_status(job_id)
    assert status["status"] == "failed"
    assert "Intentional failure" in status.get("error", "")


def test_registered_handlers(bg_service):
    bg_service.register_handler("type_a", lambda p: None)
    bg_service.register_handler("type_b", lambda p: None)
    assert "type_a" in bg_service.registered_handlers
    assert "type_b" in bg_service.registered_handlers


def test_is_ready(bg_service):
    assert bg_service.is_ready is True
