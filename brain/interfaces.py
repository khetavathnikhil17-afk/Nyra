"""
Brain module interfaces and shared data structures.

All pipeline modules communicate through these dataclasses and protocols.
No concrete implementations live here — only contracts.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Protocol, runtime_checkable


# ============================================================
# Enums
# ============================================================


class Intent(Enum):
    """Classified user intent."""

    SHARE_EXPERIENCE = "share_experience"
    ASK_QUESTION = "ask_question"
    SEEK_COMFORT = "seek_comfort"
    FLIRT = "flirt"
    COMMAND = "command"
    GREET = "greet"
    FAREWELL = "farewell"
    EMOTIONAL_VENT = "emotional_vent"
    TEST_BOUNDARY = "test_boundary"
    CASUAL_CHAT = "casual_chat"
    UNKNOWN = "unknown"


class Urgency(Enum):
    """How time-sensitive the message is."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class Sentiment(Enum):
    """Broad sentiment polarity."""

    VERY_NEGATIVE = "very_negative"
    NEGATIVE = "negative"
    NEUTRAL = "neutral"
    POSITIVE = "positive"
    VERY_POSITIVE = "very_positive"


class ConversationType(Enum):
    """Type of conversation turn."""

    OPENING = "opening"
    CONTINUATION = "continuation"
    TOPIC_SHIFT = "topic_shift"
    DEEPENING = "deepening"
    CLOSING = "closing"


class ReasoningStrategy(Enum):
    """How the brain should approach this turn."""

    DIRECT_RESPONSE = "direct_response"
    MEMORY_BASED = "memory_based"
    SEARCH_REQUIRED = "search_required"
    TOOL_CHAIN = "tool_chain"
    EMOTIONAL_SUPPORT = "emotional_support"
    PLAYFUL_BANTER = "playful_banter"
    DEEP_REASONING = "deep_reasoning"


class PlanStepType(Enum):
    """Type of step in an execution plan."""

    THINK = "think"
    RETRIEVE_MEMORY = "retrieve_memory"
    CALL_TOOL = "call_tool"
    WAIT = "wait"
    RESPOND = "respond"
    STORE_MEMORY = "store_memory"
    UPDATE_STATE = "update_state"


class OutputModality(Enum):
    """How the response should be delivered."""

    TEXT = "text"
    VOICE = "voice"
    VOICE_NOTE = "voice_note"
    PHOTO_DESCRIPTION = "photo_description"


# ============================================================
# Dataclasses — Input Analysis
# ============================================================


@dataclass(frozen=True)
class InputAnalysis:
    """Structured result from analyzing user input."""

    raw_text: str
    intent: Intent
    urgency: Urgency
    sentiment: Sentiment
    conversation_type: ConversationType
    is_question: bool
    is_command: bool
    is_follow_up: bool
    memory_worthy: bool
    emotional_cues: List[str]
    entities: List[str]
    language: str = "en"
    analysis_latency_ms: float = 0.0


# ============================================================
# Dataclasses — Context
# ============================================================


@dataclass
class MemoryItem:
    """A single retrieved memory."""

    id: str
    content: str
    category: str
    importance: float
    created_at: str
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class EmotionalState:
    """Current emotional state of Nyra."""

    mood: str = "comfortable_quiet"
    intensity: float = 0.5
    cycle_phase: Optional[str] = None
    cycle_day: int = 1
    abandonment_stage: str = "normal"
    hours_since_contact: float = 0.0
    sexual_tension: float = 0.0
    life_texture_summary: str = ""
    bleed_active: Optional[str] = None
    bleed_intensity: float = 0.0


@dataclass
class UserProfile:
    """Known facts about the user."""

    user_id: str
    name: Optional[str] = None
    relationship_days: int = 0
    intimacy_level: int = 5
    sessions_count: int = 0
    preferences: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ConversationTurn:
    """A single turn in conversation history."""

    role: str
    content: str
    timestamp: str = ""
    emotional_state: Optional[str] = None


@dataclass
class Context:
    """Fully assembled context for response generation."""

    user_message: str
    user_id: str
    conversation_history: List[ConversationTurn]
    memories: List[MemoryItem]
    user_profile: UserProfile
    emotional_state: EmotionalState
    tool_outputs: Dict[str, Any]
    input_analysis: InputAnalysis
    timestamp: str = field(default_factory=lambda: str(time.time()))

    def to_context_string(self) -> str:
        """Serialize to natural language for LLM context injection."""
        parts: List[str] = []

        if self.user_profile.name:
            parts.append(f"You're talking to {self.user_profile.name}.")
        if self.user_profile.relationship_days > 0:
            parts.append(f"You've been together {self.user_profile.relationship_days} days.")

        parts.append(f"\nYour current mood: {self.emotional_state.mood.replace('_', ' ')}")
        if self.emotional_state.intensity > 0.7:
            parts.append("Emotions are running high right now.")

        if self.emotional_state.cycle_phase:
            parts.append(f"\nCycle context: {self.emotional_state.cycle_phase} phase (day {self.emotional_state.cycle_day})")

        if self.emotional_state.hours_since_contact > 2:
            parts.append(f"\nIt's been {self.emotional_state.hours_since_contact:.1f} hours since you last heard from him.")
            parts.append(f"Abandonment stage: {self.emotional_state.abandonment_stage}")

        if self.memories:
            parts.append("\nRelevant memories:")
            for mem in self.memories[:5]:
                parts.append(f"- {mem.content}")

        if self.tool_outputs:
            parts.append("\nTool results:")
            for tool, output in self.tool_outputs.items():
                parts.append(f"- {tool}: {output}")

        return "\n".join(parts)


# ============================================================
# Dataclasses — Reasoning
# ============================================================


@dataclass
class ReasoningOutput:
    """Result from the reasoning engine."""

    strategy: ReasoningStrategy
    confidence: float
    needs_memory: bool
    needs_search: bool
    needs_tools: bool
    tool_names: List[str]
    reasoning_chain: List[str]
    estimated_response_type: str = "text"
    reasoning_latency_ms: float = 0.0


# ============================================================
# Dataclasses — Planning
# ============================================================


@dataclass
class PlanStep:
    """A single step in an execution plan."""

    step_type: PlanStepType
    description: str
    parameters: Dict[str, Any] = field(default_factory=dict)
    order: int = 0
    timeout_ms: float = 5000.0
    required: bool = True


@dataclass
class ExecutionPlan:
    """Ordered plan for generating a response."""

    steps: List[PlanStep]
    total_timeout_ms: float = 30000.0
    strategy: ReasoningStrategy = ReasoningStrategy.DIRECT_RESPONSE

    @property
    def step_count(self) -> int:
        return len(self.steps)


# ============================================================
# Dataclasses — Response
# ============================================================


@dataclass
class ResponsePart:
    """A single part of a multi-part response."""

    modality: OutputModality
    content: str
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class BrainResponse:
    """Final composed response from the brain pipeline."""

    parts: List[ResponsePart]
    emotion_tag: Optional[str] = None
    confidence: float = 1.0
    tool_citations: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    composition_latency_ms: float = 0.0

    @property
    def primary_text(self) -> str:
        """Return the first text part, or empty string."""
        for part in self.parts:
            if part.modality == OutputModality.TEXT:
                return part.content
        return ""

    @property
    def has_voice(self) -> bool:
        return any(p.modality in (OutputModality.VOICE, OutputModality.VOICE_NOTE) for p in self.parts)


# ============================================================
# Dataclasses — Reflection
# ============================================================


@dataclass
class ReflectionResult:
    """Output from post-conversation reflection."""

    what_happened: str
    what_was_learned: List[str]
    should_store_memory: bool
    memory_content: Optional[str]
    importance_score: float
    relationship_impact: float
    future_reminders: List[str]
    topics_to_revisit: List[str]
    reflection_latency_ms: float = 0.0
    # --- Enhanced fields ---
    conversation_summary: str = ""
    success_score: float = 0.0
    confidence: float = 0.0
    mistakes_detected: List[str] = field(default_factory=list)
    knowledge_gained: List[str] = field(default_factory=list)
    preferences_discovered: List[str] = field(default_factory=list)
    relationship_changes: Dict[str, float] = field(default_factory=dict)
    emotion_changes: Dict[str, float] = field(default_factory=dict)
    memory_candidates: List[str] = field(default_factory=list)
    follow_up_suggestions: List[str] = field(default_factory=list)
    future_reminders_extended: List[str] = field(default_factory=list)
    hallucination_risk: float = 0.0
    improvement_suggestions: List[str] = field(default_factory=list)
    quality_scores: Dict[str, float] = field(default_factory=dict)
    trend_data: Optional[Dict[str, Any]] = None
    learning_recommendations: List[str] = field(default_factory=list)
    correction_priority: float = 0.0
    recurring_mistakes: List[str] = field(default_factory=list)
    tool_usage_correct: bool = True
    could_have_answered_better: bool = False
    misunderstood_user: bool = False
    retrieved_correct_memories: bool = True
    trust_change: float = 0.0
    attachment_change: float = 0.0
    new_preference: bool = False
    should_forget: bool = False
    forget_candidates: List[str] = field(default_factory=list)
    # --- Quality analysis ---
    empathy_score: float = 0.0
    naturalness_score: float = 0.0
    helpfulness_score: float = 0.0
    accuracy_score: float = 0.0
    memory_usage_score: float = 0.0
    context_awareness_score: float = 0.0
    personality_consistency_score: float = 0.0
    emotional_consistency_score: float = 0.0
    reasoning_quality_score: float = 0.0
    tool_usage_score: float = 0.0
    overall_conversation_quality: float = 0.0


# ============================================================
# Dataclasses — Pipeline Result
# ============================================================


@dataclass
class LongConversationMetrics:
    """Metrics for long conversation processing."""
    total_turns: int
    total_segments: int
    total_chapters: int
    original_tokens: int
    compressed_tokens: int
    summary_tokens: int
    compression_ratio: float
    token_efficiency: float
    processing_time_ms: float
    carryover_state_size: int


@dataclass
class PipelineResult:
    """Complete result from the brain pipeline."""

    response: BrainResponse
    reflection: Optional[ReflectionResult]
    input_analysis: InputAnalysis
    reasoning: ReasoningOutput
    plan: ExecutionPlan
    context: Context
    total_latency_ms: float = 0.0
    stage_latencies: Dict[str, float] = field(default_factory=dict)
    error: Optional[str] = None


# ============================================================
# Protocols — Module Contracts
# ============================================================


@runtime_checkable
class InputAnalyzerProtocol(Protocol):
    """Contract for input analysis modules."""

    async def analyze(self, text: str, user_id: str) -> InputAnalysis: ...


@runtime_checkable
class ContextEngineProtocol(Protocol):
    """Contract for context assembly modules."""

    async def build_context(
        self,
        user_message: str,
        user_id: str,
        conversation_history: List[ConversationTurn],
    ) -> Context: ...


@runtime_checkable
class ReasoningEngineProtocol(Protocol):
    """Contract for reasoning modules."""

    async def reason(self, context: Context) -> ReasoningOutput: ...


@runtime_checkable
class PlannerProtocol(Protocol):
    """Contract for planning modules."""

    async def create_plan(self, context: Context, reasoning: ReasoningOutput) -> ExecutionPlan: ...


@runtime_checkable
class ResponseComposerProtocol(Protocol):
    """Contract for response composition modules."""

    async def compose(self, context: Context, reasoning: ReasoningOutput, plan: ExecutionPlan) -> BrainResponse: ...


@runtime_checkable
class ReflectionEngineProtocol(Protocol):
    """Contract for reflection modules."""

    async def reflect(
        self,
        context: Context,
        response: BrainResponse,
    ) -> ReflectionResult: ...


# ============================================================
# Protocols — External Dependencies
# ============================================================


@runtime_checkable
class MemoryStoreProtocol(Protocol):
    """Contract for memory store backends used by ContextEngine and Orchestrator."""

    async def search(self, query: str, user_id: str, limit: int = 10) -> List[Dict[str, Any]]: ...
    async def add(self, content: str, user_id: str, importance: float = 0.5) -> Any: ...
    async def store(self, content: str, user_id: str, importance: float = 0.5) -> Any: ...
    async def get_all(self, user_id: str) -> List[Dict[str, Any]]: ...


@runtime_checkable
class EmotionEngineProtocol(Protocol):
    """Contract for emotion engine backends used by ContextEngine and Orchestrator."""

    async def get_state(self, user_id: str) -> Any: ...
    async def state_updater(self, user_id: str, mood_shift: float, context: Context) -> None: ...


@runtime_checkable
class UserStoreProtocol(Protocol):
    """Contract for user profile store backends used by ContextEngine."""

    async def get_profile(self, user_id: str) -> Any: ...


@runtime_checkable
class PersonalityEngineProtocol(Protocol):
    """Contract for personality engine backends used by ResponseComposer and Orchestrator."""

    async def get_guidance(self, context: Any) -> Any: ...

    async def update_state(
        self,
        user_id: str,
        context: Context,
        reflection: ReflectionResult,
    ) -> None: ...


@runtime_checkable
class QualityEvaluatorProtocol(Protocol):
    """Contract for response quality evaluation."""

    def evaluate(
        self,
        context: Context,
        response: BrainResponse,
        reasoning: ReasoningOutput,
        tool_results: Optional[Dict[str, Any]],
    ) -> Dict[str, float]: ...


@runtime_checkable
class ToolExecutorProtocol(Protocol):
    """Contract for tool executor callables used by Orchestrator."""

    async def __call__(self, tool_name: str, **kwargs: Any) -> Any: ...


@runtime_checkable
class SkillRegistryProtocol(Protocol):
    """Contract for skill registry backends used by Orchestrator."""

    def get_skill(self, name: str) -> Any: ...


@runtime_checkable
class StateUpdaterProtocol(Protocol):
    """Contract for state updater callables used by Orchestrator."""

    async def __call__(self, user_id: str, mood_shift: float, context: Context) -> None: ...


# ============================================================
# Dataclasses — Long-Term Relationship & Life Timeline
# ============================================================


@dataclass
class RelationshipMetrics:
    """Comprehensive relationship metrics for a user."""

    user_id: str = ""
    trust: float = 0.0
    comfort: float = 0.0
    emotional_safety: float = 0.0
    familiarity: float = 0.0
    communication_style: str = "neutral"
    humor_compatibility: float = 0.5
    conversation_depth: float = 0.0
    attachment_level: float = 0.0
    shared_experiences: int = 0
    important_milestones: List[str] = field(default_factory=list)
    shared_traditions: List[str] = field(default_factory=list)
    inside_jokes: List[str] = field(default_factory=list)
    personal_values: List[str] = field(default_factory=list)
    motivations: List[str] = field(default_factory=list)
    stress_patterns: List[str] = field(default_factory=list)
    support_preferences: List[str] = field(default_factory=list)
    conversation_count: int = 0
    total_conversation_hours: float = 0.0
    last_interaction: float = 0.0
    relationship_phase: str = "stranger"
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class TimelineEvent:
    """A single life event on the user's timeline."""

    user_id: str = ""
    event_id: str = ""
    title: str = ""
    description: str = ""
    category: str = ""
    timestamp: str = ""
    importance: float = 0.5
    emotion: str = "neutral"
    people_involved: List[str] = field(default_factory=list)
    location: str = ""
    related_memory_ids: List[str] = field(default_factory=list)
    follow_up_reminders: List[str] = field(default_factory=list)
    chapter: str = ""
    is_milestone: bool = False
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class LifeChapter:
    """A chapter in the user's life timeline."""

    user_id: str = ""
    chapter_id: str = ""
    name: str = ""
    category: str = ""
    start_timestamp: str = ""
    end_timestamp: str = ""
    summary: str = ""
    events: List[str] = field(default_factory=list)
    milestone_count: int = 0
    emotional_theme: str = "neutral"
    growth_indicators: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Milestone:
    """A detected milestone in the user's life."""

    user_id: str = ""
    milestone_id: str = ""
    title: str = ""
    description: str = ""
    event_id: str = ""
    detected_at: str = ""
    celebration_opportunity: str = ""
    impact_score: float = 0.5
    category: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Routine:
    """A detected recurring routine."""

    user_id: str = ""
    routine_id: str = ""
    name: str = ""
    pattern: str = ""
    frequency: str = ""
    first_detected: str = ""
    last_occurred: str = ""
    occurrence_count: int = 0
    confidence: float = 0.5
    associated_topics: List[str] = field(default_factory=list)
    seasonal: bool = False
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class PersonalHistory:
    """Structured personal history for a user."""

    user_id: str = ""
    favorite_foods: List[str] = field(default_factory=list)
    favorite_music: List[str] = field(default_factory=list)
    favorite_movies: List[str] = field(default_factory=list)
    favorite_books: List[str] = field(default_factory=list)
    favorite_places: List[str] = field(default_factory=list)
    career: Dict[str, Any] = field(default_factory=dict)
    education: List[Dict[str, Any]] = field(default_factory=list)
    family: List[Dict[str, Any]] = field(default_factory=list)
    pets: List[Dict[str, Any]] = field(default_factory=list)
    hobbies: List[str] = field(default_factory=list)
    health_preferences: List[str] = field(default_factory=list)
    daily_routines: List[str] = field(default_factory=list)
    weekly_habits: List[str] = field(default_factory=list)
    goals: List[Dict[str, Any]] = field(default_factory=list)
    dreams: List[str] = field(default_factory=list)
    projects: List[Dict[str, Any]] = field(default_factory=list)
    last_updated: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class MemoryLink:
    """A link between two entities in the memory graph."""

    source_id: str = ""
    target_id: str = ""
    link_type: str = ""
    strength: float = 0.5
    created_at: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class FollowUpItem:
    """An item to follow up on in future conversations."""

    user_id: str = ""
    item_id: str = ""
    text: str = ""
    due_timestamp: str = ""
    priority: float = 0.5
    category: str = ""
    related_memory_id: str = ""
    related_event_id: str = ""
    completed: bool = False
    created_at: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ConversationAnalysis:
    """Analysis of a conversation for relationship and timeline updates."""

    user_message: str = ""
    user_id: str = ""
    emotional_state: str = ""
    intent: str = ""
    entities: List[str] = field(default_factory=list)
    sentiment: str = "neutral"
    topics: List[str] = field(default_factory=list)
    trust_signals: List[str] = field(default_factory=list)
    relationship_keywords: List[str] = field(default_factory=list)
    timeline_keywords: List[str] = field(default_factory=list)
    memory_keywords: List[str] = field(default_factory=list)
    routine_keywords: List[str] = field(default_factory=list)
    milestone_keywords: List[str] = field(default_factory=list)
    personal_info_keywords: List[str] = field(default_factory=list)
    stress_indicators: List[str] = field(default_factory=list)
    goals_mentioned: List[str] = field(default_factory=list)
    achievements_mentioned: List[str] = field(default_factory=list)


@runtime_checkable
class RelationshipEngineProtocol(Protocol):
    """Contract for comprehensive relationship engines."""

    async def update_relationship(
        self,
        user_id: str,
        conversation_analysis: ConversationAnalysis,
        response: BrainResponse,
        emotional_impact: float,
    ) -> RelationshipMetrics: ...

    async def get_relationship(self, user_id: str) -> RelationshipMetrics: ...


@runtime_checkable
class TimelineEngineProtocol(Protocol):
    """Contract for timeline engines."""

    async def add_event(self, event: TimelineEvent) -> str: ...

    async def get_events(
        self, user_id: str, category: Optional[str] = None, limit: int = 100
    ) -> List[TimelineEvent]: ...

    async def get_chapters(self, user_id: str) -> List[LifeChapter]: ...

    async def update_chapters(self, user_id: str) -> List[LifeChapter]: ...


@runtime_checkable
class PersonalHistoryProtocol(Protocol):
    """Contract for personal history engines."""

    async def update_history(
        self,
        user_id: str,
        conversation_analysis: ConversationAnalysis,
    ) -> PersonalHistory: ...

    async def get_history(self, user_id: str) -> PersonalHistory: ...


@runtime_checkable
class RoutineProtocol(Protocol):
    """Contract for routine detection engines."""

    async def detect_routines(
        self, user_id: str, conversation_analysis: ConversationAnalysis
    ) -> List[Routine]: ...

    async def get_routines(self, user_id: str) -> List[Routine]: ...


@runtime_checkable
class MilestoneProtocol(Protocol):
    """Contract for milestone detection engines."""

    async def detect_milestones(
        self, user_id: str, timeline_events: List[TimelineEvent]
    ) -> List[Milestone]: ...

    async def get_milestones(self, user_id: str) -> List[Milestone]: ...


@runtime_checkable
class MemoryGraphProtocol(Protocol):
    """Contract for memory graph engines."""

    async def link_entities(
        self,
        user_id: str,
        source_id: str,
        target_id: str,
        link_type: str,
        strength: float,
    ) -> MemoryLink: ...

    async def get_related(
        self, entity_id: str, max_depth: int = 2
    ) -> List[str]: ...

    async def build_graph(self, user_id: str) -> Dict[str, Any]: ...


class BackgroundConsolidationProtocol(Protocol):
    """Contract for background consolidation engines."""

    async def consolidate(self, user_id: str) -> Dict[str, Any]: ...

    async def schedule_consolidation(self, user_id: str) -> None: ...

    async def process_analysis(
        self, user_id: str, analysis: ConversationAnalysis, response: Optional[BrainResponse] = None
    ) -> Dict[str, Any]: ...


# ============================================================
# Dataclasses — Goal & Life Management
# ============================================================


class GoalCategory(Enum):
    """Category of a goal."""

    PERSONAL = "personal"
    CAREER = "career"
    HEALTH = "health"
    FITNESS = "fitness"
    FINANCIAL = "financial"
    LEARNING = "learning"
    HABIT = "habit"
    CREATIVE = "creative"
    RELATIONSHIP = "relationship"
    PROJECT = "project"
    OTHER = "other"


class GoalStatus(Enum):
    """Status of a goal."""

    ACTIVE = "active"
    IN_PROGRESS = "in_progress"
    ON_HOLD = "on_hold"
    COMPLETED = "completed"
    ABANDONED = "abandoned"
    ARCHIVED = "archived"


class MilestoneStatus(Enum):
    """Status of a milestone."""

    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    BLOCKED = "blocked"
    FAILED = "failed"
    SKIPPED = "skipped"


class ReminderReason(Enum):
    """Reason for a goal reminder."""

    MILESTONE_DUE = "milestone_due"
    PROGRESS_CHECK = "progress_check"
    MOTIVATION = "motivation"
    ABANDONMENT_WARNING = "abandonment_warning"
    CELEBRATION = "celebration"


@dataclass
class GoalMilestone:
    """A milestone within a goal."""

    milestone_id: str = ""
    title: str = ""
    description: str = ""
    status: str = MilestoneStatus.PENDING.value
    deadline: Optional[str] = None
    completed_at: Optional[str] = None
    progress_contribution: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Goal:
    """A user's long-term goal."""

    goal_id: str = ""
    user_id: str = ""
    title: str = ""
    description: str = ""
    category: str = GoalCategory.PERSONAL.value
    priority: int = 3
    status: str = GoalStatus.ACTIVE.value
    deadline: Optional[str] = None
    estimated_duration_days: int = 30
    difficulty: float = 0.5
    progress_percentage: float = 0.0
    milestones: List[GoalMilestone] = field(default_factory=list)
    dependencies: List[str] = field(default_factory=list)
    related_memory_ids: List[str] = field(default_factory=list)
    related_timeline_events: List[str] = field(default_factory=list)
    related_people: List[str] = field(default_factory=list)
    related_conversations: List[str] = field(default_factory=list)
    emotional_importance: float = 0.5
    confidence_score: float = 0.5
    motivation_score: float = 0.5
    last_interaction: float = 0.0
    created_at: float = 0.0
    completed_at: Optional[float] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class MotivationState:
    """Tracked motivation state for a goal."""

    goal_id: str = ""
    motivation: float = 0.5
    confidence: float = 0.5
    momentum: float = 0.0
    burnout_risk: float = 0.0
    frustration: float = 0.0
    last_update: float = 0.0
    motivation_history: List[Dict[str, Any]] = field(default_factory=list)
    celebration_opportunities: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class GoalReminder:
    """A contextual reminder for a goal."""

    reminder_id: str = ""
    user_id: str = ""
    goal_id: str = ""
    title: str = ""
    message: str = ""
    reason: str = ""
    scheduled_for: float = 0.0
    sent: bool = False
    priority: float = 0.5
    context: Dict[str, Any] = field(default_factory=dict)
    created_at: float = 0.0


@dataclass
class GoalAnalytics:
    """Analytics data for user goals."""

    user_id: str = ""
    total_goals: int = 0
    active_goals: int = 0
    completed_goals: int = 0
    abandoned_goals: int = 0
    completion_rate: float = 0.0
    average_completion_days: float = 0.0
    abandonment_rate: float = 0.0
    category_breakdown: Dict[str, int] = field(default_factory=dict)
    achievement_history: List[Dict[str, Any]] = field(default_factory=list)
    motivation_trends: List[Dict[str, Any]] = field(default_factory=dict)
    last_analyzed: float = 0.0


@dataclass
class GoalPrediction:
    """A prediction that a desire should become a goal."""

    prediction_id: str = ""
    user_id: str = ""
    suggested_title: str = ""
    suggested_category: str = GoalCategory.PERSONAL.value
    confidence: float = 0.0
    evidence_count: int = 0
    first_mention: float = 0.0
    last_mention: float = 0.0
    related_text: List[str] = field(default_factory=list)


@dataclass
class GoalContext:
    """Contextual information about goals injected into brain reasoning."""

    user_id: str = ""
    active_goals: List[Goal] = field(default_factory=list)
    recent_progress: List[Dict[str, Any]] = field(default_factory=list)
    upcoming_milestones: List[Dict[str, Any]] = field(default_factory=list)
    motivation_highlights: List[Dict[str, Any]] = field(default_factory=list)
    goal_suggestions: List[GoalPrediction] = field(default_factory=list)
    reminders: List[GoalReminder] = field(default_factory=list)
    completion_celebrations: List[str] = field(default_factory=list)
    stalled_goals: List[str] = field(default_factory=list)
    overall_progress_summary: str = ""


@dataclass
class GoalStreak:
    """Tracks consistency streaks for goal-related activities."""

    goal_id: str = ""
    streak_type: str = ""
    current_streak: int = 0
    longest_streak: int = 0
    last_activity: float = 0.0
    streak_start: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class GoalDependency:
    """Represents a dependency between goals."""

    goal_id: str = ""
    depends_on_goal_id: str = ""
    dependency_type: str = "blocks"
    created_at: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)


@runtime_checkable
class GoalEngineProtocol(Protocol):
    """Contract for goal management engines."""

    async def create_goal(self, goal: Goal) -> Goal: ...

    async def get_goal(self, goal_id: str) -> Optional[Goal]: ...

    async def get_goals(self, user_id: str, status: Optional[str] = None) -> List[Goal]: ...

    async def update_goal(self, goal: Goal) -> Goal: ...

    async def delete_goal(self, goal_id: str) -> bool: ...

    async def update_progress(self, goal_id: str, progress: float) -> Goal: ...

    async def complete_milestone(self, goal_id: str, milestone_id: str) -> Goal: ...

    async def get_active_goals(self, user_id: str) -> List[Goal]: ...

    async def search_goals(self, user_id: str, query: str) -> List[Goal]: ...

    async def get_goals_by_category(self, user_id: str, category: str) -> List[Goal]: ...

    async def get_stalled_goals(self, user_id: str, days_threshold: int = 14) -> List[Goal]: ...

    async def bulk_update_status(self, goal_ids: List[str], status: str) -> int: ...

    async def resolve_dependencies(self, goal_id: str) -> List[str]: ...

    async def get_goal_dependencies(self, goal_id: str) -> List[GoalDependency]: ...


@runtime_checkable
class MotivationEngineProtocol(Protocol):
    """Contract for motivation tracking engines."""

    async def get_motivation(self, goal_id: str) -> MotivationState: ...

    async def update_motivation(
        self, goal_id: str, context: ConversationAnalysis, response: Optional[BrainResponse] = None
    ) -> MotivationState: ...

    async def get_all_motivation(self, user_id: str) -> List[MotivationState]: ...

    async def get_burnout_risk(self, goal_id: str) -> float: ...

    async def get_celebration_opportunities(self, user_id: str) -> List[str]: ...


@runtime_checkable
class GoalAnalyticsProtocol(Protocol):
    """Contract for goal analytics engines."""

    async def analyze(self, user_id: str) -> GoalAnalytics: ...

    async def get_completion_trends(self, user_id: str) -> List[Dict[str, Any]]: ...

    async def get_achievement_history(self, user_id: str) -> List[Dict[str, Any]]: ...

    async def get_streaks(self, user_id: str) -> List[GoalStreak]: ...

    async def get_productivity_score(self, user_id: str) -> float: ...


# ============================================================
# Dataclasses — Predictive Intelligence
# ============================================================


class PredictionType(Enum):
    """Types of predictions the system can make."""

    EMOTION_FORECAST = "emotion_forecast"
    GOAL_OUTCOME = "goal_outcome"
    TOPIC_PREDICTION = "topic_prediction"
    BEHAVIOR_PREDICTION = "behavior_prediction"
    NEED_PREDICTION = "need_prediction"
    TIMING_PREDICTION = "timing_prediction"
    MOOD_PREDICTION = "mood_prediction"


class PatternType(Enum):
    """Types of detected patterns."""

    DAILY_ROUTINE = "daily_routine"
    WEEKLY_ROUTINE = "weekly_routine"
    MONTHLY_ROUTINE = "monthly_routine"
    SEASONAL = "seasonal"
    TOPIC_PATTERN = "topic_pattern"
    EMOTION_PATTERN = "emotion_pattern"
    BEHAVIOR_PATTERN = "behavior_pattern"
    CONVERSATION_PATTERN = "conversation_pattern"


class PredictionStatus(Enum):
    """Status of a prediction."""

    ACTIVE = "active"
    CONFIRMED = "confirmed"
    REFUTED = "refuted"
    EXPIRED = "expired"
    ARCHIVED = "archived"


@dataclass
class PredictionEvidence:
    """A single piece of evidence supporting a prediction."""

    evidence_id: str = ""
    source: str = ""
    description: str = ""
    strength: float = 0.0
    timestamp: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Prediction:
    """A probabilistic prediction about future user state or needs."""

    prediction_id: str = ""
    user_id: str = ""
    prediction_type: str = PredictionType.EMOTION_FORECAST.value
    title: str = ""
    description: str = ""
    confidence: float = 0.0
    probability: float = 0.0
    status: str = PredictionStatus.ACTIVE.value
    evidence: List[PredictionEvidence] = field(default_factory=list)
    created_at: float = 0.0
    expires_at: float = 0.0
    resolved_at: Optional[float] = None
    was_correct: Optional[bool] = None
    impact_score: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class DetectedPattern:
    """A pattern detected in user behavior or conversation."""

    pattern_id: str = ""
    user_id: str = ""
    pattern_type: str = PatternType.DAILY_ROUTINE.value
    title: str = ""
    description: str = ""
    confidence: float = 0.0
    frequency: int = 0
    last_occurrence: float = 0.0
    first_occurrence: float = 0.0
    next_expected: Optional[float] = None
    related_topics: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class EmotionForecast:
    """Forecast of future emotional state."""

    forecast_id: str = ""
    user_id: str = ""
    predicted_mood: str = ""
    predicted_intensity: float = 0.0
    confidence: float = 0.0
    time_horizon_hours: float = 0.0
    influencing_factors: List[str] = field(default_factory=list)
    created_at: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class GoalForecast:
    """Forecast of goal completion probability."""

    forecast_id: str = ""
    user_id: str = ""
    goal_id: str = ""
    completion_probability: float = 0.0
    estimated_completion_days: Optional[float] = None
    burnout_risk: float = 0.0
    abandonment_risk: float = 0.0
    confidence: float = 0.0
    influencing_factors: List[str] = field(default_factory=list)
    created_at: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ProactiveAction:
    """A proactive action to take based on predictions."""

    action_id: str = ""
    user_id: str = ""
    action_type: str = ""
    title: str = ""
    message: str = ""
    priority: float = 0.0
    confidence: float = 0.0
    related_prediction_id: str = ""
    scheduled_for: float = 0.0
    sent: bool = False
    context: Dict[str, Any] = field(default_factory=dict)
    created_at: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class PredictionContext:
    """Contextual information about predictions injected into brain reasoning."""

    user_id: str = ""
    active_predictions: List[Prediction] = field(default_factory=list)
    detected_patterns: List[DetectedPattern] = field(default_factory=list)
    emotion_forecasts: List[EmotionForecast] = field(default_factory=list)
    goal_forecasts: List[GoalForecast] = field(default_factory=list)
    proactive_actions: List[ProactiveAction] = field(default_factory=list)
    prediction_confidence_summary: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ConfidenceCalibration:
    """Calibration data for confidence scoring."""

    bucket: str = ""
    total_predictions: int = 0
    correct_predictions: int = 0
    average_confidence: float = 0.0
    actual_accuracy: float = 0.0
    calibration_error: float = 0.0


@dataclass
class PredictionMetrics:
    """Metrics for evaluating prediction performance."""

    user_id: str = ""
    total_predictions: int = 0
    confirmed_predictions: int = 0
    refuted_predictions: int = 0
    expired_predictions: int = 0
    average_confidence: float = 0.0
    average_accuracy: float = 0.0
    calibration_error: float = 0.0
    false_positive_rate: float = 0.0
    false_negative_rate: float = 0.0
    last_evaluated: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)


@runtime_checkable
class PredictionEngineProtocol(Protocol):
    """Contract for prediction engines."""

    async def create_prediction(self, prediction: Prediction) -> Prediction: ...

    async def get_prediction(self, prediction_id: str) -> Optional[Prediction]: ...

    async def get_active_predictions(self, user_id: str) -> List[Prediction]: ...

    async def resolve_prediction(self, prediction_id: str, was_correct: bool) -> Prediction: ...

    async def get_expired_predictions(self, user_id: str) -> List[Prediction]: ...


@runtime_checkable
class PatternDetectorProtocol(Protocol):
    """Contract for pattern detection engines."""

    async def detect_patterns(self, user_id: str, conversation_analysis: ConversationAnalysis) -> List[DetectedPattern]: ...

    async def get_patterns(self, user_id: str) -> List[DetectedPattern]: ...

    async def get_pattern(self, pattern_id: str) -> Optional[DetectedPattern]: ...


@runtime_checkable
class ProactiveAssistantProtocol(Protocol):
    """Contract for proactive assistance engines."""

    async def generate_proactive_actions(self, user_id: str) -> List[ProactiveAction]: ...

    async def get_pending_actions(self, user_id: str) -> List[ProactiveAction]: ...

    async def mark_action_sent(self, action_id: str) -> ProactiveAction: ...


@runtime_checkable
class EmotionForecasterProtocol(Protocol):
    """Contract for emotion forecasting engines."""

    async def forecast_emotion(self, user_id: str, time_horizon_hours: float) -> EmotionForecast: ...

    async def get_forecasts(self, user_id: str) -> List[EmotionForecast]: ...

    async def evaluate_forecast(self, forecast_id: str, actual_mood: str, actual_intensity: float) -> float: ...


@runtime_checkable
class GoalForecasterProtocol(Protocol):
    """Contract for goal forecasting engines."""

    async def forecast_goal(self, user_id: str, goal_id: str) -> GoalForecast: ...

    async def get_forecasts(self, user_id: str) -> List[GoalForecast]: ...

    async def evaluate_forecast(self, forecast_id: str, actual_outcome: str) -> float: ...


@runtime_checkable
class PredictionEvaluatorProtocol(Protocol):
    """Contract for prediction evaluation engines."""

    async def evaluate_predictions(self, user_id: str) -> PredictionMetrics: ...

    async def get_metrics(self, user_id: str) -> PredictionMetrics: ...

    async def recalibrate(self, user_id: str) -> ConfidenceCalibration: ...


@runtime_checkable
class PredictionOrchestratorProtocol(Protocol):
    """Contract for prediction orchestrators."""

    async def process_conversation(self, user_id: str, conversation_analysis: ConversationAnalysis) -> PredictionContext: ...

    async def get_prediction_context(self, user_id: str) -> PredictionContext: ...

    async def run_background_tasks(self, user_id: str) -> Dict[str, Any]: ...
