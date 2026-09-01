# Known Limitations — Nyra Core v1.0

## Test-Ordering Flaky Test

`test_memory_retrieval.py::TestRetrievalQuality::test_embedding_vs_keyword_comparison`
- Passes when run in isolation (42/42 in its file)
- May fail when run in full suite due to in-memory embedding cache pollution from other test files
- **Impact**: None — the retrieval code is correct; this is a test isolation issue
- **Fix**: Run with `pytest tests/test_memory_retrieval.py` for deterministic results, or add embedding cache reset to conftest

## City Name Extraction

`Planner.create_plan()` does not reliably extract city names from user messages into tool parameters.
- **Example**: "What's the weather in London?" produces `tool_name=get_weather, city=What` instead of `city=London`
- **Impact**: Tool parameters may need post-processing by the calling code
- **Status**: Documented in test (`test_planner_extracts_city`)

## Emotion Evaluation Memory Integration Metric

`emotion/evaluation.py` `memory_integration` metric is a placeholder that mirrors the `consistency` score.
- **Impact**: The metric does not measure actual memory-emotion integration quality
- **Fix**: Implement real metric that evaluates how memories influence emotional state and vice versa

## Security Test Environment

Security integration tests require the test environment to have:
- No prior rate limiting state (handled by `reset_rate_limiter` fixture)
- No prior threat detection state (handled by `reset_threat_detector` fixture)
- Properly initialized security services via `init_security_services()`

## Rate Limiting in Production

The rate limiter uses in-memory storage by default. For production:
- Configure Redis-backed rate limiting via `redis_url` parameter
- Rate limits persist across server restarts only with Redis

## EmotionEngine State Reference

`EmotionEngine.get_snapshot()` returns a live reference to the internal state, not a copy.
- Mutating the returned snapshot will affect the engine's state
- Use `copy.deepcopy()` if you need an independent snapshot

## RelationshipPhase Ordering

`RelationshipPhase` enum values cannot be compared with `>=`/`<=` operators directly.
- Use `list(RelationshipPhase).index(phase)` for ordinal comparison
- Or compare `.value` attributes explicitly
