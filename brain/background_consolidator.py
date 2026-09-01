"""
Background Consolidator — Periodically consolidates duplicate memories,
strengthens important memories, archives weak memories, updates timeline,
updates relationship, refreshes preferences, and improves retrieval quality.

Runs as a background task after each pipeline execution.
"""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Any, Dict, List, Optional

from brain.interfaces import (
    BrainResponse,
    Context,
    ConversationAnalysis,
    ReflectionResult,
)
from brain.goal_orchestrator import GoalOrchestrator

logger = logging.getLogger("nyra.brain.background_consolidator")


class BackgroundConsolidator:
    """Periodically consolidates and optimizes long-term memory."""

    def __init__(
        self,
        memory_store: Optional[Any] = None,
        relationship_engine: Optional[Any] = None,
        timeline_engine: Optional[Any] = None,
        personal_history: Optional[Any] = None,
        routines: Optional[Any] = None,
        milestone_detector: Optional[Any] = None,
        memory_graph: Optional[Any] = None,
        goal_orchestrator: Optional[GoalOrchestrator] = None,
    ) -> None:
        self._memory_store = memory_store
        self._relationship_engine = relationship_engine
        self._timeline_engine = timeline_engine
        self._personal_history = personal_history
        self._routines = routines
        self._milestone_detector = milestone_detector
        self._memory_graph = memory_graph
        self._goal_orchestrator = goal_orchestrator
        self._last_consolidation: Dict[str, float] = {}
        self._consolidation_interval = 300.0  # 5 minutes

    async def consolidate(self, user_id: str) -> Dict[str, Any]:
        """Perform background consolidation for a user."""
        now = time.time()
        last = self._last_consolidation.get(user_id, 0)
        if now - last < self._consolidation_interval:
            return {"skipped": True, "reason": "too_recent"}

        self._last_consolidation[user_id] = now

        results: Dict[str, Any] = {}

        if self._memory_store is not None:
            results["memory_consolidation"] = await self._consolidate_memories(user_id)

        if self._relationship_engine is not None:
            results["relationship_check"] = await self._check_relationship_health(user_id)

        if self._timeline_engine is not None:
            results["timeline_update"] = await self._update_timeline(user_id)

        if self._personal_history is not None:
            results["history_refresh"] = await self._refresh_history(user_id)

        if self._routines is not None:
            results["routine_check"] = await self._check_routines(user_id)

        if self._milestone_detector is not None:
            results["milestone_check"] = await self._check_milestones(user_id)

        if self._memory_graph is not None:
            results["graph_build"] = await self._rebuild_graph(user_id)

        if self._goal_orchestrator is not None:
            results["goal_processing"] = await self._process_goals(user_id)

        return results

    async def schedule_consolidation(self, user_id: str) -> None:
        """Schedule background consolidation for a user."""
        async def _run() -> None:
            try:
                await asyncio.sleep(1.0)
                await self.consolidate(user_id)
            except Exception as exc:
                logger.warning("Background consolidation failed: %s", exc)

        asyncio.create_task(_run())

    async def process_analysis(
        self,
        user_id: str,
        analysis: ConversationAnalysis,
        response: Optional[BrainResponse] = None,
    ) -> Dict[str, Any]:
        """Process a conversation analysis for consolidation."""
        results: Dict[str, Any] = {}

        if self._timeline_engine is not None:
            event_ids = await self._timeline_engine.add_events_from_analysis(
                user_id, analysis.user_message
            )
            results["timeline_events_added"] = len(event_ids)

            if event_ids:
                events = await self._timeline_engine.get_events(user_id, limit=10)
                if self._milestone_detector is not None:
                    milestones = await self._milestone_detector.detect_milestones(
                        user_id, events
                    )
                    results["milestones_detected"] = len(milestones)

        if self._personal_history is not None:
            history = await self._personal_history.update_history(user_id, analysis)
            results["history_updated"] = True

        if self._routines is not None:
            routines = await self._routines.detect_routines(user_id, analysis)
            results["routines_detected"] = len(routines)

        if self._relationship_engine is not None:
            metrics = await self._relationship_engine.update_relationship(
                user_id, analysis, response,
            )
            results["relationship_updated"] = True
            results["trust_level"] = metrics.trust

        if self._memory_graph is not None:
            links = await self._memory_graph.auto_link_conversation(
                user_id, analysis, [], [],
            )
            results["links_created"] = len(links)

        if self._goal_orchestrator is not None:
            goal_results = await self._goal_orchestrator.process_conversation(
                user_id=user_id,
                conversation_analysis=analysis,
                response=response,
            )
            results["goal_processing"] = goal_results

        return results

    async def _consolidate_memories(self, user_id: str) -> Dict[str, Any]:
        """Consolidate duplicate memories and archive weak ones."""
        results = {"duplicates_merged": 0, "archived": 0}

        if self._memory_store is not None:
            if hasattr(self._memory_store, "consolidate"):
                mem_results = await self._memory_store.consolidate(user_id)
                if isinstance(mem_results, list):
                    results["duplicates_merged"] = len(mem_results)

        return results

    async def _check_relationship_health(self, user_id: str) -> Dict[str, Any]:
        """Check relationship health for a user."""
        if self._relationship_engine is not None:
            metrics = await self._relationship_engine.get_relationship(user_id)
            return {
                "trust": metrics.trust,
                "phase": metrics.relationship_phase,
                "conversation_count": metrics.conversation_count,
            }
        return {}

    async def _update_timeline(self, user_id: str) -> Dict[str, Any]:
        """Update timeline chapters."""
        if self._timeline_engine is not None:
            chapters = await self._timeline_engine.update_chapters(user_id)
            return {"chapters": len(chapters)}
        return {}

    async def _refresh_history(self, user_id: str) -> Dict[str, Any]:
        """Refresh personal history."""
        if self._personal_history is not None:
            history = await self._personal_history.get_history(user_id)
            return {"last_updated": history.last_updated}
        return {}

    async def _check_routines(self, user_id: str) -> Dict[str, Any]:
        """Check for routine changes."""
        if self._routines is not None:
            changes = await self._routines.detect_changes(user_id)
            return {"changes_detected": len(changes)}
        return {}

    async def _check_milestones(self, user_id: str) -> Dict[str, Any]:
        """Check for milestone opportunities."""
        if self._milestone_detector is not None:
            opportunities = await self._milestone_detector.generate_celebration_opportunities(
                user_id
            )
            return {"celebration_opportunities": len(opportunities)}
        return {}

    async def _rebuild_graph(self, user_id: str) -> Dict[str, Any]:
        """Rebuild the memory graph for a user."""
        if self._memory_graph is not None:
            graph = await self._memory_graph.build_graph(user_id)
            return {"nodes": graph["node_count"], "edges": graph["edge_count"]}
        return {}

    async def _process_goals(self, user_id: str) -> Dict[str, Any]:
        """Run goal background processing."""
        if self._goal_orchestrator is not None:
            return await self._goal_orchestrator.run_background_tasks(user_id)
        return {}