from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Protocol, runtime_checkable


# ─── Enums ────────────────────────────────────────────────────────────────────

class KnowledgeType(str, Enum):
    FACT = "fact"
    PREFERENCE = "preference"
    PERSON = "person"
    EVENT = "event"
    SKILL = "skill"
    CONCEPT = "concept"
    PROCEDURE = "procedure"
    UNKNOWN = "unknown"


class RelationType(str, Enum):
    IS_A = "is_a"
    HAS = "has"
    KNOWS = "knows"
    LIKES = "likes"
    DISLIKES = "dislikes"
    PART_OF = "part_of"  # noqa
    CAUSED_BY = "caused_by"
    RELATED_TO = "related_to"
    OPPOSITE_OF = "opposite_of"
    USED_FOR = "used_for"
    LOCATED_AT = "located_at"
    CUSTOM = "custom"


class Confidence(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    VERY_HIGH = "very_high"


class FeedbackType(str, Enum):
    CORRECTION = "correction"
    CONFIRMATION = "confirmation"
    PREFERENCE = "preference"
    EMOTION = "emotion"
    PRAISE = "praise"
    IMPLICIT_POSITIVE = "implicit_positive"
    IMPLICIT_NEGATIVE = "implicit_negative"


class PatternType(str, Enum):
    TEMPORAL = "temporal"
    TOPIC_PREFERENCE = "topic_preference"
    BEHAVIORAL = "behavioral"
    CONVERSATION_STYLE = "conversation_style"
    TOOL_PREFERENCE = "tool_preference"
    RESPONSE_PREFERENCE = "response_preference"


class AdaptationType(str, Enum):
    TOOL_SELECTION = "tool_selection"
    RESPONSE_STYLE = "response_style"
    DETAIL_LEVEL = "detail_level"
    TONE_ADJUSTMENT = "tone_adjustment"
    TOPIC_DEPTH = "topic_depth"
    PROACTIVENESS = "proactiveness"


class ContradictionResolution(str, Enum):
    NEWEST_WINS = "newest_wins"
    HIGHER_CONFIDENCE = "higher_confidence"
    KEEP_BOTH = "keep_both"
    ASK_USER = "ask_user"


class LearningSource(str, Enum):
    EXPLICIT_FEEDBACK = "explicit_feedback"
    IMPLICIT_OBSERVATION = "implicit_observation"
    MEMORY_CONSOLIDATION = "memory_consolidation"
    PATTERN_DETECTION = "pattern_detection"
    TOOL_USAGE = "tool_usage"
    CONVERSATION_ANALYSIS = "conversation_analysis"


# ─── Dataclasses ──────────────────────────────────────────────────────────────

@dataclass
class KnowledgeNode:
    """A node in the knowledge graph."""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str = ""
    knowledge_type: KnowledgeType = KnowledgeType.FACT
    subject: str = ""
    predicate: str = ""
    obj: str = ""
    confidence: Confidence = Confidence.MEDIUM
    source: LearningSource = LearningSource.IMPLICIT_OBSERVATION
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    last_accessed: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    access_count: int = 0
    tags: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    is_active: bool = True


@dataclass
class KnowledgeEdge:
    """An edge connecting two knowledge nodes."""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    source_node_id: str = ""
    target_node_id: str = ""
    relation: RelationType = RelationType.RELATED_TO
    weight: float = 1.0
    confidence: Confidence = Confidence.MEDIUM
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class LearnedFact:
    """A validated fact learned from interaction."""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str = ""
    fact: str = ""
    knowledge_type: KnowledgeType = KnowledgeType.FACT
    confidence: Confidence = Confidence.MEDIUM
    source: LearningSource = LearningSource.EXPLICIT_FEEDBACK
    validated: bool = False
    contradicted_by: List[str] = field(default_factory=list)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    validated_at: Optional[datetime] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class UserPattern:
    """A detected user pattern or habit."""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str = ""
    pattern_type: PatternType = PatternType.TEMPORAL
    description: str = ""
    evidence: List[str] = field(default_factory=list)
    confidence: Confidence = Confidence.MEDIUM
    sample_size: int = 0
    first_detected: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    last_updated: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    is_active: bool = True
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class LearningExperience:
    """A recorded learning experience from an interaction."""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str = ""
    conversation_id: str = ""
    summary: str = ""
    what_worked: List[str] = field(default_factory=list)
    what_failed: List[str] = field(default_factory=list)
    tools_used: List[str] = field(default_factory=list)
    tools_succeeded: List[str] = field(default_factory=list)
    tools_failed: List[str] = field(default_factory=list)
    user_sentiment: str = "neutral"
    duration_seconds: float = 0.0
    message_count: int = 0
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class FeedbackRecord:
    """A piece of user feedback."""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str = ""
    conversation_id: str = ""
    feedback_type: FeedbackType = FeedbackType.CONFIRMATION
    content: str = ""
    target_type: str = ""
    target_id: str = ""
    original_value: str = ""
    corrected_value: str = ""
    confidence: Confidence = Confidence.HIGH
    processed: bool = False
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ToolPerformance:
    """Tracks tool usage performance for adaptive learning."""
    tool_name: str = ""
    user_id: str = ""
    success_count: int = 0
    failure_count: int = 0
    total_count: int = 0
    avg_execution_time_ms: float = 0.0
    avg_user_satisfaction: float = 0.0
    last_used: Optional[datetime] = None
    success_rate: float = 0.0
    recent_successes: int = 0
    recent_failures: int = 0
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class AdaptationResult:
    """Result of a learning adaptation."""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str = ""
    adaptation_type: AdaptationType = AdaptationType.TOOL_SELECTION
    description: str = ""
    before_value: Any = None
    after_value: Any = None
    confidence: Confidence = Confidence.MEDIUM
    source: LearningSource = LearningSource.PATTERN_DETECTION
    applied: bool = False
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass
class ContradictionInfo:
    """Information about a detected contradiction."""
    existing_fact_id: str = ""
    new_fact_id: str = ""
    existing_fact: str = ""
    new_fact: str = ""
    knowledge_type: KnowledgeType = KnowledgeType.FACT
    resolution: ContradictionResolution = ContradictionResolution.NEWEST_WINS
    resolved: bool = False
    resolved_at: Optional[datetime] = None


@dataclass
class LearningState:
    """Persistent state for the learning engine."""
    user_id: str = ""
    total_facts_learned: int = 0
    total_patterns_detected: int = 0
    total_feedback_processed: int = 0
    total_experiences_recorded: int = 0
    total_contradictions_resolved: int = 0
    last_learning_time: Optional[datetime] = None
    knowledge_graph_version: int = 0
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class LearningResult:
    """Result from a learning operation."""
    success: bool = True
    facts_learned: int = 0
    patterns_detected: int = 0
    feedback_processed: int = 0
    contradictions_found: int = 0
    contradictions_resolved: int = 0
    adaptations_made: int = 0
    errors: List[str] = field(default_factory=list)
    details: Dict[str, Any] = field(default_factory=dict)


# ─── Protocols ────────────────────────────────────────────────────────────────

@runtime_checkable
class KnowledgeStore(Protocol):
    """Protocol for knowledge graph storage."""

    async def add_node(self, node: KnowledgeNode) -> str:
        """Add a node to the knowledge graph. Returns node ID."""
        ...

    async def get_node(self, node_id: str) -> Optional[KnowledgeNode]:
        """Get a node by ID."""
        ...

    async def update_node(self, node: KnowledgeNode) -> bool:
        """Update a node. Returns True if successful."""
        ...

    async def delete_node(self, node_id: str) -> bool:
        """Soft-delete a node. Returns True if successful."""
        ...

    async def query_nodes(
        self,
        user_id: str,
        knowledge_type: Optional[KnowledgeType] = None,
        subject: Optional[str] = None,
        predicate: Optional[str] = None,
        obj: Optional[str] = None,
        tags: Optional[List[str]] = None,
        limit: int = 100,
    ) -> List[KnowledgeNode]:
        """Query nodes with optional filters."""
        ...

    async def search_nodes(
        self, user_id: str, query: str, limit: int = 20
    ) -> List[KnowledgeNode]:
        """Full-text search across nodes."""
        ...

    async def add_edge(self, edge: KnowledgeEdge) -> str:
        """Add an edge. Returns edge ID."""
        ...

    async def get_edges(
        self, node_id: str, direction: str = "both"
    ) -> List[KnowledgeEdge]:
        """Get edges connected to a node."""
        ...

    async def get_related_nodes(
        self, node_id: str, relation: Optional[RelationType] = None, limit: int = 50
    ) -> List[KnowledgeNode]:
        """Get nodes related to a given node."""
        ...


@runtime_checkable
class FactValidator(Protocol):
    """Protocol for fact validation."""

    async def validate_fact(self, fact: LearnedFact) -> bool:
        """Validate a fact against existing knowledge."""
        ...

    async def detect_contradictions(
        self, user_id: str, fact: LearnedFact
    ) -> List[ContradictionInfo]:
        """Detect contradictions with existing facts."""
        ...

    async def resolve_contradiction(
        self, contradiction: ContradictionInfo
    ) -> bool:
        """Resolve a contradiction. Returns True if resolved."""
        ...


@runtime_checkable
class ExperienceTracker(Protocol):
    """Protocol for experience tracking."""

    async def record_experience(
        self, experience: LearningExperience
    ) -> str:
        """Record a learning experience. Returns experience ID."""
        ...

    async def get_successful_patterns(
        self, user_id: str, limit: int = 50
    ) -> List[LearningExperience]:
        """Get experiences that resulted in positive outcomes."""
        ...

    async def get_tool_performance(
        self, user_id: str, tool_name: str
    ) -> Optional[ToolPerformance]:
        """Get performance stats for a tool."""
        ...


@runtime_checkable
class FeedbackProcessor(Protocol):
    """Protocol for processing feedback."""

    async def process_feedback(self, feedback: FeedbackRecord) -> bool:
        """Process a feedback record. Returns True if successful."""
        ...

    async def get_pending_feedback(
        self, user_id: str, limit: int = 100
    ) -> List[FeedbackRecord]:
        """Get unprocessed feedback."""
        ...

    async def get_feedback_summary(
        self, user_id: str, days: int = 30
    ) -> Dict[str, Any]:
        """Get summary of feedback over a time period."""
        ...


@runtime_checkable
class PatternDetector(Protocol):
    """Protocol for pattern detection."""

    async def detect_patterns(
        self, user_id: str, experiences: List[LearningExperience]
    ) -> List[UserPattern]:
        """Detect patterns from experiences."""
        ...

    async def get_active_patterns(
        self, user_id: str, pattern_type: Optional[PatternType] = None
    ) -> List[UserPattern]:
        """Get active patterns."""
        ...

    async def update_pattern(
        self, pattern_id: str, new_evidence: str
    ) -> bool:
        """Update a pattern with new evidence."""
        ...


@runtime_checkable
class PreferenceTracker(Protocol):
    """Protocol for preference learning."""

    async def learn_preference(
        self, user_id: str, category: str, preference: str, confidence: Confidence
    ) -> str:
        """Learn a user preference. Returns preference ID."""
        ...

    async def get_preferences(
        self, user_id: str, category: Optional[str] = None
    ) -> Dict[str, Any]:
        """Get user preferences."""
        ...

    async def update_preference(
        self, user_id: str, category: str, preference: str
    ) -> bool:
        """Update an existing preference."""
        ...


@runtime_checkable
class AdaptiveLearner(Protocol):
    """Protocol for adaptive learning."""

    async def adapt_tool_selection(
        self, user_id: str, available_tools: List[str], context: Dict[str, Any]
    ) -> List[str]:
        """Adapt tool selection based on learned performance. Returns sorted tool list."""
        ...

    async def adapt_response_style(
        self, user_id: str, context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Adapt response style based on learned preferences."""
        ...

    async def record_tool_result(
        self, user_id: str, tool_name: str, success: bool, execution_time_ms: float
    ) -> None:
        """Record a tool execution result."""
        ...

    async def get_tool_rankings(self, user_id: str) -> List[ToolPerformance]:
        """Get tool performance rankings for a user."""
        ...
