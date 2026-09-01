"""Tests for brain.exceptions module."""

import pytest
from brain.exceptions import (
    BrainError,
    ContextBuildError,
    InputAnalysisError,
    OrchestrationError,
    PlanningError,
    ReasoningError,
    ReflectionError,
    ResponseCompositionError,
    ToolExecutionError,
)


def test_brain_error_base():
    err = BrainError(message="test error", module="test")
    assert str(err) == "test error"
    assert err.module == "test"


def test_brain_error_with_cause():
    cause = ValueError("original")
    err = BrainError(message="wrapped", module="m", cause=cause)
    assert err.cause is cause


def test_input_analysis_error():
    err = InputAnalysisError(message="fail", module="ia")
    assert isinstance(err, BrainError)
    assert err.module == "ia"


def test_context_build_error():
    err = ContextBuildError(message="fail", module="ctx")
    assert isinstance(err, BrainError)


def test_reasoning_error():
    err = ReasoningError(message="fail", module="reason")
    assert isinstance(err, BrainError)


def test_planning_error():
    err = PlanningError(message="fail", module="plan")
    assert isinstance(err, BrainError)


def test_response_composition_error():
    err = ResponseCompositionError(message="fail", module="compose")
    assert isinstance(err, BrainError)


def test_reflection_error():
    err = ReflectionError(message="fail", module="reflect")
    assert isinstance(err, BrainError)


def test_orchestration_error():
    err = OrchestrationError(message="fail", module="orch")
    assert isinstance(err, BrainError)


def test_tool_execution_error():
    err = ToolExecutionError(message="fail", tool_name="weather", module="tool")
    assert isinstance(err, BrainError)
    assert err.tool_name == "weather"
