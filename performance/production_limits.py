"""
Production Limits — Configurable resource limits for production deployment.

All limits are configurable via environment variables with sensible defaults.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field


def _env_int(key: str, default: int) -> int:
    """Get integer from environment variable."""
    val = os.environ.get(key)
    return int(val) if val is not None else default


def _env_float(key: str, default: float) -> float:
    """Get float from environment variable."""
    val = os.environ.get(key)
    return float(val) if val is not None else default


@dataclass(frozen=True)
class ProductionLimits:
    """Configurable production limits."""

    # ── API Limits ───────────────────────────────────────────────────────
    max_concurrent_requests: int = field(
        default_factory=lambda: _env_int("NYRA_MAX_CONCURRENT_REQUESTS", 1000)
    )
    max_request_body_size_mb: int = field(
        default_factory=lambda: _env_int("NYRA_MAX_REQUEST_BODY_MB", 50)
    )
    request_timeout_seconds: float = field(
        default_factory=lambda: _env_float("NYRA_REQUEST_TIMEOUT", 120.0)
    )

    # ── Conversation Limits ──────────────────────────────────────────────
    max_concurrent_conversations: int = field(
        default_factory=lambda: _env_int("NYRA_MAX_CONCURRENT_CONVERSATIONS", 500)
    )
    max_conversation_history: int = field(
        default_factory=lambda: _env_int("NYRA_MAX_CONVERSATION_HISTORY", 100)
    )
    max_message_length: int = field(
        default_factory=lambda: _env_int("NYRA_MAX_MESSAGE_LENGTH", 10000)
    )

    # ── WebSocket Limits ─────────────────────────────────────────────────
    max_websocket_sessions: int = field(
        default_factory=lambda: _env_int("NYRA_MAX_WEBSOCKET_SESSIONS", 500)
    )
    websocket_heartbeat_interval: float = field(
        default_factory=lambda: _env_float("NYRA_WS_HEARTBEAT_INTERVAL", 30.0)
    )
    websocket_idle_timeout: float = field(
        default_factory=lambda: _env_float("NYRA_WS_IDLE_TIMEOUT", 300.0)
    )

    # ── Memory Limits ────────────────────────────────────────────────────
    max_memory_cache_items: int = field(
        default_factory=lambda: _env_int("NYRA_MAX_MEMORY_CACHE_ITEMS", 10000)
    )
    max_user_memories: int = field(
        default_factory=lambda: _env_int("NYRA_MAX_USER_MEMORIES", 5000)
    )
    memory_ttl_seconds: int = field(
        default_factory=lambda: _env_int("NYRA_MEMORY_TTL_SECONDS", 3600)
    )

    # ── Cache Limits ─────────────────────────────────────────────────────
    max_cache_items: int = field(
        default_factory=lambda: _env_int("NYRA_MAX_CACHE_ITEMS", 50000)
    )
    cache_default_ttl: int = field(
        default_factory=lambda: _env_int("NYRA_CACHE_DEFAULT_TTL", 300)
    )
    cache_max_ttl: int = field(
        default_factory=lambda: _env_int("NYRA_CACHE_MAX_TTL", 86400)
    )

    # ── Background Worker Limits ─────────────────────────────────────────
    max_background_workers: int = field(
        default_factory=lambda: _env_int("NYRA_MAX_BACKGROUND_WORKERS", 10)
    )
    max_background_queue_size: int = field(
        default_factory=lambda: _env_int("NYRA_MAX_BG_QUEUE_SIZE", 1000)
    )
    background_task_timeout: float = field(
        default_factory=lambda: _env_float("NYRA_BG_TASK_TIMEOUT", 300.0)
    )

    # ── Rate Limits ──────────────────────────────────────────────────────
    api_rate_limit_per_minute: int = field(
        default_factory=lambda: _env_int("NYRA_API_RATE_LIMIT", 60)
    )
    auth_rate_limit_per_minute: int = field(
        default_factory=lambda: _env_int("NYRA_AUTH_RATE_LIMIT", 10)
    )
    ai_rate_limit_per_minute: int = field(
        default_factory=lambda: _env_int("NYRA_AI_RATE_LIMIT", 30)
    )

    # ── File Upload Limits ───────────────────────────────────────────────
    max_upload_size_mb: int = field(
        default_factory=lambda: _env_int("NYRA_MAX_UPLOAD_SIZE_MB", 50)
    )
    max_uploads_per_user: int = field(
        default_factory=lambda: _env_int("NYRA_MAX_UPLOADS_PER_USER", 100)
    )

    # ── AI Pipeline Limits ───────────────────────────────────────────────
    ai_pipeline_timeout: float = field(
        default_factory=lambda: _env_float("NYRA_AI_PIPELINE_TIMEOUT", 60.0)
    )
    max_tool_executions_per_turn: int = field(
        default_factory=lambda: _env_int("NYRA_MAX_TOOLS_PER_TURN", 5)
    )
    max_tokens_per_response: int = field(
        default_factory=lambda: _env_int("NYRA_MAX_TOKENS_RESPONSE", 4096)
    )

    # ── Database Limits ──────────────────────────────────────────────────
    db_pool_size: int = field(
        default_factory=lambda: _env_int("NYRA_DB_POOL_SIZE", 20)
    )
    db_max_overflow: int = field(
        default_factory=lambda: _env_int("NYRA_DB_MAX_OVERFLOW", 10)
    )
    db_pool_timeout: int = field(
        default_factory=lambda: _env_int("NYRA_DB_POOL_TIMEOUT", 30)
    )

    # ── Monitoring Limits ────────────────────────────────────────────────
    max_metrics_retention: int = field(
        default_factory=lambda: _env_int("NYRA_MAX_METRICS_RETENTION", 10000)
    )
    max_slow_queries: int = field(
        default_factory=lambda: _env_int("NYRA_MAX_SLOW_QUERIES", 1000)
    )
    slow_query_threshold_ms: float = field(
        default_factory=lambda: _env_float("NYRA_SLOW_QUERY_THRESHOLD_MS", 200.0)
    )


# Singleton instance
_limits: ProductionLimits | None = None


def get_limits() -> ProductionLimits:
    """Get the production limits singleton."""
    global _limits
    if _limits is None:
        _limits = ProductionLimits()
    return _limits
