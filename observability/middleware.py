"""
Observability Middleware — FastAPI middleware for automatic instrumentation.

Captures request metrics, trace context, and error tracking
for all incoming HTTP requests.
"""

from __future__ import annotations

import logging
import time
from typing import Any

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

logger = logging.getLogger("nyra.observability.middleware")


class ObservabilityMiddleware(BaseHTTPMiddleware):
    """FastAPI middleware for comprehensive observability."""

    def __init__(
        self,
        app,
        *,
        api_metrics=None,
        distributed_tracer=None,
        sentry_integration=None,
    ) -> None:
        super().__init__(app)
        self._api_metrics = api_metrics
        self._tracer = distributed_tracer
        self._sentry = sentry_integration

    async def dispatch(self, request: Request, call_next) -> Response:
        start = time.perf_counter()
        trace_id = None
        span = None

        if self._tracer:
            parent_context = self._extract_trace_context(request)
            span = self._tracer.start_trace(
                f"{request.method} {request.url.path}",
                kind="SERVER",
                parent_context=parent_context,
            )
            trace_id = span.trace_id

        response = None
        error_category = None
        try:
            response = await call_next(request)
        except Exception as exc:
            if self._sentry:
                self._sentry.capture_exception(
                    exc,
                    context={"method": request.method, "path": str(request.url.path)},
                )
            raise
        finally:
            elapsed_ms = (time.perf_counter() - start) * 1000

            if response:
                status_code = response.status_code
            else:
                status_code = 500

            if self._api_metrics:
                self._api_metrics.record_request(
                    request.method,
                    str(request.url.path),
                    status_code,
                    elapsed_ms,
                    trace_id=trace_id,
                )

            if span and self._tracer:
                from observability.interfaces import TraceStatus
                status = TraceStatus.OK if status_code < 400 else TraceStatus.ERROR
                self._tracer.end_span(span, status=status)

            if self._sentry and status_code >= 500:
                self._sentry.add_breadcrumb(
                    f"HTTP {status_code}: {request.method} {request.url.path}",
                    category="http",
                    level="error",
                    data={"status_code": status_code, "latency_ms": elapsed_ms},
                )

        return response

    def _extract_trace_context(self, request: Request) -> dict[str, str] | None:
        headers = dict(request.headers)
        if self._tracer:
            return self._tracer.extract_headers(headers)
        return None


class MetricsEndpointMiddleware:
    """Serve /metrics endpoint for Prometheus scraping."""

    def __init__(self, prometheus_registry) -> None:
        self._registry = prometheus_registry

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] == "http" and scope["path"] == "/metrics":
            from starlette.responses import PlainTextResponse
            body = self._registry.render()
            response = PlainTextResponse(
                body,
                media_type="text/plain; version=0.0.4; charset=utf-8",
            )
            await response(scope, receive, send)
        else:
            from starlette.responses import Response
            response = Response("Not Found", status_code=404)
            await response(scope, receive, send)
