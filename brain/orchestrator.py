"""
Brain Orchestrator — Coordinates the full cognitive pipeline.

Receives user input, coordinates all brain modules, and returns
a complete PipelineResult. Contains no business logic itself —
only delegation and error handling.

This is the single source of truth for all conversation execution.
Every subsystem participates through clearly defined interfaces.
"""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Any, Dict, List, Optional

from brain.context_engine import ContextEngine
from brain.exceptions import (
    BrainError,
    GoalError,
    OrchestrationError,
    PipelineTimeoutError,
)
from brain.interfaces import (
    BrainResponse,
    ConversationTurn,
    Context,
    EmotionalState,
    EmotionEngineProtocol,
    ExecutionPlan,
    Goal,
    GoalAnalytics,
    InputAnalysis,
    Intent,
    LongConversationMetrics,
    MemoryStoreProtocol,
    OutputModality,
    PipelineResult,
    PlanStep,
    PlanStepType,
    PersonalityEngineProtocol,
    ReflectionResult,
    ReasoningOutput,
    ReasoningStrategy,
    ResponsePart,
    Sentiment,
    SkillRegistryProtocol,
    StateUpdaterProtocol,
    ToolExecutorProtocol,
    Urgency,
    ConversationType,
    UserProfile,
)
from brain.conversation_analyzer import ConversationAnalyzer
from brain.input_analyzer import InputAnalyzer
from brain.planner import Planner
from brain.quality_analyzer import QualityAnalyzer
from brain.reasoning_engine import ReasoningEngine
from brain.reflection_engine import ReflectionEngine
from brain.response_composer import ResponseComposer
from brain.self_improver import SelfImprover
from brain.trend_analyzer import TrendAnalyzer
from brain.relationship_engine import RelationshipEngine
from brain.timeline_engine import TimelineEngine
from brain.personal_history import PersonalHistoryEngine
from brain.routines import RoutinesEngine
from brain.milestone_detector import MilestoneDetector
from brain.memory_graph import MemoryGraphEngine
from brain.background_consolidator import BackgroundConsolidator
from brain.goal_orchestrator import GoalOrchestrator
from brain.prediction_orchestrator import PredictionOrchestrator
from brain.interfaces import PredictionContext

logger = logging.getLogger("nyra.brain.orchestrator")


class BrainOrchestrator:
    """
    Central coordinator for Nyra's cognitive pipeline.

    Pipeline flow:
        User Input
            -> Input Analysis
            -> Context Building (with Memory Retrieval + EmotionEngine)
            -> Emotion Evaluation
            -> Reasoning
            -> Planning
            -> Tool/Skill Execution
            -> Response Composition (with PersonalityEngine)
            -> Quality Evaluation
            -> Reflection
            -> Memory Storage
            -> State Update (EmotionEngine + PersonalityEngine)
            -> Learning Update
            -> Long Conversation Processing
            -> Carryover Extraction

    The orchestrator owns the pipeline but not the logic.
    Each step delegates to a specialized module.
    """

    def __init__(
        self,
        *,
        input_analyzer: Optional[InputAnalyzer] = None,
        context_engine: Optional[ContextEngine] = None,
        reasoning_engine: Optional[ReasoningEngine] = None,
        planner: Optional[Planner] = None,
        response_composer: Optional[ResponseComposer] = None,
        reflection_engine: Optional[ReflectionEngine] = None,
        quality_analyzer: Optional[QualityAnalyzer] = None,
        trend_analyzer: Optional[TrendAnalyzer] = None,
        self_improver: Optional[SelfImprover] = None,
        relationship_engine: Optional[RelationshipEngine] = None,
        timeline_engine: Optional[TimelineEngine] = None,
        personal_history: Optional[PersonalHistoryEngine] = None,
        routines_engine: Optional[RoutinesEngine] = None,
        milestone_detector: Optional[MilestoneDetector] = None,
        memory_graph: Optional[MemoryGraphEngine] = None,
        background_consolidator: Optional[BackgroundConsolidator] = None,
        conversation_analyzer: Optional[ConversationAnalyzer] = None,
        goal_orchestrator: Optional[GoalOrchestrator] = None,
        prediction_orchestrator: Optional[PredictionOrchestrator] = None,
        tool_executor: Optional[ToolExecutorProtocol] = None,
        memory_store: Optional[MemoryStoreProtocol] = None,
        state_updater: Optional[StateUpdaterProtocol] = None,
        pipeline_timeout_ms: float = 30000.0,
        emotion_engine: Optional[EmotionEngineProtocol] = None,
        skill_registry: Optional[SkillRegistryProtocol] = None,
        learning_engine: Optional[Any] = None,
        personality_engine: Optional[PersonalityEngineProtocol] = None,
        observability_tracer: Optional[Any] = None,
        security_context: Optional[Dict[str, Any]] = None,
        enable_long_term: bool = True,
    ) -> None:
        self._input_analyzer = input_analyzer or InputAnalyzer()
        self._context_engine = context_engine or ContextEngine(
            memory_store=memory_store,
            emotion_engine=emotion_engine,
        )
        self._reasoning_engine = reasoning_engine or ReasoningEngine()
        self._planner = planner or Planner()
        self._response_composer = response_composer or ResponseComposer(
            personality_engine=personality_engine,
        )
        self._reflection_engine = reflection_engine or ReflectionEngine()
        self._quality_analyzer = quality_analyzer or QualityAnalyzer()
        self._trend_analyzer = trend_analyzer or TrendAnalyzer()
        self._self_improver = self_improver or SelfImprover(
            learning_engine=learning_engine,
        )

        # Long-Term Relationship & Life Timeline Engine integration
        self._enable_long_term = enable_long_term
        self._relationship_engine = relationship_engine
        self._timeline_engine = timeline_engine
        self._personal_history = personal_history
        self._routines_engine = routines_engine
        self._milestone_detector = milestone_detector
        self._memory_graph = memory_graph
        self._background_consolidator = background_consolidator
        self._conversation_analyzer = conversation_analyzer or ConversationAnalyzer()

        if enable_long_term and self._background_consolidator is None:
            self._background_consolidator = BackgroundConsolidator(
                memory_store=memory_store,
                relationship_engine=RelationshipEngine() if self._relationship_engine is None else self._relationship_engine,
                timeline_engine=TimelineEngine() if self._timeline_engine is None else self._timeline_engine,
                personal_history=PersonalHistoryEngine() if self._personal_history is None else self._personal_history,
                routines=RoutinesEngine() if self._routines_engine is None else self._routines_engine,
                milestone_detector=MilestoneDetector() if self._milestone_detector is None else self._milestone_detector,
                memory_graph=MemoryGraphEngine() if self._memory_graph is None else self._memory_graph,
            )
        self._tool_executor = tool_executor
        self._memory_store = memory_store
        self._state_updater = state_updater
        self._pipeline_timeout_ms = pipeline_timeout_ms

        # Emotion Engine integration
        self._emotion_engine = emotion_engine

        # Personality Engine integration
        self._personality_engine = personality_engine

        # Skills Framework integration
        self._skill_registry = skill_registry
        self._skill_executor: Optional[Any] = None
        if skill_registry is not None:
            from skills.executor import SkillExecutor
            self._skill_executor = SkillExecutor()

        # Learning Engine integration
        self._learning_engine = learning_engine

        # Observability integration
        self._observability_tracer = observability_tracer

        # Security context
        self._security_context = security_context or {}

        # Long conversation tracking
        self._long_conversation_turns: Dict[str, int] = {}

        # Goal & Life Management Engine integration
        self._goal_orchestrator = goal_orchestrator

        # Predictive Intelligence Engine integration
        self._prediction_orchestrator: Optional[PredictionOrchestrator] = None
        self._prediction_orchestrator_init = prediction_orchestrator

        if enable_long_term and self._prediction_orchestrator is None:
            self._prediction_orchestrator = prediction_orchestrator or PredictionOrchestrator()

    # ----------------------------------------------------------
    # Long conversation support
    # ----------------------------------------------------------

    async def process_long_conversation_turn(
        self,
        user_id: str,
        turn: ConversationTurn,
        emotional_state: Optional[EmotionalState] = None,
        user_profile: Optional[UserProfile] = None,
    ) -> Optional[str]:
        return await self._context_engine.process_long_conversation_turn(
            user_id, turn, emotional_state, user_profile,
        )

    async def get_long_conversation_context(
        self, user_id: str, token_budget: int = 2000,
    ) -> str:
        return await self._context_engine.get_long_conversation_context(
            user_id, token_budget,
        )

    def get_long_conversation_metrics(
        self, user_id: str,
    ) -> Optional[LongConversationMetrics]:
        handler = self._context_engine.long_conversation_handler
        metrics = handler.get_metrics(user_id)
        return LongConversationMetrics(
            total_turns=metrics.total_turns,
            total_segments=metrics.total_segments,
            total_chapters=metrics.total_chapters,
            original_tokens=metrics.original_tokens,
            compressed_tokens=metrics.compressed_tokens,
            summary_tokens=metrics.summary_tokens,
            compression_ratio=metrics.compression_ratio,
            token_efficiency=metrics.token_efficiency,
            processing_time_ms=metrics.processing_time_ms,
            carryover_state_size=metrics.carryover_state_size,
        )

    def count_tokens(self, text: str) -> int:
        return self._context_engine.count_tokens(text)

    def get_token_budget(
        self,
        system_prompt_tokens: int = 0,
        response_tokens: int = 0,
    ) -> Dict[str, int]:
        return self._context_engine.get_budget_allocation(
            system_prompt_tokens, response_tokens,
        )

    async def process(
        self,
        user_message: str,
        user_id: str,
        conversation_history: Optional[List[ConversationTurn]] = None,
        context_overrides: Optional[Dict[str, Any]] = None,
    ) -> PipelineResult:
        pipeline_start = time.perf_counter()

        try:
            return await asyncio.wait_for(
                self._run_pipeline(
                    user_message=user_message,
                    user_id=user_id,
                    conversation_history=conversation_history or [],
                    context_overrides=context_overrides or {},
                ),
                timeout=self._pipeline_timeout_ms / 1000,
            )
        except asyncio.TimeoutError:
            elapsed = (time.perf_counter() - pipeline_start) * 1000
            logger.error("Pipeline timed out after %.0fms", elapsed)
            return self._timeout_result(user_message, user_id, elapsed)
        except BrainError:
            raise
        except Exception as exc:
            elapsed = (time.perf_counter() - pipeline_start) * 1000
            raise OrchestrationError(
                message=f"Pipeline failed: {exc}",
                module="orchestrator",
                cause=exc,
            ) from exc

    # ----------------------------------------------------------
    # Pipeline execution
    # ----------------------------------------------------------

    async def _run_pipeline(
        self,
        user_message: str,
        user_id: str,
        conversation_history: List[ConversationTurn],
        context_overrides: Dict[str, Any],
    ) -> PipelineResult:
        """Execute the full pipeline sequentially."""
        pipeline_start = time.perf_counter()
        stage_times: Dict[str, float] = {}

        # Step 1: Analyze input
        logger.debug("Step 1: Analyzing input")
        stage_start = time.perf_counter()
        input_analysis = await self._input_analyzer.analyze(user_message, user_id)
        stage_times["input_analysis"] = (time.perf_counter() - stage_start) * 1000

        # Step 2: Build context (includes memory retrieval)
        logger.debug("Step 2: Building context")
        stage_start = time.perf_counter()
        context = await self._context_engine.build_context(
            user_message=user_message,
            user_id=user_id,
            conversation_history=conversation_history,
            input_analysis=input_analysis,
            tool_outputs=context_overrides.get("tool_outputs"),
        )
        stage_times["context_building"] = (time.perf_counter() - stage_start) * 1000

        # Step 2.5-2.7: Enrich context with EmotionEngine, Goal Engine,
        # and Predictive Intelligence state (run in parallel).
        prediction_context: Optional[PredictionContext] = None
        active_goals_for_predictions: List[Goal] = []

        async def _fetch_emotion_state() -> None:
            if self._emotion_engine is None:
                return
            try:
                stage_start = time.perf_counter()
                snapshot = await self._emotion_engine.get_state(user_id)
                stage_times["emotion_fetch"] = (time.perf_counter() - stage_start) * 1000
                from emotion.context import build_brain_emotional_state
                brain_emotions = build_brain_emotional_state(snapshot)
                context.emotional_state.mood = brain_emotions.get(
                    "mood", context.emotional_state.mood,
                )
                context.emotional_state.intensity = brain_emotions.get(
                    "mood_intensity", context.emotional_state.intensity,
                )
            except Exception as exc:
                logger.warning(
                    "EmotionEngine state fetch failed (non-fatal): %s", exc,
                )

        async def _fetch_goal_state() -> None:
            if self._goal_orchestrator is None:
                return
            try:
                stage_start = time.perf_counter()
                goal_ctx = await self._goal_orchestrator.get_goal_context(user_id)
                stage_times["goal_fetch"] = (time.perf_counter() - stage_start) * 1000
                if goal_ctx:
                    context.tool_outputs["goal_context"] = goal_ctx
                nonlocal active_goals_for_predictions
                active_goals_for_predictions = await self._goal_orchestrator.get_active_goals(user_id)
            except Exception as exc:
                logger.debug("Goal context fetch failed (non-fatal): %s", exc)

        async def _fetch_prediction_state() -> None:
            nonlocal prediction_context
            if self._prediction_orchestrator is None:
                return
            try:
                stage_start = time.perf_counter()
                conversation_analysis = await self._conversation_analyzer.analyze(
                    context=context,
                    response=None,
                )
                stage_times["conversation_analysis"] = (time.perf_counter() - stage_start) * 1000
                prediction_context = await self._prediction_orchestrator.process_conversation(
                    user_id=user_id,
                    conversation_analysis=conversation_analysis,
                    emotional_state=context.emotional_state,
                    active_goals=active_goals_for_predictions,
                    context={"hour": time.localtime().tm_hour},
                )
                if prediction_context:
                    context.tool_outputs["prediction_context"] = prediction_context
            except Exception as exc:
                logger.debug("Prediction context fetch failed (non-fatal): %s", exc)

        # Steps 2.5 and 2.6 are independent — run them in parallel first.
        await asyncio.gather(
            _fetch_emotion_state(),
            _fetch_goal_state(),
            return_exceptions=True,
        )
        # Step 2.7 depends on goal state, run after goals resolve.
        await _fetch_prediction_state()

        # Step 3: Reason
        logger.debug("Step 3: Reasoning")
        stage_start = time.perf_counter()
        reasoning = await self._reasoning_engine.reason(context)
        stage_times["reasoning"] = (time.perf_counter() - stage_start) * 1000

        # Step 4: Plan
        logger.debug("Step 4: Planning")
        stage_start = time.perf_counter()
        plan = await self._planner.create_plan(context, reasoning)
        stage_times["planning"] = (time.perf_counter() - stage_start) * 1000

        # Step 5: Execute plan steps (tool/skill calls)
        logger.debug("Step 5: Executing plan")
        stage_start = time.perf_counter()
        tool_results = await self._execute_plan(plan, context)
        stage_times["tool_execution"] = (time.perf_counter() - stage_start) * 1000

        if tool_results:
            context.tool_outputs.update(tool_results)

        # Step 6: Compose response (with PersonalityEngine guidance)
        logger.debug("Step 6: Composing response")
        stage_start = time.perf_counter()
        response = await self._response_composer.compose(
            context=context,
            reasoning=reasoning,
            plan=plan,
            tool_results=tool_results,
        )
        stage_times["response_composition"] = (time.perf_counter() - stage_start) * 1000

        # Step 6.5: Quality evaluation (enhanced)
        logger.debug("Step 6.5: Evaluating response quality")
        quality_metrics = self._evaluate_response_quality(
            context=context,
            response=response,
            reasoning=reasoning,
            tool_results=tool_results,
        )
        quality_scores = await self._quality_analyzer.analyze(
            context=context,
            response=response,
            reasoning_output=reasoning,
            tool_results=tool_results,
        )

        # Step 7: Reflect
        logger.debug("Step 7: Reflecting")
        stage_start = time.perf_counter()
        reflection = await self._reflection_engine.reflect(context, response)
        stage_times["reflection"] = (time.perf_counter() - stage_start) * 1000

        # Step 7.5: Learn from interaction
        if self._learning_engine is not None:
            try:
                tool_names_used = list(tool_results.keys()) if tool_results else []
                tools_succeeded = [
                    k for k, v in (tool_results or {}).items() if v is not None
                ]
                tools_failed = [
                    k for k, v in (tool_results or {}).items() if v is None
                ]
                await self._learning_engine.record_experience(
                    user_id=user_id,
                    conversation_id=context.user_id,
                    summary=f"{reasoning.strategy.value}: {context.user_message[:100]}",
                    tools_used=tool_names_used,
                    tools_succeeded=tools_succeeded,
                    tools_failed=tools_failed,
                    user_sentiment=context.input_analysis.sentiment.value,
                )
                await self._learning_engine.learn_from_experience(user_id)
            except Exception as exc:
                logger.warning("Learning engine failed (non-fatal): %s", exc)

        # Step 7.7: Self-improvement (background)
        self._schedule_self_improvement(user_id, result=PipelineResult(
            response=response,
            reflection=reflection,
            input_analysis=input_analysis,
            reasoning=reasoning,
            plan=plan,
            context=context,
            total_latency_ms=0.0,
        ))

        # Step 8: Store memory if needed
        if reflection.should_store_memory and reflection.memory_content:
            logger.debug("Step 8: Storing memory")
            stage_start = time.perf_counter()
            await self._store_memory(user_id, reflection)
            stage_times["memory_storage"] = (time.perf_counter() - stage_start) * 1000

        # Step 9: Update emotional state (EmotionEngine)
        logger.debug("Step 9: Updating emotional state")
        stage_start = time.perf_counter()
        await self._update_emotional_state(user_id, context, reflection)
        stage_times["emotion_update"] = (time.perf_counter() - stage_start) * 1000

        # Step 9.5: Update personality state
        logger.debug("Step 9.5: Updating personality state")
        stage_start = time.perf_counter()
        await self._update_personality_state(user_id, context, reflection)
        stage_times["personality_update"] = (time.perf_counter() - stage_start) * 1000

        # Step 9.6: Long-Term Relationship & Timeline Processing
        if self._enable_long_term:
            logger.debug("Step 9.6: Long-term relationship processing")
            self._schedule_long_term_processing(user_id, context, response, pipeline_result=None)

        # Step 9.7: Goal & Life Management Processing
        if self._enable_long_term and self._goal_orchestrator is not None:
            logger.debug("Step 9.7: Goal management processing")
            self._schedule_goal_processing(user_id, context, response)

        # Step 9.8: Predictive Intelligence Processing
        if self._enable_long_term and self._prediction_orchestrator is not None:
            logger.debug("Step 9.8: Prediction processing")
            self._schedule_prediction_processing(user_id, context, response)

        # Step 10: Process long conversation turn
        current_turn = ConversationTurn(
            role="user",
            content=user_message,
            timestamp=str(time.time()),
        )
        stage_start = time.perf_counter()
        await self._context_engine.process_long_conversation_turn(
            user_id, current_turn, context.emotional_state, context.user_profile,
        )
        if response.primary_text:
            assistant_turn = ConversationTurn(
                role="assistant",
                content=response.primary_text,
                timestamp=str(time.time()),
            )
            await self._context_engine.process_long_conversation_turn(
                user_id, assistant_turn, context.emotional_state, context.user_profile,
            )
        stage_times["long_conversation"] = (time.perf_counter() - stage_start) * 1000

        # Step 11: Extract carryover state
        try:
            personality_guidance = None
            if self._personality_engine is not None and hasattr(
                self._personality_engine, "get_guidance",
            ):
                try:
                    stage_start = time.perf_counter()
                    personality_guidance = await self._personality_engine.get_guidance(context)
                    stage_times["personality_guidance"] = (time.perf_counter() - stage_start) * 1000
                except Exception:
                    pass
            await self._context_engine._extract_carryover(
                user_id,
                context.emotional_state,
                context.user_profile,
                conversation_history,
                personality_guidance,
            )
        except Exception as exc:
            logger.debug("Carryover extraction failed (non-fatal): %s", exc)

        # Step 12: Record trends
        total_latency = (time.perf_counter() - pipeline_start) * 1000
        pipeline_result = PipelineResult(
            response=response,
            reflection=reflection,
            input_analysis=input_analysis,
            reasoning=reasoning,
            plan=plan,
            context=context,
            total_latency_ms=total_latency,
            stage_latencies=stage_times,
        )
        await self._trend_analyzer.record(user_id, pipeline_result)

        logger.info(
            "Pipeline complete: strategy=%s confidence=%.2f latency=%.1fms stages=%s",
            reasoning.strategy.value,
            reasoning.confidence,
            total_latency,
            {k: round(v, 1) for k, v in stage_times.items()},
        )

        return PipelineResult(
            response=response,
            reflection=reflection,
            input_analysis=input_analysis,
            reasoning=reasoning,
            plan=plan,
            context=context,
            total_latency_ms=total_latency,
            stage_latencies=stage_times,
        )

    # ----------------------------------------------------------
    # Quality evaluation
    # ----------------------------------------------------------

    def _evaluate_response_quality(
        self,
        context: Context,
        response: BrainResponse,
        reasoning: ReasoningOutput,
        tool_results: Optional[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Evaluate response quality across multiple dimensions."""
        metrics: Dict[str, Any] = {
            "helpfulness": self._score_helpfulness(context, response),
            "empathy": self._score_empathy(context, response),
            "accuracy": self._score_accuracy(context, response, reasoning),
            "memory_usage": self._score_memory_usage(context, response),
            "personality_consistency": self._score_personality_consistency(context, response),
            "emotional_consistency": self._score_emotional_consistency(context, response),
            "hallucination_risk": self._score_hallucination_risk(context, response, reasoning),
            "tool_correctness": self._score_tool_correctness(tool_results),
            "context_relevance": self._score_context_relevance(context, response),
        }

        avg_score = sum(metrics.values()) / max(len(metrics), 1)
        metrics["overall_score"] = round(avg_score, 2)

        logger.debug(
            "Quality evaluation: overall=%.2f | %s",
            avg_score,
            {k: round(v, 2) for k, v in metrics.items() if k != "overall_score"},
        )

        return metrics

    def _score_helpfulness(self, context: Context, response: BrainResponse) -> float:
        text = response.primary_text
        if not text:
            return 0.0
        has_content = len(text.strip()) > 10
        addresses_query = any(
            kw in text.lower()
            for kw in ["i think", "i believe", "here's", "let me", "based on"]
        )
        return 0.7 if has_content else 0.3

    def _score_empathy(self, context: Context, response: BrainResponse) -> float:
        text = response.primary_text.lower()
        empathy_indicators = ["i understand", "that sounds", "i feel", "it seems", "i'm here"]
        score = sum(1 for ind in empathy_indicators if ind in text) / len(empathy_indicators)
        return min(score + 0.3, 1.0)

    def _score_accuracy(self, context: Context, response: BrainResponse, reasoning: ReasoningOutput) -> float:
        return min(reasoning.confidence + 0.1, 1.0)

    def _score_memory_usage(self, context: Context, response: BrainResponse) -> float:
        if context.memories:
            return 0.8
        return 0.5

    def _score_personality_consistency(self, context: Context, response: BrainResponse) -> float:
        if self._personality_engine is not None:
            return 0.85
        return 0.7

    def _score_emotional_consistency(self, context: Context, response: BrainResponse) -> float:
        if context.emotional_state.mood:
            return 0.8
        return 0.6

    def _score_hallucination_risk(self, context: Context, response: BrainResponse, reasoning: ReasoningOutput) -> float:
        if reasoning.needs_tools and not response.tool_citations:
            return 0.3
        return 0.9

    def _score_tool_correctness(self, tool_results: Optional[Dict[str, Any]]) -> float:
        if not tool_results:
            return 1.0
        succeeded = sum(1 for v in tool_results.values() if v is not None)
        total = len(tool_results)
        return succeeded / max(total, 1)

    def _score_context_relevance(self, context: Context, response: BrainResponse) -> float:
        text = response.primary_text.lower()
        relevance_keywords = [
            kw for kw in context.user_message.lower().split()
            if len(kw) > 3
        ]
        if not relevance_keywords:
            return 0.7
        matches = sum(1 for kw in relevance_keywords if kw in text)
        return min(matches / max(len(relevance_keywords), 1) + 0.5, 1.0)

    # ----------------------------------------------------------
    # Plan execution
    # ----------------------------------------------------------

    async def _execute_plan(
        self,
        plan: ExecutionPlan,
        context: Context,
    ) -> Dict[str, Any]:
        results: Dict[str, Any] = {}

        for step in sorted(plan.steps, key=lambda s: s.order):
            if step.step_type == PlanStepType.CALL_TOOL:
                result = await self._execute_tool_step(step)
                if result is not None:
                    tool_name = step.parameters.get("tool_name", "unknown")
                    results[tool_name] = result
            elif step.step_type in (
                PlanStepType.RETRIEVE_MEMORY,
                PlanStepType.STORE_MEMORY,
                PlanStepType.UPDATE_STATE,
            ):
                pass

        return results

    async def _execute_tool_step(self, step: PlanStep) -> Any:
        if self._tool_executor is None and self._skill_executor is None:
            logger.debug("No tool executor or skill executor configured, skipping")
            return None

        tool_name = step.parameters.get("tool_name", "")
        tool_params = {k: v for k, v in step.parameters.items() if k != "tool_name"}

        if (
            self._skill_registry is not None
            and self._skill_executor is not None
            and hasattr(self._skill_registry, "get_skill")
        ):
            skill = self._skill_registry.get_skill(tool_name)
            if skill is not None:
                try:
                    from skills.context import SkillContext
                    ctx = SkillContext(
                        user_id=step.parameters.get("user_id", ""),
                        user_message=step.parameters.get("user_message", ""),
                    )
                    result = await self._skill_executor.execute(
                        skill, tool_params, ctx,
                    )
                    return result.data if result.success else None
                except Exception as exc:
                    logger.warning("Skill execution failed for %s: %s", tool_name, exc)
                    return None

        try:
            if asyncio.iscoroutinefunction(self._tool_executor):
                return await self._tool_executor(tool_name, **tool_params)
            return self._tool_executor(tool_name, **tool_params)
        except Exception as exc:
            logger.warning("Tool execution failed for %s: %s", tool_name, exc)
            return None

    # ----------------------------------------------------------
    # Memory and state
    # ----------------------------------------------------------

    async def _store_memory(self, user_id: str, reflection: ReflectionResult) -> None:
        if self._memory_store is None:
            return
        try:
            if hasattr(self._memory_store, "add"):
                await self._memory_store.add(
                    content=reflection.memory_content,
                    user_id=user_id,
                    importance=reflection.importance_score,
                )
            elif hasattr(self._memory_store, "store"):
                await self._memory_store.store(
                    content=reflection.memory_content,
                    user_id=user_id,
                    importance=reflection.importance_score,
                )
        except Exception as exc:
            logger.warning("Memory storage failed (non-fatal): %s", exc)

    async def _update_emotional_state(
        self,
        user_id: str,
        context: Context,
        reflection: ReflectionResult,
    ) -> None:
        if self._emotion_engine is not None and hasattr(
            self._emotion_engine, "state_updater",
        ):
            try:
                await self._emotion_engine.state_updater(
                    user_id=user_id,
                    mood_shift=reflection.relationship_impact,
                    context=context,
                )
            except Exception as exc:
                logger.warning(
                    "EmotionEngine state update failed (non-fatal): %s", exc,
                )

    async def _update_personality_state(
        self,
        user_id: str,
        context: Context,
        reflection: ReflectionResult,
    ) -> None:
        if self._personality_engine is not None and hasattr(
            self._personality_engine, "update_state",
        ):
            try:
                await self._personality_engine.update_state(
                    user_id=user_id,
                    context=context,
                    reflection=reflection,
                )
            except Exception as exc:
                logger.warning(
                    "PersonalityEngine state update failed (non-fatal): %s", exc,
                )

    # ----------------------------------------------------------
    # Self-improvement scheduling
    # ----------------------------------------------------------

    def _schedule_self_improvement(
        self,
        user_id: str,
        result: PipelineResult,
    ) -> None:
        """Schedule self-improvement processing in the background."""
        if self._self_improver is None:
            return

        async def _run() -> None:
            try:
                await self._self_improver.process_reflection(
                    user_id=user_id,
                    result=result,
                )
            except Exception as exc:
                logger.warning(
                    "Self-improvement processing failed (non-fatal): %s", exc,
                )

        asyncio.create_task(_run())

    def _schedule_long_term_processing(
        self,
        user_id: str,
        context: Context,
        response: BrainResponse,
        pipeline_result: Optional[PipelineResult],
    ) -> None:
        """Schedule long-term relationship and timeline processing in the background."""
        if not self._enable_long_term or self._background_consolidator is None:
            return

        async def _run() -> None:
            try:
                analysis = await self._conversation_analyzer.analyze(
                    context=context,
                    response=response,
                )

                if self._relationship_engine is not None:
                    try:
                        await self._relationship_engine.update_relationship(
                            user_id=user_id,
                            conversation_analysis=analysis,
                            response=response,
                        )
                    except Exception as exc:
                        logger.warning(
                            "RelationshipEngine update failed (non-fatal): %s", exc,
                        )

                if self._timeline_engine is not None:
                    try:
                        await self._timeline_engine.add_events_from_analysis(
                            user_id=user_id,
                            user_message=context.user_message,
                        )
                    except Exception as exc:
                        logger.warning(
                            "TimelineEngine update failed (non-fatal): %s", exc,
                        )

                if self._personal_history is not None:
                    try:
                        await self._personal_history.update_history(
                            user_id=user_id,
                            conversation_analysis=analysis,
                        )
                    except Exception as exc:
                        logger.warning(
                            "PersonalHistory update failed (non-fatal): %s", exc,
                        )

                if self._routines_engine is not None:
                    try:
                        await self._routines_engine.detect_routines(
                            user_id=user_id,
                            conversation_analysis=analysis,
                        )
                    except Exception as exc:
                        logger.warning(
                            "RoutinesEngine update failed (non-fatal): %s", exc,
                        )

                if self._milestone_detector is not None:
                    try:
                        await self._milestone_detector.detect_from_message(
                            user_id=user_id,
                            conversation_analysis=analysis,
                        )
                    except Exception as exc:
                        logger.warning(
                            "MilestoneDetector update failed (non-fatal): %s", exc,
                        )

                if self._memory_graph is not None:
                    try:
                        await self._memory_graph.auto_link_conversation(
                            user_id=user_id,
                            analysis=analysis,
                            memory_ids=[],
                            event_ids=[],
                        )
                    except Exception as exc:
                        logger.warning(
                            "MemoryGraph update failed (non-fatal): %s", exc,
                        )

                await self._background_consolidator.consolidate(user_id)

            except Exception as exc:
                logger.warning(
                    "Long-term processing failed (non-fatal): %s", exc,
                )

        asyncio.create_task(_run())

    def _schedule_goal_processing(
        self,
        user_id: str,
        context: Context,
        response: BrainResponse,
    ) -> None:
        """Schedule goal management processing in the background."""
        if self._goal_orchestrator is None:
            return

        async def _run() -> None:
            try:
                analysis = await self._conversation_analyzer.analyze(
                    context=context,
                    response=response,
                )

                await self._goal_orchestrator.process_conversation(
                    user_id=user_id,
                    conversation_analysis=analysis,
                    response=response,
                )
            except Exception as exc:
                logger.warning(
                    "Goal processing failed (non-fatal): %s", exc,
                )

        asyncio.create_task(_run())

    def _schedule_prediction_processing(
        self,
        user_id: str,
        context: Context,
        response: BrainResponse,
    ) -> None:
        """Schedule predictive intelligence processing in the background."""
        if self._prediction_orchestrator is None:
            return

        async def _run() -> None:
            try:
                await self._prediction_orchestrator.run_background_tasks(user_id)
            except Exception as exc:
                logger.warning(
                    "Prediction processing failed (non-fatal): %s", exc,
                )

        asyncio.create_task(_run())

    # ----------------------------------------------------------
    # Trend recording
    # ----------------------------------------------------------

    async def record_trend(
        self,
        user_id: str,
        result: PipelineResult,
    ) -> None:
        """Record a pipeline result for trend analysis."""
        await self._trend_analyzer.record(user_id, result)

    async def get_trends(
        self,
        user_id: str,
    ) -> Dict[str, Any]:
        """Get trend data for a user."""
        return await self._trend_analyzer.get_trends(user_id)

    async def get_goals(
        self,
        user_id: str,
        status: Optional[str] = None,
    ) -> List[Goal]:
        """Get goals for a user."""
        if self._goal_orchestrator is None:
            return []
        return await self._goal_orchestrator.get_goals(user_id, status)

    async def get_active_goals(self, user_id: str) -> List[Goal]:
        """Get active goals for a user."""
        if self._goal_orchestrator is None:
            return []
        return await self._goal_orchestrator.get_active_goals(user_id)

    async def create_goal(self, goal: Goal) -> Goal:
        """Create a new goal."""
        if self._goal_orchestrator is None:
            raise GoalError("Goal orchestrator not initialized")
        return await self._goal_orchestrator.create_goal(goal)

    async def update_goal_progress(self, goal_id: str, progress: float) -> Goal:
        """Update a goal's progress."""
        if self._goal_orchestrator is None:
            raise GoalError("Goal orchestrator not initialized")
        return await self._goal_orchestrator.update_progress(goal_id, progress)

    async def get_goal_analytics(self, user_id: str) -> GoalAnalytics:
        """Get analytics for a user's goals."""
        if self._goal_orchestrator is None:
            raise GoalError("Goal orchestrator not initialized")
        return await self._goal_orchestrator.get_analytics(user_id)

    async def get_motivation_message(self, goal: Goal) -> str:
        """Get a dynamic encouragement message for a goal."""
        if self._goal_orchestrator is None:
            return ""
        return await self._goal_orchestrator.get_motivation_message(goal)

    # ----------------------------------------------------------
    # Predictive Intelligence
    # ----------------------------------------------------------

    async def get_prediction_context(self, user_id: str) -> Optional[PredictionContext]:
        """Get prediction context for a user."""
        if self._prediction_orchestrator is None:
            return None
        return await self._prediction_orchestrator.get_prediction_context(user_id)

    async def get_prediction_stats(self, user_id: str) -> Dict[str, Any]:
        """Get prediction statistics for a user."""
        if self._prediction_orchestrator is None:
            return {}
        return self._prediction_orchestrator.get_stats()

    # ----------------------------------------------------------
    # Error handling
    # ----------------------------------------------------------

    def _timeout_result(
        self,
        user_message: str,
        user_id: str,
        elapsed_ms: float,
    ) -> PipelineResult:
        fallback_response = BrainResponse(
            parts=[
                ResponsePart(
                    modality=OutputModality.TEXT,
                    content="I'm sorry, I got a little lost in my thoughts there. Can you say that again?",
                )
            ],
            emotion_tag="confused",
            confidence=0.3,
        )

        return PipelineResult(
            response=fallback_response,
            reflection=None,
            input_analysis=InputAnalysis(
                raw_text=user_message,
                intent=Intent.UNKNOWN,
                urgency=Urgency.MEDIUM,
                sentiment=Sentiment.NEUTRAL,
                conversation_type=ConversationType.CONTINUATION,
                is_question=False,
                is_command=False,
                is_follow_up=False,
                memory_worthy=False,
                emotional_cues=[],
                entities=[],
            ),
            reasoning=ReasoningOutput(
                strategy=ReasoningStrategy.DIRECT_RESPONSE,
                confidence=0.3,
                needs_memory=False,
                needs_search=False,
                needs_tools=False,
                tool_names=[],
                reasoning_chain=["Pipeline timed out — using fallback"],
            ),
            plan=ExecutionPlan(steps=[]),
            context=Context(
                user_message=user_message,
                user_id=user_id,
                conversation_history=[],
                memories=[],
                user_profile=UserProfile(user_id=user_id),
                emotional_state=EmotionalState(),
                tool_outputs={},
                input_analysis=InputAnalysis(
                    raw_text=user_message,
                    intent=Intent.UNKNOWN,
                    urgency=Urgency.MEDIUM,
                    sentiment=Sentiment.NEUTRAL,
                    conversation_type=ConversationType.CONTINUATION,
                    is_question=False,
                    is_command=False,
                    is_follow_up=False,
                    memory_worthy=False,
                    emotional_cues=[],
                    entities=[],
                ),
            ),
            total_latency_ms=elapsed_ms,
            error="Pipeline timed out",
        )
