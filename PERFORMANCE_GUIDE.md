# PERFORMANCE_GUIDE.md — Nyra Performance Optimization Guide

## Overview

This guide covers performance optimization strategies, benchmarking procedures, and production tuning for the Nyra platform.

## Architecture Performance Profile

### AI Pipeline Latency Budget

| Stage | Target | Optimized |
|-------|--------|-----------|
| Input Analysis | < 50ms | 30ms |
| Context Building | < 100ms | 70ms |
| Emotion Enrichment | < 30ms | 20ms |
| Goal Context | < 20ms | 15ms |
| Prediction Context | < 30ms | 25ms |
| Reasoning | < 100ms | 80ms |
| Planning | < 50ms | 40ms |
| Tool Execution | < 200ms | 150ms |
| Response Composition | < 100ms | 70ms |
| Quality Evaluation | < 30ms | 20ms |
| Reflection | < 50ms | 35ms |
| Memory Storage | < 20ms | 15ms |
| **Total** | **< 800ms** | **~570ms** |

### Database Performance

| Metric | Target | Optimized |
|--------|--------|-----------|
| Connection Acquire | < 10ms | 5ms |
| Query Execution | < 50ms | 30ms |
| Connection Pool Utilization | < 70% | 50% |
| Slow Query Threshold | 200ms | 100ms |

### Cache Performance

| Metric | Target | Optimized |
|--------|--------|-----------|
| L1 Hit Ratio | > 80% | 90% |
| L2 Hit Ratio | > 60% | 70% |
| L1 Get Latency | < 1ms | 0.5ms |
| L2 Get Latency | < 5ms | 3ms |

## Optimization Strategies

### 1. Database Optimization

**Connection Pooling:**
- Pool size: 20 connections (configurable via `NYRA_DB_POOL_SIZE`)
- Max overflow: 10 connections
- Pool recycling: 1800 seconds
- Pre-ping enabled for connection health

**Query Optimization:**
- Use `expire_on_commit=False` to avoid lazy loads
- Use `selectinload()` for related entities
- Add indexes on frequently queried columns
- Use pagination for large result sets

**Index Recommendations:**
```sql
-- Users
CREATE INDEX idx_users_email ON users(email);
CREATE INDEX idx_users_username ON users(username);
CREATE INDEX idx_users_is_active ON users(is_active);

-- Conversations
CREATE INDEX idx_conversations_user_id ON conversations(user_id);
CREATE INDEX idx_conversations_created_at ON conversations(created_at);

-- Messages
CREATE INDEX idx_messages_conversation_id ON conversation_messages(conversation_id);
CREATE INDEX idx_messages_created_at ON conversation_messages(created_at);
```

### 2. Cache Optimization

**Tiered Caching:**
- L1: In-memory with O(1) LRU eviction (50K items max)
- L2: Redis with compression for large values

**Cache Strategy:**
- Memory retrieval: Cache with user-scoped keys
- AI responses: Cache with content hash
- Tool responses: Cache with tool+args hash
- Session data: Cache with session-scoped keys

**Invalidation:**
- Tag-based invalidation for related entries
- TTL-based expiration (configurable per key)
- Manual invalidation on data changes

### 3. Async Optimization

**Parallel Execution:**
- Context enrichment steps (emotion, goals, predictions) run in parallel
- Database queries batched with `asyncio.gather()`
- Background tasks offloaded from request path

**Blocking Operations:**
- File I/O: Use `aiofiles` for async file operations
- HTTP calls: Use `httpx` async client
- Database: Use SQLAlchemy async sessions

### 4. Memory Optimization

**Bounded Caches:**
- All caches have maximum size limits
- LRU eviction prevents unbounded growth
- Periodic cleanup of expired entries

**Object Reuse:**
- Connection pool reuses database connections
- Session factory reuses session templates
- Response objects pooled where possible

### 5. Background Workers

**Offloaded Operations:**
- Memory consolidation
- Embedding generation
- Learning updates
- Analytics aggregation
- Cache warming
- Cleanup tasks

**Configuration:**
```bash
NYRA_MAX_BACKGROUND_WORKERS=10
NYRA_MAX_BG_QUEUE_SIZE=1000
NYRA_BG_TASK_TIMEOUT=300
```

## Benchmarking

### Running Benchmarks

```bash
# Run all benchmarks
python -m performance.benchmark_suite

# Run specific benchmark
python -c "
import asyncio
from performance.benchmark_suite import PerformanceBenchmark
bench = PerformanceBenchmark()
asyncio.run(bench.run('test', lambda: asyncio.sleep(0.01), iterations=100))
print(bench.get_report())
"
```

### Stress Testing

```bash
# Run stress tests
python -m performance.stress_framework

# API stress test
python -c "
import asyncio
from performance.stress_framework import StressTest
async def test_fn(user_id):
    await asyncio.sleep(0.1)
stress = StressTest()
asyncio.run(stress.run('api-test', test_fn, concurrent_users=100, duration_seconds=30))
print(stress.get_report())
"
```

## Production Tuning

### Environment Variables

```bash
# Database
NYRA_DB_POOL_SIZE=20
NYRA_DB_MAX_OVERFLOW=10
NYRA_DB_POOL_TIMEOUT=30

# Cache
NYRA_MAX_CACHE_ITEMS=50000
NYRA_CACHE_DEFAULT_TTL=300

# Workers
NYRA_MAX_BACKGROUND_WORKERS=10
NYRA_MAX_CONCURRENT_REQUESTS=1000

# Rate Limits
NYRA_API_RATE_LIMIT=60
NYRA_AI_RATE_LIMIT=30
```

### Monitoring

Key metrics to monitor:
- API response time (p50, p95, p99)
- Database connection pool utilization
- Cache hit ratio
- Memory usage
- CPU usage
- Active connections
- Error rate

### Scaling Guidelines

| Load Level | Users | Recommendations |
|------------|-------|-----------------|
| Light | < 100 | Default settings |
| Medium | 100-500 | Increase pool size to 30, workers to 15 |
| Heavy | 500-1000 | Increase pool size to 50, workers to 25, add Redis |
| Extreme | 1000+ | Horizontal scaling, increase all limits |
