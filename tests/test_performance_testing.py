"""Tests for performance.benchmark, stress_test, load_test."""

import asyncio
import pytest
from performance.benchmark import BenchmarkSuite
from performance.stress_test import StressTestSuite
from performance.load_test import LoadTestSuite


async def _fast_func():
    await asyncio.sleep(0.001)
    return "ok"

async def _slow_func():
    await asyncio.sleep(0.05)
    return "ok"

async def _fail_func():
    raise ValueError("fail")


class TestBenchmarkSuite:
    @pytest.mark.asyncio
    async def test_benchmark_endpoint(self):
        suite = BenchmarkSuite()
        result = await suite.benchmark_endpoint(
            "test",
            _fast_func,
            iterations=10,
            concurrency=5,
            warmup_iterations=2,
        )
        assert result["iterations"] == 10
        assert result["errors"] == 0
        assert result["latency"]["avg_ms"] >= 0

    @pytest.mark.asyncio
    async def test_benchmark_with_errors(self):
        suite = BenchmarkSuite()
        result = await suite.benchmark_endpoint(
            "fail_test",
            _fail_func,
            iterations=10,
            concurrency=5,
            warmup_iterations=0,
        )
        assert result["errors"] == 10
        assert result["success_rate"] == 0.0

    @pytest.mark.asyncio
    async def test_benchmark_concurrency_levels(self):
        suite = BenchmarkSuite()
        results = await suite.benchmark_concurrency_levels(
            "conc_test",
            _fast_func,
            concurrency_levels=[1, 5],
            iterations_per_level=5,
        )
        assert len(results) == 2

    @pytest.mark.asyncio
    async def test_benchmark_throughput(self):
        suite = BenchmarkSuite()
        result = await suite.benchmark_throughput(
            "throughput_test",
            _fast_func,
            duration_seconds=1,
            concurrency=5,
        )
        assert result["total_requests"] > 0
        assert result["requests_per_second"] > 0

    @pytest.mark.asyncio
    async def test_generate_report(self):
        suite = BenchmarkSuite()
        await suite.benchmark_endpoint("test", _fast_func, iterations=5, concurrency=2)
        report = suite.generate_report("test_report")
        assert report.name == "test_report"
        assert len(report.results) == 1

    @pytest.mark.asyncio
    async def test_reset(self):
        suite = BenchmarkSuite()
        await suite.benchmark_endpoint("test", _fast_func, iterations=5, concurrency=2)
        suite.reset()
        assert len(suite.get_all_results()) == 0


class TestStressTestSuite:
    @pytest.mark.asyncio
    async def test_find_breaking_point(self):
        suite = StressTestSuite()
        result = await suite.find_breaking_point(
            "bp_test",
            _fast_func,
            max_concurrency=20,
            step_size=5,
            requests_per_step=5,
        )
        assert "steps" in result

    @pytest.mark.asyncio
    async def test_sustained_stress(self):
        suite = StressTestSuite()
        result = await suite.sustained_stress(
            "stress_test",
            _fast_func,
            concurrency=10,
            duration_seconds=1,
        )
        assert result.total_requests > 0
        assert result.concurrent_users == 10

    @pytest.mark.asyncio
    async def test_burst_test(self):
        suite = StressTestSuite()
        result = await suite.burst_test(
            "burst_test",
            _fast_func,
            burst_size=10,
            burst_count=2,
            burst_delay=0.1,
        )
        assert len(result["bursts"]) == 2

    @pytest.mark.asyncio
    async def test_get_results(self):
        suite = StressTestSuite()
        await suite.sustained_stress("test", _fast_func, concurrency=5, duration_seconds=0.5)
        results = suite.get_results()
        assert len(results) == 1


class TestLoadTestSuite:
    @pytest.mark.asyncio
    async def test_run_load_test(self):
        suite = LoadTestSuite()
        results = await suite.run_load_test(
            "load_test",
            _fast_func,
            phases=[
                {"phase": "WARMUP", "concurrency": 2, "duration": 1, "rps": 5},
                {"phase": "STEADY", "concurrency": 5, "duration": 1, "rps": 10},
            ],
        )
        assert len(results) == 2

    @pytest.mark.asyncio
    async def test_sustained_load(self):
        suite = LoadTestSuite()
        result = await suite.run_sustained_load(
            "sustained",
            _fast_func,
            concurrency=5,
            duration_seconds=1,
        )
        assert result.total_requests > 0

    @pytest.mark.asyncio
    async def test_generate_summary(self):
        suite = LoadTestSuite()
        await suite.run_sustained_load("test", _fast_func, concurrency=2, duration_seconds=0.5)
        summary = suite.generate_summary()
        assert summary["total_phases"] == 1

    @pytest.mark.asyncio
    async def test_reset(self):
        suite = LoadTestSuite()
        await suite.run_sustained_load("test", _fast_func, concurrency=2, duration_seconds=0.5)
        suite.reset()
        assert len(suite.get_all_results()) == 0

    @pytest.mark.asyncio
    async def test_generate_summary_empty(self):
        suite = LoadTestSuite()
        summary = suite.generate_summary()
        assert summary["total_phases"] == 0
