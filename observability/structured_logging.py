"""
Structured Logging — JSON logging with request context.

Provides structured JSON logging with request ID, user ID,
trace ID, latency, and exception stack traces.
"""

from __future__ import annotations

import json
import logging
import sys
import time
import traceback
from contextvars import ContextVar
from typing import Any

# Context variables for request-scoped data
_request_id: ContextVar[str] = ContextVar("request_id", default="")
_user_id: ContextVar[str] = ContextVar("user_id", default="")
_trace_id: ContextVar[str] = ContextVar("trace_id", default="")
_endpoint: ContextVar[str] = ContextVar("endpoint", default="")
_latency_ms: ContextVar[float] = ContextVar("latency_ms", default=0.0)


def set_request_id(request_id: str) -> None:
    """Set the current request ID."""
    _request_id.set(request_id)


def get_request_id() -> str:
    """Get the current request ID."""
    return _request_id.get()


def set_user_id(user_id: str) -> None:
    """Set the current user ID."""
    _user_id.set(user_id)


def get_user_id() -> str:
    """Get the current user ID."""
    return _user_id.get()


def set_trace_id(trace_id: str) -> None:
    """Set the current trace ID."""
    _trace_id.set(trace_id)


def get_trace_id() -> str:
    """Get the current trace ID."""
    return _trace_id.get()


def set_endpoint(endpoint: str) -> None:
    """Set the current endpoint."""
    _endpoint.set(endpoint)


def set_latency_ms(latency_ms: float) -> None:
    """Set the current request latency."""
    _latency_ms.set(latency_ms)


class StructuredJSONFormatter(logging.Formatter):
    """JSON log formatter with structured fields."""

    def format(self, record: logging.LogRecord) -> str:
        log_entry: dict[str, Any] = {
            "timestamp": record.created,
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        # Add request context
        request_id = _request_id.get()
        if request_id:
            log_entry["request_id"] = request_id

        user_id = _user_id.get()
        if user_id:
            log_entry["user_id"] = user_id

        trace_id = _trace_id.get()
        if trace_id:
            log_entry["trace_id"] = trace_id

        endpoint = _endpoint.get()
        if endpoint:
            log_entry["endpoint"] = endpoint

        latency = _latency_ms.get()
        if latency > 0:
            log_entry["latency_ms"] = round(latency, 2)

        # Add exception info
        if record.exc_info and record.exc_info[0] is not None:
            log_entry["exception"] = {
                "type": record.exc_info[0].__name__,
                "message": str(record.exc_info[1]),
                "stacktrace": traceback.format_exception(*record.exc_info),
            }

        # Add source location
        log_entry["source"] = {
            "file": record.pathname,
            "line": record.lineno,
            "function": record.funcName,
        }

        return json.dumps(log_entry, default=str)


class StructuredLogger:
    """Wrapper for structured logging with context."""

    def __init__(self, name: str) -> None:
        self._logger = logging.getLogger(name)

    def _log(self, level: int, message: str, **kwargs: Any) -> None:
        extra = kwargs.pop("extra", {})
        exc_info = kwargs.pop("exc_info", None)
        self._logger.log(level, message, exc_info=exc_info, extra=extra)

    def debug(self, message: str, **kwargs: Any) -> None:
        self._log(logging.DEBUG, message, **kwargs)

    def info(self, message: str, **kwargs: Any) -> None:
        self._log(logging.INFO, message, **kwargs)

    def warning(self, message: str, **kwargs: Any) -> None:
        self._log(logging.WARNING, message, **kwargs)

    def error(self, message: str, **kwargs: Any) -> None:
        self._log(logging.ERROR, message, **kwargs)

    def critical(self, message: str, **kwargs: Any) -> None:
        self._log(logging.CRITICAL, message, **kwargs)

    def exception(self, message: str, **kwargs: Any) -> None:
        self._log(logging.ERROR, message, exc_info=sys.exc_info(), **kwargs)


def setup_structured_logging(
    level: int = logging.INFO,
    json_format: bool = True,
) -> None:
    """Configure structured JSON logging."""
    handler = logging.StreamHandler(sys.stdout)

    if json_format:
        handler.setFormatter(StructuredJSONFormatter())
    else:
        handler.setFormatter(logging.Formatter(
            "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        ))

    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(level)

    # Quiet noisy loggers
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        logging.getLogger(name).setLevel(logging.WARNING)
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
