"""Tests for observability.ai_tracing, memory_metrics, tool_metrics, api_metrics, database_metrics."""

import asyncio
import pytest
from observability.ai_tracing import AITracer, AITracingMiddleware, _detect_provider, _estimate_cost, MODEL_COSTS
from observability.memory_metrics import MemoryMetricsCollector
from observability.tool_metrics import ToolMetricsCollector
from observability.api_metrics import APIMetricsCollector, _normalize_path
from observability.database_metrics import DatabaseMetricsCollector, _normalize_query
from observability.interfaces import LLMProvider


class TestAITracer:
    def test_start_end_request(self):
        tracer = AITracer()
        ctx = tracer.start_request("gpt-4", user_id="u1")
        record = tracer.end_request(ctx, prompt_tokens=100, completion_tokens=50)
        assert record.model == "gpt-4"
        assert record.total_tokens == 150
        assert record.cost_usd > 0

    def test_error_request(self):
        tracer = AITracer()
        ctx = tracer.start_request("gpt-4")
        record = tracer.end_request(ctx, success=False, error="rate limited")
        assert record.status == "error"
        assert record.error == "rate limited"

    def test_stats(self):
        tracer = AITracer()
        ctx = tracer.start_request("gpt-4")
        tracer.end_request(ctx, prompt_tokens=100, completion_tokens=50)
        stats = tracer.get_stats()
        assert stats["total_requests"] == 1
        assert stats["total_tokens"] == 150

    def test_cost_breakdown(self):
        tracer = AITracer()
        ctx = tracer.start_request("gpt-4")
        tracer.end_request(ctx, prompt_tokens=100, completion_tokens=100)
        breakdown = tracer.get_cost_breakdown()
        assert "gpt-4" in breakdown["by_model"]

    def test_by_model(self):
        tracer = AITracer()
        ctx1 = tracer.start_request("gpt-4")
        tracer.end_request(ctx1, prompt_tokens=100, completion_tokens=50)
        ctx2 = tracer.start_request("claude-3-sonnet")
        tracer.end_request(ctx2, prompt_tokens=100, completion_tokens=50)
        records = tracer.get_records_by_model("gpt-4")
        assert len(records) == 1

    def test_by_user(self):
        tracer = AITracer()
        ctx = tracer.start_request("gpt-4", user_id="u1")
        tracer.end_request(ctx, prompt_tokens=100, completion_tokens=50)
        records = tracer.get_records_by_user("u1")
        assert len(records) == 1


class TestDetectProvider:
    def test_openai(self):
        assert _detect_provider("gpt-4") == LLMProvider.OPENAI

    def test_anthropic(self):
        assert _detect_provider("claude-3-sonnet") == LLMProvider.ANTHROPIC

    def test_google(self):
        assert _detect_provider("gemini-pro") == LLMProvider.GOOGLE

    def test_unknown(self):
        assert _detect_provider("custom-model") == LLMProvider.UNKNOWN


class TestEstimateCost:
    def test_gpt4(self):
        cost = _estimate_cost("gpt-4", 1000, 1000)
        assert cost > 0

    def test_unknown_model(self):
        cost = _estimate_cost("unknown", 1000, 1000)
        assert cost == 0.0

    def test_zero_tokens(self):
        cost = _estimate_cost("gpt-4", 0, 0)
        assert cost == 0.0


class TestAITracingMiddleware:
    @pytest.mark.asyncio
    async def test_trace_completion(self):
        tracer = AITracer()
        middleware = AITracingMiddleware(tracer)

        async def mock_completion(**kwargs):
            return {"usage": {"prompt_tokens": 100, "completion_tokens": 50}}

        result = await middleware.trace_completion("gpt-4", mock_completion)
        assert result["usage"]["prompt_tokens"] == 100
        assert tracer._request_count == 1

    @pytest.mark.asyncio
    async def test_trace_completion_error(self):
        tracer = AITracer()
        middleware = AITracingMiddleware(tracer)

        async def failing_completion(**kwargs):
            raise ValueError("API error")

        with pytest.raises(ValueError):
            await middleware.trace_completion("gpt-4", failing_completion)
        assert tracer._error_count == 1


class TestMemoryMetricsCollector:
    def test_record_search(self):
        collector = MemoryMetricsCollector()
        record = collector.record_operation("search", 15.0, result_count=5)
        assert record.operation == "search"
        assert record.duration_ms == 15.0

    def test_record_store(self):
        collector = MemoryMetricsCollector()
        collector.record_operation("store", 10.0)
        stats = collector.get_stats()
        assert stats["total_stores"] == 1

    def test_cache_hit(self):
        collector = MemoryMetricsCollector()
        collector.record_operation("search", 5.0, cache_hit=True)
        stats = collector.get_stats()
        assert stats["cache_hits"] == 1

    def test_error(self):
        collector = MemoryMetricsCollector()
        collector.record_operation("search", 10.0, success=False, error="timeout")
        stats = collector.get_stats()
        assert stats["total_errors"] == 1

    def test_stats(self):
        collector = MemoryMetricsCollector()
        for _ in range(10):
            collector.record_operation("search", 10.0)
        stats = collector.get_stats()
        assert stats["total_operations"] == 10

    def test_percentiles(self):
        collector = MemoryMetricsCollector()
        for i in range(100):
            collector.record_operation("search", float(i))
        pcts = collector.get_percentiles()
        assert "p50" in pcts
        assert "p99" in pcts

    def test_reset(self):
        collector = MemoryMetricsCollector()
        collector.record_operation("search", 10.0)
        collector.reset()
        stats = collector.get_stats()
        assert stats["total_operations"] == 0


class TestToolMetricsCollector:
    def test_record_invocation(self):
        collector = ToolMetricsCollector()
        record = collector.record_invocation("weather", "inv1", latency_ms=50.0)
        assert record.tool_name == "weather"
        assert record.success is True

    def test_error_invocation(self):
        collector = ToolMetricsCollector()
        collector.record_invocation("tool1", "inv1", success=False, error="timeout")
        stats = collector.get_stats()
        assert stats["total_errors"] == 1

    def test_tool_stats(self):
        collector = ToolMetricsCollector()
        for i in range(10):
            collector.record_invocation("weather", f"inv{i}", latency_ms=float(i))
        tool_stats = collector.get_tool_stats("weather")
        assert tool_stats is not None
        assert tool_stats["invocations"] == 10

    def test_all_tool_stats(self):
        collector = ToolMetricsCollector()
        collector.record_invocation("weather", "inv1")
        collector.record_invocation("search", "inv2")
        all_stats = collector.get_all_tool_stats()
        assert "weather" in all_stats
        assert "search" in all_stats

    def test_stats(self):
        collector = ToolMetricsCollector()
        collector.record_invocation("t1", "i1")
        stats = collector.get_stats()
        assert stats["total_invocations"] == 1
        assert stats["unique_tools"] == 1

    def test_reset(self):
        collector = ToolMetricsCollector()
        collector.record_invocation("t1", "i1")
        collector.reset()
        stats = collector.get_stats()
        assert stats["total_invocations"] == 0


class TestAPIMetricsCollector:
    def test_record_request(self):
        collector = APIMetricsCollector()
        record = collector.record_request("GET", "/api/test", 200, 50.0)
        assert record.method == "GET"
        assert record.status_code == 200

    def test_error_request(self):
        collector = APIMetricsCollector()
        collector.record_request("GET", "/api/missing", 404, 10.0)
        stats = collector.get_stats()
        assert stats["total_errors"] == 1

    def test_endpoint_stats(self):
        collector = APIMetricsCollector()
        for _ in range(5):
            collector.record_request("GET", "/api/test", 200, 50.0)
        ep_stats = collector.get_endpoint_stats("GET /api/test")
        assert ep_stats is not None
        assert ep_stats["count"] == 5

    def test_all_endpoint_stats(self):
        collector = APIMetricsCollector()
        collector.record_request("GET", "/a", 200, 10.0)
        collector.record_request("POST", "/b", 201, 20.0)
        all_stats = collector.get_all_endpoint_stats()
        assert len(all_stats) == 2

    def test_status_class(self):
        collector = APIMetricsCollector()
        collector.record_request("GET", "/ok", 200, 10.0)
        collector.record_request("GET", "/err", 500, 10.0)
        stats = collector.get_stats()
        assert stats["by_status_class"]["2xx"] == 1
        assert stats["by_status_class"]["5xx"] == 1

    def test_latency_percentiles(self):
        collector = APIMetricsCollector()
        for i in range(100):
            collector.record_request("GET", "/test", 200, float(i))
        pcts = collector.get_latency_percentiles()
        assert "p50" in pcts
        assert "p99" in pcts

    def test_recent_errors(self):
        collector = APIMetricsCollector()
        collector.record_request("GET", "/err", 500, 10.0)
        errors = collector.get_recent_errors()
        assert len(errors) == 1

    def test_reset(self):
        collector = APIMetricsCollector()
        collector.record_request("GET", "/test", 200, 10.0)
        collector.reset()
        stats = collector.get_stats()
        assert stats["total_requests"] == 0


class TestNormalizePath:
    def test_uuid(self):
        path = "/api/users/550e8400-e29b-41d4-a716-446655440000"
        assert _normalize_path(path) == "/api/users/{uuid}"

    def test_numeric_id(self):
        path = "/api/users/12345"
        assert _normalize_path(path) == "/api/users/{id}"

    def test_static(self):
        path = "/api/health"
        assert _normalize_path(path) == "/api/health"


class TestDatabaseMetricsCollector:
    def test_record_query(self):
        collector = DatabaseMetricsCollector()
        record = collector.record_query("SELECT * FROM users", 10.0)
        assert record.query == "SELECT * FROM users"
        assert record.duration_ms == 10.0

    def test_slow_query(self):
        collector = DatabaseMetricsCollector(slow_query_threshold_ms=50)
        collector.record_query("SELECT * FROM big_table", 100.0)
        stats = collector.get_stats()
        assert stats["total_slow_queries"] == 1

    def test_error_query(self):
        collector = DatabaseMetricsCollector()
        collector.record_query("SELECT bad", 5.0, success=False, error="syntax error")
        stats = collector.get_stats()
        assert stats["total_errors"] == 1

    def test_operation_stats(self):
        collector = DatabaseMetricsCollector()
        for _ in range(5):
            collector.record_query("SELECT 1", 10.0, operation="select")
        op_stats = collector.get_operation_stats("select")
        assert op_stats is not None
        assert op_stats["count"] == 5

    def test_top_queries(self):
        collector = DatabaseMetricsCollector()
        for _ in range(10):
            collector.record_query("SELECT a FROM t", 5.0)
        collector.record_query("SELECT b FROM t", 5.0)
        top = collector.get_top_queries(5)
        assert len(top) >= 1
        assert top[0]["count"] >= top[-1]["count"]

    def test_slow_queries_list(self):
        collector = DatabaseMetricsCollector(slow_query_threshold_ms=50)
        collector.record_query("SELECT slow", 100.0)
        slow = collector.get_slow_queries()
        assert len(slow) == 1

    def test_latency_percentiles(self):
        collector = DatabaseMetricsCollector()
        for i in range(100):
            collector.record_query("SELECT 1", float(i))
        pcts = collector.get_latency_percentiles()
        assert "p50" in pcts

    def test_reset(self):
        collector = DatabaseMetricsCollector()
        collector.record_query("SELECT 1", 10.0)
        collector.reset()
        stats = collector.get_stats()
        assert stats["total_queries"] == 0


class TestNormalizeQuery:
    def test_string_values(self):
        q1 = "SELECT * FROM users WHERE name = 'alice'"
        q2 = "SELECT * FROM users WHERE name = 'bob'"
        assert _normalize_query(q1) == _normalize_query(q2)

    def test_numeric_values(self):
        q1 = "SELECT * FROM users WHERE id = 1"
        q2 = "SELECT * FROM users WHERE id = 2"
        assert _normalize_query(q1) == _normalize_query(q2)
