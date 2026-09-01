"""
Sentry Integration — Error tracking and performance monitoring.

Provides Sentry SDK integration with breadcrumbs, context,
and performance transaction support.
"""

from __future__ import annotations

import logging
import time
from typing import Any, Optional

from observability.interfaces import ErrorCategory, SpanContext, TraceStatus

logger = logging.getLogger("nyra.observability.sentry")


class SentryIntegration:
    """Sentry error tracking and performance monitoring."""

    def __init__(
        self,
        *,
        dsn: str | None = None,
        environment: str = "development",
        release: str = "0.1.0",
        sample_rate: float = 1.0,
        traces_sample_rate: float = 0.1,
        enabled: bool = True,
    ) -> None:
        self._dsn = dsn
        self._environment = environment
        self._release = release
        self._sample_rate = sample_rate
        self._traces_sample_rate = traces_sample_rate
        self._enabled = enabled
        self._initialized = False
        self._error_count = 0
        self._breadcrumb_count = 0
        self._errors: list[dict[str, Any]] = []

    async def initialize(self) -> None:
        if not self._enabled or not self._dsn:
            logger.info("Sentry disabled or no DSN")
            self._initialized = True
            return

        try:
            import sentry_sdk
            from sentry_sdk.integrations.asgi import AsgiIntegration

            sentry_sdk.init(
                dsn=self._dsn,
                environment=self._environment,
                release=self._release,
                sample_rate=self._sample_rate,
                traces_sample_rate=self._traces_sample_rate,
                integrations=[AsgiIntegration()],
                send_default_pii=False,
                attach_stacktrace=True,
            )
            self._initialized = True
            logger.info("Sentry initialized: env=%s, release=%s", self._environment, self._release)

        except ImportError:
            logger.info("Sentry SDK not installed, using fallback")
            self._initialized = True

    async def shutdown(self) -> None:
        if self._initialized:
            try:
                import sentry_sdk
                sentry_sdk.flush()
            except Exception:
                pass
        self._initialized = False

    def capture_exception(
        self,
        exception: Exception,
        *,
        category: ErrorCategory = ErrorCategory.UNKNOWN,
        context: dict[str, Any] | None = None,
        tags: dict[str, str] | None = None,
    ) -> str | None:
        self._error_count += 1
        error_record = {
            "exception_type": type(exception).__name__,
            "message": str(exception),
            "category": category.name,
            "timestamp": time.time(),
            "context": context or {},
            "tags": tags or {},
        }
        self._errors.append(error_record)
        if len(self._errors) > 1000:
            self._errors = self._errors[-500:]

        if self._initialized:
            try:
                import sentry_sdk
                with sentry_sdk.new_scope() as scope:
                    scope.set_tag("error_category", category.name)
                    if tags:
                        for k, v in tags.items():
                            scope.set_tag(k, v)
                    if context:
                        scope.set_context("nyra", context)
                    event_id = sentry_sdk.capture_exception(exception)
                    return str(event_id) if event_id else None
            except Exception:
                pass

        return f"local-{self._error_count}"

    def capture_message(
        self,
        message: str,
        *,
        level: str = "info",
        context: dict[str, Any] | None = None,
        tags: dict[str, str] | None = None,
    ) -> str | None:
        if self._initialized:
            try:
                import sentry_sdk
                with sentry_sdk.new_scope() as scope:
                    if tags:
                        for k, v in tags.items():
                            scope.set_tag(k, v)
                    if context:
                        scope.set_context("nyra", context)
                    event_id = sentry_sdk.capture_message(message, level=level)
                    return str(event_id) if event_id else None
            except Exception:
                pass
        return None

    def add_breadcrumb(
        self,
        message: str,
        *,
        category: str = "nyra",
        level: str = "info",
        data: dict[str, Any] | None = None,
    ) -> None:
        self._breadcrumb_count += 1
        if self._initialized:
            try:
                import sentry_sdk
                sentry_sdk.add_breadcrumb(
                    message=message,
                    category=category,
                    level=level,
                    data=data,
                )
            except Exception:
                pass

    def start_transaction(
        self,
        name: str,
        *,
        op: str = "nyra.request",
        attributes: dict[str, Any] | None = None,
    ) -> Any | None:
        if self._initialized:
            try:
                import sentry_sdk
                return sentry_sdk.start_transaction(
                    name=name,
                    op=op,
                    attributes=attributes or {},
                )
            except Exception:
                pass
        return None

    def set_user(self, user_id: str, **kwargs: Any) -> None:
        if self._initialized:
            try:
                import sentry_sdk
                sentry_sdk.set_user({"id": user_id, **kwargs})
            except Exception:
                pass

    def set_tag(self, key: str, value: str) -> None:
        if self._initialized:
            try:
                import sentry_sdk
                sentry_sdk.set_tag(key, value)
            except Exception:
                pass

    @property
    def is_initialized(self) -> bool:
        return self._initialized

    def get_error_history(self, limit: int = 100) -> list[dict[str, Any]]:
        return self._errors[-limit:]

    def get_stats(self) -> dict[str, Any]:
        return {
            "initialized": self._initialized,
            "enabled": self._enabled,
            "total_errors": self._error_count,
            "total_breadcrumbs": self._breadcrumb_count,
            "environment": self._environment,
            "release": self._release,
        }


def categorize_exception(exc: Exception) -> ErrorCategory:
    """Map exception types to error categories."""
    name = type(exc).__name__
    if "auth" in name.lower() or "permission" in name.lower():
        return ErrorCategory.AUTHENTICATION
    if "notfound" in name.lower() or "missing" in name.lower():
        return ErrorCategory.NOT_FOUND
    if "timeout" in name.lower():
        return ErrorCategory.TIMEOUT
    if "validation" in name.lower() or "value" in name.lower():
        return ErrorCategory.VALIDATION
    if "rate" in name.lower() or "limit" in name.lower():
        return ErrorCategory.RATE_LIMIT
    if "sql" in name.lower() or "database" in name.lower() or "operational" in name.lower():
        return ErrorCategory.DATABASE_ERROR
    return ErrorCategory.UNKNOWN
