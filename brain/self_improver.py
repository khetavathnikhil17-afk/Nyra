"""
Self-Improvement Orchestrator — Feeds reflection results into all learning systems.

Automatically routes reflection outputs to the Learning Engine, Memory Manager,
Relationship Manager, Preference Store, Knowledge Graph, Pattern Detector,
False Memory Prevention, and Confidence Scorer.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Dict, List, Optional

from brain.interfaces import (
    BrainResponse,
    Context,
    PipelineResult,
    ReflectionResult,
)

logger = logging.getLogger("nyra.brain.self_improver")


class SelfImprover:
    """Orchestrates self-improvement by feeding reflection results into all subsystems."""

    def __init__(
        self,
        learning_engine: Optional[Any] = None,
        memory_manager: Optional[Any] = None,
        relationship_manager: Optional[Any] = None,
        preference_store: Optional[Any] = None,
        knowledge_graph: Optional[Any] = None,
        pattern_detector: Optional[Any] = None,
        false_memory_prevention: Optional[Any] = None,
        confidence_scorer: Optional[Any] = None,
    ) -> None:
        self._learning_engine = learning_engine
        self._memory_manager = memory_manager
        self._relationship_manager = relationship_manager
        self._preference_store = preference_store
        self._knowledge_graph = knowledge_graph
        self._pattern_detector = pattern_detector
        self._false_memory_prevention = false_memory_prevention
        self._confidence_scorer = confidence_scorer

    async def process_reflection(
        self,
        user_id: str,
        result: PipelineResult,
    ) -> Dict[str, Any]:
        """Process a reflection result and feed it into all subsystems."""
        reflection = result.reflection
        if reflection is None:
            return {}

        tasks: List[asyncio.Task] = []

        if self._learning_engine is not None:
            tasks.append(
                asyncio.create_task(
                    self._feed_learning_engine(user_id, result, reflection)
                )
            )

        if self._memory_manager is not None:
            tasks.append(
                asyncio.create_task(
                    self._feed_memory_manager(user_id, result, reflection)
                )
            )

        if self._relationship_manager is not None:
            tasks.append(
                asyncio.create_task(
                    self._feed_relationship_manager(
                        user_id, result, reflection
                    )
                )
            )

        if self._preference_store is not None:
            tasks.append(
                asyncio.create_task(
                    self._feed_preference_store(user_id, result, reflection)
                )
            )

        if self._knowledge_graph is not None:
            tasks.append(
                asyncio.create_task(
                    self._feed_knowledge_graph(user_id, result, reflection)
                )
            )

        if self._pattern_detector is not None:
            tasks.append(
                asyncio.create_task(
                    self._feed_pattern_detector(user_id, result, reflection)
                )
            )

        if self._false_memory_prevention is not None:
            tasks.append(
                asyncio.create_task(
                    self._feed_false_memory_prevention(
                        user_id, result, reflection
                    )
                )
            )

        if self._confidence_scorer is not None:
            tasks.append(
                asyncio.create_task(
                    self._feed_confidence_scorer(user_id, result, reflection)
                )
            )

        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

        return self._build_summary(reflection)

    async def _feed_learning_engine(
        self,
        user_id: str,
        result: PipelineResult,
        reflection: ReflectionResult,
    ) -> None:
        """Feed reflection into the learning engine."""
        try:
            if self._learning_engine is None:
                return

            experience_summary = reflection.conversation_summary or result.response.primary_text or ""

            if hasattr(self._learning_engine, "record_experience"):
                await self._learning_engine.record_experience(
                    user_id=user_id,
                    conversation_id=result.context.user_id,
                    summary=experience_summary[:200],
                    tools_used=list(result.context.tool_outputs.keys()) if result.context.tool_outputs else [],
                    tools_succeeded=[],
                    tools_failed=[],
                    user_sentiment=result.context.input_analysis.sentiment.value,
                )

            if hasattr(self._learning_engine, "learn_from_experience"):
                await self._learning_engine.learn_from_experience(user_id)

            for suggestion in reflection.learning_recommendations:
                logger.info("Learning recommendation for %s: %s", user_id, suggestion)

        except Exception as exc:
            logger.warning("Learning engine integration failed: %s", exc)

    async def _feed_memory_manager(
        self,
        user_id: str,
        result: PipelineResult,
        reflection: ReflectionResult,
    ) -> None:
        """Feed reflection into the memory manager."""
        try:
            if self._memory_manager is None:
                return

            if reflection.should_store_memory and reflection.memory_content:
                if hasattr(self._memory_manager, "add"):
                    await self._memory_manager.add(
                        user_id=user_id,
                        content=reflection.memory_content,
                        importance=reflection.importance_score,
                        category="conversation_reflection",
                    )

            if reflection.should_forget and reflection.forget_candidates:
                if hasattr(self._memory_manager, "delete"):
                    for candidate in reflection.forget_candidates[:3]:
                        logger.info(
                            "Forget candidate for %s: %s", user_id, candidate
                        )

        except Exception as exc:
            logger.warning("Memory manager integration failed: %s", exc)

    async def _feed_relationship_manager(
        self,
        user_id: str,
        result: PipelineResult,
        reflection: ReflectionResult,
    ) -> None:
        """Feed reflection into the relationship manager."""
        try:
            if self._relationship_manager is None:
                return

            changes = reflection.relationship_changes
            if changes:
                if hasattr(self._relationship_manager, "update_relationship"):
                    await self._relationship_manager.update_relationship(
                        user_id=user_id,
                        trust_change=changes.get("trust", 0.0),
                        attachment_change=changes.get("attachment", 0.0),
                        overall_impact=changes.get("overall", 0.0),
                    )

        except Exception as exc:
            logger.warning("Relationship manager integration failed: %s", exc)

    async def _feed_preference_store(
        self,
        user_id: str,
        result: PipelineResult,
        reflection: ReflectionResult,
    ) -> None:
        """Feed reflection into the preference store."""
        try:
            if self._preference_store is None:
                return

            if reflection.preferences_discovered:
                if hasattr(self._preference_store, "learn_preference"):
                    for pref in reflection.preferences_discovered:
                        await self._preference_store.learn_preference(
                            user_id=user_id,
                            category="conversation",
                            preference=pref,
                            confidence=reflection.success_score,
                        )

            if reflection.new_preference:
                logger.info("New preference discovered for %s", user_id)

        except Exception as exc:
            logger.warning("Preference store integration failed: %s", exc)

    async def _feed_knowledge_graph(
        self,
        user_id: str,
        result: PipelineResult,
        reflection: ReflectionResult,
    ) -> None:
        """Feed reflection into the knowledge graph."""
        try:
            if self._knowledge_graph is None:
                return

            for knowledge in reflection.knowledge_gained:
                if hasattr(self._knowledge_graph, "add_node"):
                    await self._knowledge_graph.add_node(
                        user_id=user_id,
                        content=knowledge,
                        source="reflection",
                    )

        except Exception as exc:
            logger.warning("Knowledge graph integration failed: %s", exc)

    async def _feed_pattern_detector(
        self,
        user_id: str,
        result: PipelineResult,
        reflection: ReflectionResult,
    ) -> None:
        """Feed reflection into the pattern detector."""
        try:
            if self._pattern_detector is None:
                return

            if reflection.recurring_mistakes:
                if hasattr(self._pattern_detector, "detect_patterns"):
                    await self._pattern_detector.detect_patterns(
                        user_id=user_id,
                        mistakes=reflection.recurring_mistakes,
                    )

        except Exception as exc:
            logger.warning("Pattern detector integration failed: %s", exc)

    async def _feed_false_memory_prevention(
        self,
        user_id: str,
        result: PipelineResult,
        reflection: ReflectionResult,
    ) -> None:
        """Feed reflection into false memory prevention."""
        try:
            if self._false_memory_prevention is None:
                return

            if reflection.hallucination_risk > 0.5:
                if hasattr(self._false_memory_prevention, "flag_risk"):
                    await self._false_memory_prevention.flag_risk(
                        user_id=user_id,
                        risk_level=reflection.hallucination_risk,
                        context=result.context,
                    )

        except Exception as exc:
            logger.warning("False memory prevention integration failed: %s", exc)

    async def _feed_confidence_scorer(
        self,
        user_id: str,
        result: PipelineResult,
        reflection: ReflectionResult,
    ) -> None:
        """Feed reflection into the confidence scorer."""
        try:
            if self._confidence_scorer is None:
                return

            if hasattr(self._confidence_scorer, "update_confidence"):
                await self._confidence_scorer.update_confidence(
                    user_id=user_id,
                    quality_scores=reflection.quality_scores,
                    success_score=reflection.success_score,
                    hallucination_risk=reflection.hallucination_risk,
                )

        except Exception as exc:
            logger.warning("Confidence scorer integration failed: %s", exc)

    def _build_summary(self, reflection: ReflectionResult) -> Dict[str, Any]:
        """Build a summary of the self-improvement processing."""
        return {
            "processed": True,
            "success_score": reflection.success_score,
            "mistakes_count": len(reflection.mistakes_detected),
            "knowledge_gained_count": len(reflection.knowledge_gained),
            "preferences_discovered_count": len(reflection.preferences_discovered),
            "memory_candidates_count": len(reflection.memory_candidates),
            "learning_recommendations_count": len(reflection.learning_recommendations),
            "recurring_mistakes_count": len(reflection.recurring_mistakes),
            "correction_priority": reflection.correction_priority,
            "should_store_memory": reflection.should_store_memory,
            "should_forget": reflection.should_forget,
            "hallucination_risk": reflection.hallucination_risk,
            "overall_quality": reflection.quality_scores.get("overall", 0.0),
        }