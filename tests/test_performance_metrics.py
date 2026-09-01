"""Tests for performance.metrics — MetricsCollectorService."""

from performance.metrics import MetricsCollectorService, _compute_percentiles


class TestMetricsCollectorService:
    def setup_method(self):
        self.collector = MetricsCollectorService()

    def test_record_counter(self):
        self.collector.record_counter("requests", 1)
        assert self.collector.get_counter("requests") == 1.0

    def test_counter_increment(self):
        self.collector.record_counter("requests", 5)
        self.collector.record_counter("requests", 3)
        assert self.collector.get_counter("requests") == 8.0

    def test_record_gauge(self):
        self.collector.record_gauge("connections", 42)
        assert self.collector.get_gauge("connections") == 42.0

    def test_record_histogram(self):
        for v in [10, 20, 30]:
            self.collector.record_histogram("latency", v)
        values = self.collector.get_histogram_values("latency")
        assert values == [10, 20, 30]

    def test_record_timer(self):
        self.collector.record_timer("duration", 15.5)
        values = self.collector.get_timer_values("duration")
        assert values == [15.5]

    def test_get_snapshot_counter(self):
        self.collector.record_counter("req", 10)
        snap = self.collector.get_snapshot("req")
        assert snap is not None
        assert snap.value == 10.0

    def test_get_snapshot_gauge(self):
        self.collector.record_gauge("mem", 256.0)
        snap = self.collector.get_snapshot("mem")
        assert snap is not None
        assert snap.value == 256.0

    def test_get_snapshot_histogram(self):
        for v in [1, 2, 3, 4, 5]:
            self.collector.record_histogram("h", v)
        snap = self.collector.get_snapshot("h")
        assert snap is not None
        assert snap.percentiles.get("p50", 0) > 0

    def test_get_all_snapshots(self):
        self.collector.record_counter("a", 1)
        self.collector.record_gauge("b", 2)
        snaps = self.collector.get_all_snapshots()
        assert len(snaps) == 2

    def test_increment_decrement(self):
        self.collector.increment("x")
        self.collector.increment("x")
        self.collector.decrement("x")
        assert self.collector.get_counter("x") == 1.0

    def test_observe(self):
        self.collector.observe("obs", 5.0)
        values = self.collector.get_histogram_values("obs")
        assert values == [5.0]

    def test_reset(self):
        self.collector.record_counter("a", 1)
        self.collector.reset()
        assert self.collector.get_counter("a") == 0.0

    def test_get_summary(self):
        self.collector.record_counter("c", 1)
        self.collector.record_gauge("g", 1)
        summary = self.collector.get_summary()
        assert summary["counter_count"] == 1
        assert summary["gauge_count"] == 1

    def test_labels(self):
        self.collector.record_counter("req", 1, labels={"method": "GET"})
        snap = self.collector.get_snapshot("req")
        assert snap.labels == {"method": "GET"}

    def test_get_counter_missing(self):
        assert self.collector.get_counter("missing") == 0.0

    def test_get_gauge_missing(self):
        assert self.collector.get_gauge("missing") is None

    def test_get_snapshot_missing(self):
        assert self.collector.get_snapshot("missing") is None


class TestComputePercentiles:
    def test_empty(self):
        assert _compute_percentiles([]) == {}

    def test_single(self):
        result = _compute_percentiles([5.0])
        assert result["p50"] == 5.0

    def test_multiple(self):
        values = list(range(1, 101))
        result = _compute_percentiles(values)
        assert result["p50"] == 51
        assert result["p90"] == 91
        assert result["p95"] == 96
        assert "p99" in result
