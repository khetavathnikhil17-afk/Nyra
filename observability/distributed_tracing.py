"""
Distributed Tracing — Trace context propagation across services.

Provides W3C Trace Context injection/extraction, trace-id based
request correlation, and cross-service span linking.
"""

from __future__ import annotations

import logging
import threading
import time
from typing import Any, Optional

from observability.interfaces import SpanContext, SpanKind, TraceData, TraceStatus

logger = logging.getLogger("nyra.observability.distributed_tracing")


class TraceContextManager:
    """Thread-local trace context management."""

    def __init__(self) -> None:
        self._local = threading.local()

    def get_current_span(self) -> SpanContext | None:
        return getattr(self._local, "current_span", None)

    def set_current_span(self, span: SpanContext) -> None:
        self._local.current_span = span

    def clear(self) -> None:
        self._local.current_span = None

    def has_active_trace(self) -> bool:
        return self.get_current_span() is not None


class DistributedTracer:
    """Distributed tracing with context propagation."""

    HEADER_TRACEPARENT = "traceparent"
    HEADER_TRACESTATE = "tracestate"
    HEADER_TRACE_ID = "x-trace-id"
    HEADER_REQUEST_ID = "x-request-id"

    def __init__(
        self,
        *,
        service_name: str = "nyra",
        sample_rate: float = 1.0,
    ) -> None:
        self._service_name = service_name
        self._sample_rate = sample_rate
        self._context_manager = TraceContextManager()
        self._traces: dict[str, TraceData] = {}
        self._completed: list[TraceData] = []
        self._max_completed = 5000
        self._lock = threading.Lock()

    def start_trace(
        self,
        operation: str,
        *,
        kind: SpanKind = SpanKind.SERVER,
        attributes: dict[str, Any] | None = None,
        parent_context: dict[str, str] | None = None,
    ) -> SpanContext:
        if parent_context and "trace_id" in parent_context:
            trace_id = parent_context["trace_id"]
            parent_span_id = parent_context.get("parent_span_id")
        else:
            trace_id = _generate_trace_id()
            parent_span_id = None

        span = SpanContext(
            trace_id=trace_id,
            span_id=_generate_span_id(),
            parent_span_id=parent_span_id,
            service_name=self._service_name,
            operation_name=operation,
            kind=kind,
            attributes=attributes or {},
        )

        trace_data = self._traces.get(trace_id)
        if trace_data is None:
            trace_data = TraceData(
                trace_id=trace_id,
                service_name=self._service_name,
            )
            self._traces[trace_id] = trace_data
        trace_data.spans.append(span)

        self._context_manager.set_current_span(span)
        return span

    def start_child_span(
        self,
        operation: str,
        *,
        kind: SpanKind = SpanKind.INTERNAL,
        attributes: dict[str, Any] | None = None,
    ) -> SpanContext | None:
        parent = self._context_manager.get_current_span()
        if parent is None:
            return None

        span = SpanContext(
            trace_id=parent.trace_id,
            span_id=_generate_span_id(),
            parent_span_id=parent.span_id,
            service_name=self._service_name,
            operation_name=operation,
            kind=kind,
            attributes=attributes or {},
        )

        with self._lock:
            trace_data = self._traces.get(parent.trace_id)
            if trace_data:
                trace_data.spans.append(span)

        self._context_manager.set_current_span(span)
        return span

    def end_span(
        self,
        span: SpanContext,
        status: TraceStatus = TraceStatus.OK,
        attributes: dict[str, Any] | None = None,
    ) -> None:
        span.end_time = time.time()
        span.status = status
        if attributes:
            span.attributes.update(attributes)

        parent = None
        with self._lock:
            trace_data = self._traces.get(span.trace_id)
            if trace_data:
                for s in trace_data.spans:
                    if s.span_id == span.parent_span_id:
                        parent = s
                        break

        if parent:
            self._context_manager.set_current_span(parent)
        else:
            self._context_manager.clear()

    def finish_trace(self, trace_id: str) -> TraceData | None:
        with self._lock:
            trace_data = self._traces.pop(trace_id, None)
            if trace_data:
                trace_data.end_time = time.time()
                self._completed.append(trace_data)
                if len(self._completed) > self._max_completed:
                    self._completed = self._completed[-self._max_completed:]
        return trace_data

    def inject_headers(self, span: SpanContext) -> dict[str, str]:
        headers = {
            self.HEADER_TRACE_ID: span.trace_id,
            self.HEADER_REQUEST_ID: span.span_id,
        }
        version = "00"
        trace_id = span.trace_id.zfill(32)
        span_id = span.span_id.zfill(16)
        headers[self.HEADER_TRACEPARENT] = f"{version}-{trace_id}-{span_id}-01"
        return headers

    def extract_headers(self, headers: dict[str, str]) -> dict[str, str] | None:
        trace_id = headers.get(self.HEADER_TRACE_ID)
        if not trace_id:
            tp = headers.get(self.HEADER_TRACEPARENT)
            if tp:
                parts = tp.split("-")
                if len(parts) == 4:
                    trace_id = parts[1]
                    return {"trace_id": trace_id, "parent_span_id": parts[2]}
        if trace_id:
            return {"trace_id": trace_id}
        return None

    def get_trace(self, trace_id: str) -> TraceData | None:
        with self._lock:
            if trace_id in self._traces:
                return self._traces[trace_id]
        for t in reversed(self._completed):
            if t.trace_id == trace_id:
                return t
        return None

    def get_recent_traces(self, limit: int = 50) -> list[TraceData]:
        return self._completed[-limit:]

    def get_stats(self) -> dict[str, Any]:
        with self._lock:
            active = len(self._traces)
            completed = len(self._completed)
        return {
            "active_traces": active,
            "completed_traces": completed,
            "has_context": self._context_manager.has_active_trace(),
        }


def _generate_trace_id() -> str:
    import uuid
    return uuid.uuid4().hex

def _generate_span_id() -> str:
    import uuid
    return uuid.uuid4().hex[:16]
