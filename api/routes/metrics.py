"""
Metrics Routes — Prometheus /metrics endpoint and performance dashboard.
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, PlainTextResponse

router = APIRouter(tags=["metrics"])


@router.get("/metrics", response_class=PlainTextResponse)
async def metrics_endpoint(request: Request) -> PlainTextResponse:
    """Prometheus metrics endpoint."""
    collector = getattr(request.app.state, "metrics_collector", None)
    if not collector:
        return PlainTextResponse(
            "# Metrics collector not initialized\n",
            status_code=503,
        )

    content = collector.render_metrics()
    return PlainTextResponse(
        content,
        media_type="text/plain; version=0.0.4; charset=utf-8",
    )


@router.get("/performance")
async def performance_endpoint(request: Request) -> JSONResponse:
    """Performance metrics endpoint with per-stage pipeline latency."""
    collector = getattr(request.app.state, "metrics_collector", None)
    if not collector:
        return JSONResponse(
            {"error": "Metrics collector not initialized"},
            status_code=503,
        )

    stats = collector.get_stats()
    dashboard = collector.get_dashboard_data()

    return JSONResponse(
        {
            "pipeline_latency": {
                "total_avg_ms": stats.get("pipeline_avg_ms", 0),
                "stages": {
                    "input_analysis_ms": stats.get("stage_input_analysis_ms", 0),
                    "context_building_ms": stats.get("stage_context_building_ms", 0),
                    "emotion_fetch_ms": stats.get("stage_emotion_fetch_ms", 0),
                    "goal_fetch_ms": stats.get("stage_goal_fetch_ms", 0),
                    "conversation_analysis_ms": stats.get(
                        "stage_conversation_analysis_ms", 0
                    ),
                    "reasoning_ms": stats.get("stage_reasoning_ms", 0),
                    "planning_ms": stats.get("stage_planning_ms", 0),
                    "tool_execution_ms": stats.get("stage_tool_execution_ms", 0),
                    "response_composition_ms": stats.get(
                        "stage_response_composition_ms", 0
                    ),
                    "reflection_ms": stats.get("stage_reflection_ms", 0),
                    "memory_storage_ms": stats.get("stage_memory_storage_ms", 0),
                    "emotion_update_ms": stats.get("stage_emotion_update_ms", 0),
                    "personality_update_ms": stats.get(
                        "stage_personality_update_ms", 0
                    ),
                    "long_conversation_ms": stats.get(
                        "stage_long_conversation_ms", 0
                    ),
                    "personality_guidance_ms": stats.get(
                        "stage_personality_guidance_ms", 0
                    ),
                },
            },
            "dashboard": dashboard,
            "uptime_seconds": stats.get("uptime_seconds", 0),
        }
    )
