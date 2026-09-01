from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from config.settings import get_settings
from config.logging import setup_logging
from api.middleware import (
    RequestLoggingMiddleware,
    SecurityHeadersMiddleware,
    ThreatDetectionMiddleware,
    RateLimitMiddleware,
    CSRFMiddleware,
    ResponseCompressionMiddleware,
)
from database.engine import init_db, close_db
from api.routes import health, auth, agents, brain, memory, voice, personality
from api.routes import admin, metrics
import logging


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()
    logger = logging.getLogger("nyra.startup")
    settings = get_settings()

    logger.info("Starting Nyra v%s (%s)", settings.APP_VERSION, settings.ENVIRONMENT)
    await init_db()
    logger.info("Database initialized")

    # Initialize security services (with Redis-backed state when available)
    from api.auth import init_security_services
    token_manager, audit_logger, rate_limiter = init_security_services(
        redis_url=settings.REDIS_URL,
    )
    app.state.token_manager = token_manager
    app.state.audit_logger = audit_logger
    app.state.rate_limiter = rate_limiter
    logger.info("Security services initialized (redis=%s)", bool(settings.REDIS_URL))

    # Initialize platform services
    from services.cache_service import CacheService
    from services.background_tasks import BackgroundTaskService

    cache = CacheService(
        redis_url=settings.REDIS_URL or None,
        default_ttl_seconds=300,
    )
    await cache.initialize()
    app.state.cache_service = cache
    logger.info("Cache service initialized (redis=%s)", cache.has_redis)

    bg_tasks = BackgroundTaskService(
        max_concurrent=settings.MAX_CONCURRENT_TASKS,
    )
    await bg_tasks.initialize()
    app.state.background_tasks = bg_tasks
    logger.info("Background task service initialized")

    # Register default background task handlers
    async def _noop_handler(payload):
        return {"status": "completed"}

    bg_tasks.register_handler("memory.consolidation", _noop_handler)
    bg_tasks.register_handler("reflection.run", _noop_handler)
    bg_tasks.register_handler("analytics.generate", _noop_handler)
    bg_tasks.register_handler("notification.send", _noop_handler)
    bg_tasks.register_handler("cleanup.run", _noop_handler)

    # Initialize observability stack
    from observability.ai_tracing import AITracer
    from observability.memory_metrics import MemoryMetricsCollector
    from observability.tool_metrics import ToolMetricsCollector
    from observability.health_checks import (
        HealthCheckRegistry,
        default_database_check,
        default_cache_check,
    )
    from observability.metrics_collector import MetricsCollector
    from observability.diagnostics import DiagnosticsCollector
    from observability.graceful_shutdown import GracefulShutdownManager
    from observability.startup_banner import print_startup_banner

    ai_tracer = AITracer()
    memory_metrics = MemoryMetricsCollector()
    tool_metrics = ToolMetricsCollector()
    health_registry = HealthCheckRegistry()

    health_registry.register("database", default_database_check, critical=True)
    health_registry.register("cache", default_cache_check, critical=False)

    # Initialize metrics collector
    metrics_collector = MetricsCollector(
        ai_tracer=ai_tracer,
        memory_metrics=memory_metrics,
        tool_metrics=tool_metrics,
        health_registry=health_registry,
    )

    # Initialize diagnostics collector
    diagnostics_collector = DiagnosticsCollector()

    # Initialize graceful shutdown manager
    shutdown_manager = GracefulShutdownManager()

    app.state.ai_tracer = ai_tracer
    app.state.memory_metrics = memory_metrics
    app.state.tool_metrics = tool_metrics
    app.state.health_registry = health_registry
    app.state.metrics_collector = metrics_collector
    app.state.diagnostics_collector = diagnostics_collector
    app.state.shutdown_manager = shutdown_manager

    # Register shutdown hooks
    async def _shutdown_bg_tasks():
        await bg_tasks.shutdown()

    async def _shutdown_cache():
        await cache.shutdown()

    async def _shutdown_db():
        await close_db()

    async def _shutdown_redis():
        from api.auth import get_redis_store
        store = get_redis_store()
        if store:
            await store.shutdown()

    shutdown_manager.register("background_tasks", _shutdown_bg_tasks, priority=10.0)
    shutdown_manager.register("cache", _shutdown_cache, priority=20.0)
    shutdown_manager.register("redis", _shutdown_redis, priority=30.0)
    shutdown_manager.register("database", _shutdown_db, priority=40.0)

    logger.info(
        "Observability stack initialized (ai_tracing=on, metrics=on, health_checks=%d)",
        len(health_registry.get_check_names()),
    )

    # Print startup banner
    print_startup_banner(
        version=settings.APP_VERSION,
        environment=settings.ENVIRONMENT,
        db_ok=True,
        redis_ok=bool(settings.REDIS_URL),
        modules=["auth", "brain", "memory", "voice", "personality", "admin", "metrics"],
    )

    yield

    # Graceful shutdown
    from observability.startup_banner import print_shutdown_banner
    print_shutdown_banner(version=settings.APP_VERSION)

    await shutdown_manager.shutdown(timeout=30.0)
    logger.info("Shutdown complete")


app = FastAPI(
    title=get_settings().APP_NAME,
    version=get_settings().APP_VERSION,
    lifespan=lifespan,
    docs_url="/docs" if get_settings().DEBUG else None,
    redoc_url="/redoc" if get_settings().DEBUG else None,
)

# ─── CORS Middleware (outermost after security headers) ─────────────────────
settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=settings.CORS_ALLOW_CREDENTIALS,
    allow_methods=settings.CORS_ALLOW_METHODS,
    allow_headers=settings.CORS_ALLOW_HEADERS,
    expose_headers=["X-Request-ID", "X-RateLimit-Limit", "X-RateLimit-Remaining"],
    max_age=600,
)

# ─── Security Middleware (order matters: outermost runs first) ─────────────
app.add_middleware(CSRFMiddleware)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(ThreatDetectionMiddleware)
app.add_middleware(RateLimitMiddleware)
app.add_middleware(RequestLoggingMiddleware)
app.add_middleware(ResponseCompressionMiddleware)

# ─── Routers ─────────────────────────────────────────────────────────────────
app.include_router(health.router)
app.include_router(metrics.router)
app.include_router(auth.router)
app.include_router(agents.router)
app.include_router(brain.router)
app.include_router(memory.router)
app.include_router(voice.router)
app.include_router(personality.router)
app.include_router(admin.router)
