"""
Skills Framework — Execution Engine.

Handles skill execution with timeouts, retries, parallel
execution, dependency resolution, and execution tracing.
"""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Any, Callable, Dict, List, Optional, Set

from skills.base import BaseSkill
from skills.context import SkillContext
from skills.interfaces import (
    ExecutionMode,
    RetryPolicy,
    RetryStrategy,
    SkillMetadata,
    SkillTrace,
)
from skills.result import SkillError, SkillResult, SkillTimeoutError

logger = logging.getLogger("nyra.skills.executor")


class SkillExecutor:
    """
    Executes skills with full lifecycle management.

    Features:
    - Configurable timeouts
    - Retry with backoff strategies
    - Parallel execution
    - Dependency resolution
    - Execution tracing
    """

    def __init__(
        self,
        *,
        default_timeout_ms: float = 30000.0,
        max_concurrent: int = 10,
    ) -> None:
        self._default_timeout_ms = default_timeout_ms
        self._max_concurrent = max_concurrent
        self._semaphore = asyncio.Semaphore(max_concurrent)
        self._traces: List[SkillTrace] = []
        self._running: Dict[str, asyncio.Task] = {}

    async def execute(
        self,
        skill: BaseSkill,
        params: Dict[str, Any],
        context: SkillContext,
        *,
        timeout_ms: Optional[float] = None,
        retry_policy: Optional[RetryPolicy] = None,
    ) -> SkillResult:
        """
        Execute a single skill with timeout and retry.

        Args:
            skill: The skill to execute.
            params: Input parameters.
            context: Execution context.
            timeout_ms: Override skill's default timeout.
            retry_policy: Override skill's retry policy.

        Returns:
            SkillResult with success/failure and data.
        """
        meta = skill.metadata
        timeout = timeout_ms or meta.timeout_ms
        retries = retry_policy or meta.retry_policy

        trace = SkillTrace(
            skill_id=meta.id,
            started_at=time.time(),
            input_params=params,
        )

        attempt = 0
        max_attempts = retries.max_retries + 1 if retries.strategy != RetryStrategy.NONE else 1
        last_error: Optional[Exception] = None

        while attempt < max_attempts:
            try:
                result = await self._execute_with_timeout(
                    skill, params, context, timeout,
                )

                trace.completed_at = time.time()
                trace.duration_ms = (trace.completed_at - trace.started_at) * 1000
                trace.success = result.success
                trace.retry_count = attempt
                if isinstance(result.data, str):
                    trace.output_summary = result.data[:200]
                result.trace = trace
                self._traces.append(trace)

                return result

            except SkillTimeoutError as e:
                last_error = e
                trace.retry_count = attempt + 1
                logger.warning(
                    "Skill %s timed out (attempt %d/%d)",
                    meta.id, attempt + 1, max_attempts,
                )

            except Exception as e:
                last_error = e
                trace.retry_count = attempt + 1
                logger.warning(
                    "Skill %s failed (attempt %d/%d): %s",
                    meta.id, attempt + 1, max_attempts, e,
                )

            attempt += 1

            # Wait before retry
            if attempt < max_attempts:
                delay = self._compute_retry_delay(retries, attempt)
                await asyncio.sleep(delay / 1000.0)

        # All attempts failed
        trace.completed_at = time.time()
        trace.duration_ms = (trace.completed_at - trace.started_at) * 1000
        trace.success = False
        trace.error = str(last_error)
        self._traces.append(trace)

        return SkillResult.fail(
            f"Skill {meta.id} failed after {max_attempts} attempts: {last_error}",
            error_code="MAX_RETRIES_EXCEEDED",
        )

    async def execute_parallel(
        self,
        tasks: List[tuple],
        context: SkillContext,
    ) -> List[SkillResult]:
        """
        Execute multiple skills in parallel.

        Args:
            tasks: List of (skill, params) tuples.
            context: Shared execution context.

        Returns:
            List of SkillResults in the same order as input.
        """
        async def _run_one(
            skill: BaseSkill,
            params: Dict[str, Any],
        ) -> SkillResult:
            async with self._semaphore:
                return await self.execute(skill, params, context)

        coros = [_run_one(skill, params) for skill, params in tasks]
        results = await asyncio.gather(*coros, return_exceptions=False)
        return list(results)

    async def execute_pipeline(
        self,
        steps: List[tuple],
        context: SkillContext,
    ) -> List[SkillResult]:
        """
        Execute skills in sequence, where each step can
        use outputs from previous steps.

        Args:
            steps: List of (skill, params_fn) tuples.
                   params_fn receives previous results.
            context: Shared execution context.

        Returns:
            List of SkillResults in order.
        """
        results: List[SkillResult] = []

        for skill, params_fn in steps:
            # Build params from previous results
            if callable(params_fn):
                params = params_fn(results)
            else:
                params = params_fn

            result = await self.execute(skill, params, context)
            results.append(result)

            # Stop pipeline on failure if needed
            if not result.success:
                logger.warning(
                    "Pipeline step %s failed, continuing",
                    skill.metadata.id,
                )

        return results

    async def execute_with_dependencies(
        self,
        skill_graph: Dict[str, tuple],
        context: SkillContext,
    ) -> Dict[str, SkillResult]:
        """
        Execute skills with dependency resolution.

        Args:
            skill_graph: Dict of skill_id -> (skill, params, [dep_ids]).
            context: Shared execution context.

        Returns:
            Dict of skill_id -> SkillResult.
        """
        results: Dict[str, SkillResult] = {}
        completed: Set[str] = set()
        pending = dict(skill_graph)

        max_iterations = len(pending) * 2  # Safety limit
        iteration = 0

        while pending and iteration < max_iterations:
            iteration += 1
            ready = []

            for skill_id, (skill, params, deps) in pending.items():
                if all(d in completed for d in deps):
                    ready.append(skill_id)

            if not ready:
                # Circular dependency or all remaining have unmet deps
                logger.error(
                    "Dependency deadlock: remaining=%s", list(pending.keys()),
                )
                for skill_id in pending:
                    results[skill_id] = SkillResult.fail(
                        f"Unmet dependencies for {skill_id}",
                        error_code="DEPENDENCY_ERROR",
                    )
                break

            # Execute ready skills in parallel
            tasks = []
            task_ids = []
            for skill_id in ready:
                skill, params, _ = pending[skill_id]
                tasks.append((skill, params))
                task_ids.append(skill_id)

            if tasks:
                task_results = await self.execute_parallel(tasks, context)
                for skill_id, result in zip(task_ids, task_results):
                    results[skill_id] = result
                    completed.add(skill_id)
                    del pending[skill_id]

        return results

    def _compute_retry_delay(
        self,
        policy: RetryPolicy,
        attempt: int,
    ) -> float:
        """Compute retry delay in milliseconds."""
        if policy.strategy == RetryStrategy.FIXED:
            return policy.base_delay_ms
        elif policy.strategy == RetryStrategy.LINEAR:
            delay = policy.base_delay_ms * attempt
        elif policy.strategy == RetryStrategy.EXPONENTIAL:
            delay = policy.base_delay_ms * (
                policy.backoff_multiplier ** (attempt - 1)
            )
        else:
            return 0.0

        return min(delay, policy.max_delay_ms)

    async def _execute_with_timeout(
        self,
        skill: BaseSkill,
        params: Dict[str, Any],
        context: SkillContext,
        timeout_ms: float,
    ) -> SkillResult:
        """Execute a skill with a timeout."""
        try:
            result = await asyncio.wait_for(
                skill.execute(params, context),
                timeout=timeout_ms / 1000.0,
            )
            return result
        except asyncio.TimeoutError:
            raise SkillTimeoutError(
                f"Skill {skill.metadata.id} timed out after {timeout_ms}ms",
                skill_id=skill.metadata.id,
            )

    def cancel(self, skill_id: str) -> bool:
        """Cancel a running skill execution."""
        task = self._running.get(skill_id)
        if task and not task.done():
            task.cancel()
            return True
        return False

    def cancel_all(self) -> int:
        """Cancel all running executions."""
        count = 0
        for task in self._running.values():
            if not task.done():
                task.cancel()
                count += 1
        return count

    def get_traces(
        self,
        skill_id: Optional[str] = None,
        limit: int = 50,
    ) -> List[SkillTrace]:
        """Get execution traces, optionally filtered by skill."""
        traces = self._traces
        if skill_id:
            traces = [t for t in traces if t.skill_id == skill_id]
        return traces[-limit:]

    def clear_traces(self) -> None:
        """Clear execution traces."""
        self._traces.clear()

    @property
    def active_count(self) -> int:
        """Get number of currently running executions."""
        return sum(1 for t in self._running.values() if not t.done())
