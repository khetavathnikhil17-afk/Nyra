from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from .adaptive_learning import InMemoryAdaptiveLearner
from .experience_manager import InMemoryExperienceManager
from .fact_validator import SimpleFactValidator
from .feedback_processor import InMemoryFeedbackProcessor
from .interfaces import (
    AdaptationType,
    Confidence,
    FeedbackRecord,
    FeedbackType,
    LearningExperience,
    LearningResult,
    LearningSource,
    LearningState,
    KnowledgeNode,
    KnowledgeType,
    PatternType,
    ToolPerformance,
)
from .knowledge_graph import InMemoryKnowledgeGraph
from .pattern_detector import InMemoryPatternDetector
from .preference_learning import InMemoryPreferenceTracker

logger = logging.getLogger("nyra.learning.engine")


class LearningEngine:
    """Central coordinator for the knowledge/learning engine.

    Integrates: knowledge graph, fact validation, experience tracking,
    feedback processing, pattern detection, preference learning, and
    adaptive learning.
    """

    def __init__(self) -> None:
        self._knowledge_graph = InMemoryKnowledgeGraph()
        self._fact_validator = SimpleFactValidator(self._knowledge_graph)
        self._experience_manager = InMemoryExperienceManager()
        self._feedback_processor = InMemoryFeedbackProcessor(self._knowledge_graph)
        self._pattern_detector = InMemoryPatternDetector()
        self._preference_tracker = InMemoryPreferenceTracker(self._knowledge_graph)
        self._adaptive_learner = InMemoryAdaptiveLearner()
        self._states: Dict[str, LearningState] = {}

    @property
    def knowledge_graph(self) -> InMemoryKnowledgeGraph:
        return self._knowledge_graph

    @property
    def fact_validator(self) -> SimpleFactValidator:
        return self._fact_validator

    @property
    def experience_manager(self) -> InMemoryExperienceManager:
        return self._experience_manager

    @property
    def feedback_processor(self) -> InMemoryFeedbackProcessor:
        return self._feedback_processor

    @property
    def pattern_detector(self) -> InMemoryPatternDetector:
        return self._pattern_detector

    @property
    def preference_tracker(self) -> InMemoryPreferenceTracker:
        return self._preference_tracker

    @property
    def adaptive_learner(self) -> InMemoryAdaptiveLearner:
        return self._adaptive_learner

    def _get_state(self, user_id: str) -> LearningState:
        if user_id not in self._states:
            self._states[user_id] = LearningState(user_id=user_id)
        return self._states[user_id]

    async def record_experience(
        self,
        user_id: str,
        conversation_id: str,
        summary: str,
        tools_used: List[str] = None,
        tools_succeeded: List[str] = None,
        tools_failed: List[str] = None,
        user_sentiment: str = "neutral",
        duration_seconds: float = 0.0,
        message_count: int = 0,
        metadata: Dict[str, Any] = None,
    ) -> str:
        experience = LearningExperience(
            user_id=user_id,
            conversation_id=conversation_id,
            summary=summary,
            tools_used=tools_used or [],
            tools_succeeded=tools_succeeded or [],
            tools_failed=tools_failed or [],
            user_sentiment=user_sentiment,
            duration_seconds=duration_seconds,
            message_count=message_count,
            metadata=metadata or {},
        )
        exp_id = await self._experience_manager.record_experience(experience)
        state = self._get_state(user_id)
        state.total_experiences_recorded += 1
        state.last_learning_time = experience.created_at
        return exp_id

    async def learn_from_experience(self, user_id: str) -> LearningResult:
        result = LearningResult()
        experiences = await self._experience_manager.get_successful_patterns(user_id)
        if not experiences:
            return result
        patterns = await self._pattern_detector.detect_patterns(user_id, experiences)
        result.patterns_detected = len(patterns)
        state = self._get_state(user_id)
        state.total_patterns_detected += len(patterns)
        for tool in await self._get_distinct_tools(experiences):
            perf = await self._experience_manager.get_tool_performance(user_id, tool)
            if perf and perf.total_count >= 3:
                if perf.success_rate >= 0.8:
                    await self._preference_tracker.learn_preference(
                        user_id,
                        f"tool_{tool}",
                        "preferred",
                        Confidence.HIGH,
                    )
        return result

    async def process_feedback(self, feedback: FeedbackRecord) -> LearningResult:
        result = LearningResult()
        success = await self._feedback_processor.process_feedback(feedback)
        if success:
            result.feedback_processed = 1
            state = self._get_state(feedback.user_id)
            state.total_feedback_processed += 1
        if feedback.feedback_type == FeedbackType.CORRECTION:
            node = KnowledgeNode(
                user_id=feedback.user_id,
                knowledge_type=feedback.metadata.get("knowledge_type", KnowledgeType.FACT),
                subject=feedback.target_type or "user_stated",
                predicate=feedback.target_id or "correction",
                obj=feedback.corrected_value,
                confidence=feedback.confidence,
                source=LearningSource.EXPLICIT_FEEDBACK,
                tags=["corrected"],
            )
            await self._knowledge_graph.add_node(node)
            result.facts_learned = 1
            state.total_facts_learned += 1
        return result

    async def learn_fact(
        self,
        user_id: str,
        fact: str,
        knowledge_type: Any = None,
        source: LearningSource = LearningSource.IMPLICIT_OBSERVATION,
        confidence: Confidence = Confidence.MEDIUM,
        metadata: Dict[str, Any] = None,
    ) -> LearningResult:
        result = LearningResult()
        kt = knowledge_type or KnowledgeType.FACT
        node = KnowledgeNode(
            user_id=user_id,
            knowledge_type=kt,
            subject=user_id,
            predicate="stated",
            obj=fact,
            confidence=confidence,
            source=source,
            metadata=metadata or {},
        )
        node_id = await self._knowledge_graph.add_node(node)
        result.facts_learned = 1
        state = self._get_state(user_id)
        state.total_facts_learned += 1
        return result

    async def get_knowledge_context(
        self, user_id: str, query: str, limit: int = 10
    ) -> Dict[str, Any]:
        relevant_nodes = await self._knowledge_graph.search_nodes(user_id, query, limit)
        return {
            "facts": [
                {
                    "subject": n.subject,
                    "predicate": n.predicate,
                    "object": n.obj,
                    "confidence": n.confidence.value,
                    "source": n.source.value,
                }
                for n in relevant_nodes
            ],
            "total_facts": len(relevant_nodes),
        }

    async def get_learning_profile(self, user_id: str) -> Dict[str, Any]:
        state = self._get_state(user_id)
        kg_stats = await self._knowledge_graph.get_user_stats(user_id)
        exp_stats = await self._experience_manager.get_user_stats(user_id)
        fb_stats = await self._feedback_processor.get_user_stats(user_id)
        pat_stats = await self._pattern_detector.get_user_stats(user_id)
        pref_stats = await self._preference_tracker.get_user_stats(user_id)
        adapt_stats = await self._adaptive_learner.get_user_stats(user_id)
        return {
            "user_id": user_id,
            "state": {
                "total_facts_learned": state.total_facts_learned,
                "total_patterns_detected": state.total_patterns_detected,
                "total_feedback_processed": state.total_feedback_processed,
                "total_experiences_recorded": state.total_experiences_recorded,
            },
            "knowledge_graph": kg_stats,
            "experiences": exp_stats,
            "feedback": fb_stats,
            "patterns": pat_stats,
            "preferences": pref_stats,
            "adaptations": adapt_stats,
        }

    async def adapt_for_context(
        self, user_id: str, available_tools: List[str], context: Dict[str, Any]
    ) -> Dict[str, Any]:
        ranked_tools = await self._adaptive_learner.adapt_tool_selection(
            user_id, available_tools, context
        )
        style = await self._adaptive_learner.adapt_response_style(user_id, context)
        return {
            "tool_rankings": ranked_tools,
            "response_style": style,
        }

    async def record_tool_usage(
        self,
        user_id: str,
        tool_name: str,
        success: bool,
        execution_time_ms: float = 0.0,
    ) -> None:
        await self._adaptive_learner.record_tool_result(
            user_id, tool_name, success, execution_time_ms
        )

    async def get_tool_rankings(self, user_id: str) -> List[Dict[str, Any]]:
        rankings = await self._adaptive_learner.get_tool_rankings(user_id)
        return [
            {
                "tool_name": p.tool_name,
                "success_rate": p.success_rate,
                "total_uses": p.total_count,
                "avg_time_ms": p.avg_execution_time_ms,
            }
            for p in rankings
        ]

    async def get_patterns(
        self, user_id: str, pattern_type: Optional[PatternType] = None
    ) -> List[Dict[str, Any]]:
        patterns = await self._pattern_detector.get_active_patterns(user_id, pattern_type)
        return [
            {
                "id": p.id,
                "type": p.pattern_type.value,
                "description": p.description,
                "confidence": p.confidence.value,
                "sample_size": p.sample_size,
            }
            for p in patterns
        ]

    async def get_preferences(
        self, user_id: str, category: Optional[str] = None
    ) -> Dict[str, Any]:
        return await self._preference_tracker.get_preferences(user_id, category)

    async def learn_preference(
        self, user_id: str, category: str, preference: str
    ) -> str:
        return await self._preference_tracker.learn_preference(
            user_id, category, preference, Confidence.HIGH
        )

    async def initialize(self) -> None:
        logger.info("LearningEngine initialized")

    async def shutdown(self) -> None:
        logger.info("LearningEngine shutdown")

    async def _get_distinct_tools(self, experiences: List[LearningExperience]) -> List[str]:
        tools: set = set()
        for exp in experiences:
            tools.update(exp.tools_used)
        return list(tools)
