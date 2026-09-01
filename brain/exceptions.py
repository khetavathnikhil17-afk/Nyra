"""Custom exceptions for the Nyra Brain cognitive pipeline."""


class BrainError(Exception):
    """Base exception for all brain pipeline errors."""

    def __init__(self, message: str = "", module: str = "", cause: Exception | None = None) -> None:
        self.module = module
        self.cause = cause
        super().__init__(message)


class InputAnalysisError(BrainError):
    """Raised when input analysis fails."""


class ContextBuildError(BrainError):
    """Raised when context assembly fails."""


class ReasoningError(BrainError):
    """Raised when reasoning engine fails."""


class PlanningError(BrainError):
    """Raised when planner fails."""


class ResponseCompositionError(BrainError):
    """Raised when response composition fails."""


class ReflectionError(BrainError):
    """Raised when reflection engine fails."""


class OrchestrationError(BrainError):
    """Raised when orchestrator encounters a critical failure."""


class MemoryRetrievalError(BrainError):
    """Raised when memory retrieval fails."""


class EmotionEvaluationError(BrainError):
    """Raised when emotion evaluation fails."""


class ToolExecutionError(BrainError):
    """Raised when a tool call fails."""

    def __init__(self, message: str = "", tool_name: str = "", **kwargs: object) -> None:
        self.tool_name = tool_name
        super().__init__(message, **kwargs)


class TimeoutError(BrainError):
    """Raised when an operation exceeds its time budget."""


class PipelineTimeoutError(TimeoutError):
    """Raised when the entire pipeline exceeds its time budget."""


class RelationshipError(BrainError):
    """Raised when relationship engine fails."""


class TimelineError(BrainError):
    """Raised when timeline engine fails."""


class PersonalHistoryError(BrainError):
    """Raised when personal history engine fails."""


class MilestoneError(BrainError):
    """Raised when milestone detection fails."""


class RoutineError(BrainError):
    """Raised when routine detection fails."""


class MemoryGraphError(BrainError):
    """Raised when memory graph operations fail."""


class FollowUpError(BrainError):
    """Raised when follow-up generation fails."""


class ConsolidationError(BrainError):
    """Raised when background consolidation fails."""


class GoalError(BrainError):
    """Raised when goal engine fails."""


class MilestoneError(BrainError):
    """Raised when milestone operations fail."""


class ProgressDetectionError(BrainError):
    """Raised when progress detection fails."""


class GoalDiscoveryError(BrainError):
    """Raised when goal discovery fails."""


class ReminderError(BrainError):
    """Raised when reminder generation fails."""


class MotivationError(BrainError):
    """Raised when motivation engine fails."""


class GoalPredictionError(BrainError):
    """Raised when goal prediction fails."""


class GoalAnalyticsError(BrainError):
    """Raised when goal analytics fail."""


# ============================================================
# Predictive Intelligence Exceptions
# ============================================================


class PredictionError(BrainError):
    """Raised when prediction engine fails."""


class PatternDetectionError(BrainError):
    """Raised when pattern detection fails."""


class ConfidenceCalibrationError(BrainError):
    """Raised when confidence calibration fails."""


class EmotionForecastError(BrainError):
    """Raised when emotion forecasting fails."""


class GoalForecastError(BrainError):
    """Raised when goal forecasting fails."""


class ProactiveAssistanceError(BrainError):
    """Raised when proactive assistance generation fails."""


class PredictionEvaluationError(BrainError):
    """Raised when prediction evaluation fails."""


class PredictionOrchestrationError(BrainError):
    """Raised when prediction orchestration fails."""
