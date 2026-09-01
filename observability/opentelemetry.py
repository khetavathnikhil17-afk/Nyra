"""
OpenTelemetry Integration — Tracer provider, context propagation.

Sets up OTel with optional OTLP exporter, propagates W3C Trace Context,
and provides a Pythonic API for span creation.
"""

from __future__ import annotations

import logging
import uuid
from typing import Any, Optional

from observability.interfaces import (
    SpanContext,
    SpanKind,
    TraceData,
    TraceStatus,
)

logger = logging.getLogger("nyra.observability.opentelemetry")


class OpenTelemetrySetup:
    """Configure and manage OpenTelemetry for Nyra."""

    def __init__(
        self,
        *,
        service_name: str = "nyra",
        service_version: str = "0.1.0",
        environment: str = "development",
        otlp_endpoint: str | None = None,
        enabled: bool = True,
    ) -> None:
        self._service_name = service_name
        self._service_version = service_version
        self._environment = environment
        self._otlp_endpoint = otlp_endpoint
        self._enabled = enabled
        self._tracer_provider: Any = None
        self._initialized = False

    async def initialize(self) -> None:
        if not self._enabled:
            logger.info("OpenTelemetry disabled")
            self._initialized = True
            return

        try:
            from opentelemetry import trace
            from opentelemetry.sdk.trace import TracerProvider
            from opentelemetry.sdk.trace.export import BatchSpanProcessor
            from opentelemetry.sdk.resources import Resource

            resource = Resource.create({
                "service.name": self._service_name,
                "service.version": self._service_version,
                "deployment.environment": self._environment,
            })

            self._tracer_provider = TracerProvider(resource=resource)

            if self._otlp_endpoint:
                try:
                    from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
                    exporter = OTLPSpanExporter(endpoint=self._otlp_endpoint)
                    self._tracer_provider.add_span_processor(
                        BatchSpanProcessor(exporter)
                    )
                    logger.info("OTLP exporter configured: %s", self._otlp_endpoint)
                except ImportError:
                    logger.warning("OTLP exporter not installed, using console")

            trace.set_tracer_provider(self._tracer_provider)
            self._initialized = True
            logger.info("OpenTelemetry initialized: %s", self._service_name)

        except ImportError:
            logger.info("OpenTelemetry SDK not installed, using fallback tracer")
            self._initialized = True

    async def shutdown(self) -> None:
        if self._tracer_provider:
            try:
                self._tracer_provider.shutdown()
            except Exception as exc:
                logger.warning("OTel shutdown error: %s", exc)
        self._initialized = False

    @property
    def is_initialized(self) -> bool:
        return self._initialized

    def get_tracer(self) -> Any:
        if self._tracer_provider and self._enabled:
            try:
                from opentelemetry import trace
                return trace.get_tracer(self._service_name, self._service_version)
            except Exception:
                pass
        return None


class FallbackTracer:
    """Lightweight in-process tracer when OTel is unavailable."""

    def __init__(self, service_name: str = "nyra") -> None:
        self._service_name = service_name
        self._active_traces: dict[str, TraceData] = {}
        self._completed_traces: list[TraceData] = []
        self._max_completed = 1000

    def start_trace(
        self,
        operation_name: str,
        *,
        kind: SpanKind = SpanKind.INTERNAL,
        attributes: dict[str, Any] | None = None,
    ) -> SpanContext:
        trace_id = _generate_id(32)
        span_id = _generate_id(16)
        span = SpanContext(
            trace_id=trace_id,
            span_id=span_id,
            service_name=self._service_name,
            operation_name=operation_name,
            kind=kind,
            attributes=attributes or {},
        )
        trace_data = TraceData(
            trace_id=trace_id,
            service_name=self._service_name,
        )
        trace_data.spans.append(span)
        self._active_traces[trace_id] = trace_data
        return span

    def start_span(
        self,
        name: str,
        *,
        parent: SpanContext | None = None,
        kind: SpanKind = SpanKind.INTERNAL,
        attributes: dict[str, Any] | None = None,
    ) -> SpanContext:
        span_id = _generate_id(16)
        trace_id = parent.trace_id if parent else _generate_id(32)
        span = SpanContext(
            trace_id=trace_id,
            span_id=span_id,
            parent_span_id= parent.span_id if parent else None,
            service_name=self._service_name,
            operation_name=name,
            kind=kind,
            attributes=attributes or {},
        )
        if trace_id in self._active_traces:
            self._active_traces[trace_id].spans.append(span)
        else:
            trace_data = TraceData(trace_id=trace_id, service_name=self._service_name)
            trace_data.spans.append(span)
            self._active_traces[trace_id] = trace_data
        return span

    def end_span(self, span: SpanContext, status: TraceStatus = TraceStatus.OK) -> None:
        import time
        span.end_time = time.time()
        span.status = status

    def set_attribute(self, span: SpanContext, key: str, value: Any) -> None:
        span.attributes[key] = value

    def add_event(
        self,
        span: SpanContext,
        name: str,
        attributes: dict[str, Any] | None = None,
    ) -> None:
        span.events.append({
            "name": name,
            "attributes": attributes or {},
        })

    def finish_trace(self, trace_id: str) -> TraceData | None:
        trace_data = self._active_traces.pop(trace_id, None)
        if trace_data:
            import time
            trace_data.end_time = time.time()
            self._completed_traces.append(trace_data)
            if len(self._completed_traces) > self._max_completed:
                self._completed_traces = self._completed_traces[-self._max_completed:]
        return trace_data

    def get_trace(self, trace_id: str) -> TraceData | None:
        if trace_id in self._active_traces:
            return self._active_traces[trace_id]
        for t in reversed(self._completed_traces):
            if t.trace_id == trace_id:
                return t
        return None

    def get_recent_traces(self, limit: int = 50) -> list[TraceData]:
        return self._completed_traces[-limit:]

    def get_trace_count(self) -> dict[str, int]:
        return {
            "active": len(self._active_traces),
            "completed": len(self._completed_traces),
        }


class TraceContextPropagator:
    """W3C Trace Context header propagation."""

    TRACEPARENT_HEADER = "traceparent"
    TRACESTATE_HEADER = "tracestate"

    def inject_headers(
        self,
        span: SpanContext,
        headers: dict[str, str] | None = None,
    ) -> dict[str, str]:
        headers = headers or {}
        version = "00"
        trace_id = span.trace_id.zfill(32)
        span_id = span.span_id.zfill(16)
        flags = "01"
        headers[self.TRACEPARENT_HEADER] = f"{version}-{trace_id}-{span_id}-{flags}"
        return headers

    def extract_context(self, headers: dict[str, str]) -> dict[str, str] | None:
        traceparent = headers.get(self.TRACEPARENT_HEADER)
        if not traceparent:
            return None
        parts = traceparent.split("-")
        if len(parts) != 4:
            return None
        return {
            "version": parts[0],
            "trace_id": parts[1],
            "parent_span_id": parts[2],
            "flags": parts[3],
        }


def _generate_id(length: int = 16) -> str:
    return uuid.uuid4().hex[:length]
