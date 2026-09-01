"""
Memory Intelligence Layer — Interfaces and Data Types.

Defines all data structures, enums, and protocols used across
the memory subsystem. These types are the contract between memory
modules and the rest of Nyra's architecture.
"""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Protocol, runtime_checkable


# ============================================================
# Enums
# ============================================================


class MemoryType(Enum):
    """Classification of memory types."""
    SHORT_TERM = "short_term"
    LONG_TERM = "long_term"
    EPISODIC = "episodic"
    SEMANTIC = "semantic"
    PREFERENCE = "preference"
    RELATIONSHIP = "relationship"


class ImportanceLevel(Enum):
    """Discrete importance levels for quick filtering."""
    TRIVIAL = "trivial"        # 0-19
    LOW = "low"                # 20-39
    MODERATE = "moderate"      # 40-59
    HIGH = "high"              # 60-79
    CRITICAL = "critical"      # 80-100


class ExpiryPolicy(Enum):
    """Controls when and how memories expire."""
    NEVER = "never"              # Permanent — core identity, major milestones
    SESSION = "session"          # Dies after session ends
    SHORT_LIVED = "short_lived"  # Expires after 1 hour
    DAILY = "daily"              # Expires after 24 hours
    WEEKLY = "weekly"            # Expires after 7 days
    MONTHLY = "monthly"          # Expires after 30 days
    GRADUAL = "gradual"          # Decays based on access frequency
    MANUAL = "manual"            # Only forgotten by explicit action


class MemorySource(Enum):
    """Origin of a memory."""
    USER_MESSAGE = "user_message"
    SYSTEM_INFERENCE = "system_inference"
    TOOL_OUTPUT = "tool_output"
    REFLECTION = "reflection"
    EXPLICIT_REQUEST = "explicit_request"
    CONSOLIDATION = "consolidation"


class RelationshipPhase(Enum):
    """Stages of relationship evolution."""
    STRANGER = "stranger"
    ACQUAINTANCE = "acquaintance"
    FRIEND = "friend"
    CLOSE_FRIEND = "close_friend"
    INTIMATE = "intimate"
    DEEP_BOND = "deep_bond"


class PreferenceCategory(Enum):
    """Categories of user preferences."""
    FOOD = "food"
    MUSIC = "music"
    MOVIES = "movies"
    BOOKS = "books"
    CODING = "coding"
    COMMUNICATION = "communication"
    WORK = "work"
    LEARNING = "learning"
    TOOLS = "tools"
    LIFESTYLE = "lifestyle"
    SOCIAL = "social"
    OTHER = "other"


# ============================================================
# Core data classes
# ============================================================


@dataclass
class MemoryRecord:
    """
    A single memory record with full metadata.

    This is the primary data structure for the memory system.
    It extends the basic MemoryItem from brain.interfaces with
    intelligence-layer fields.
    """
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    content: str = ""
    memory_type: MemoryType = MemoryType.SHORT_TERM
    importance: float = 0.0
    confidence: float = 1.0
    tags: List[str] = field(default_factory=list)
    source: MemorySource = MemorySource.USER_MESSAGE
    retrieval_score: float = 0.0
    expiry_policy: ExpiryPolicy = ExpiryPolicy.GRADUAL
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)
    last_accessed: float = field(default_factory=time.time)
    access_count: int = 0
    user_id: str = ""
    category: str = "general"
    metadata: Dict[str, Any] = field(default_factory=dict)
    embedding: Optional[List[float]] = None

    @property
    def importance_level(self) -> ImportanceLevel:
        """Discrete importance level derived from numeric score."""
        if self.importance >= 80:
            return ImportanceLevel.CRITICAL
        if self.importance >= 60:
            return ImportanceLevel.HIGH
        if self.importance >= 40:
            return ImportanceLevel.MODERATE
        if self.importance >= 20:
            return ImportanceLevel.LOW
        return ImportanceLevel.TRIVIAL

    @property
    def age_hours(self) -> float:
        """Age of this memory in hours."""
        return (time.time() - self.created_at) / 3600

    @property
    def staleness(self) -> float:
        """
        How stale this memory is (0.0 = fresh, 1.0 = very stale).
        Based on time since last access relative to age.
        """
        if self.age_hours < 0.001:
            return 0.0
        time_since_access = time.time() - self.last_accessed
        return min(1.0, time_since_access / (self.age_hours * 3600 + 1))

    def access(self) -> None:
        """Record an access to this memory."""
        self.last_accessed = time.time()
        self.access_count += 1

    def to_dict(self) -> Dict[str, Any]:
        """Serialize to dict for storage."""
        return {
            "id": self.id,
            "content": self.content,
            "memory_type": self.memory_type.value,
            "importance": self.importance,
            "confidence": self.confidence,
            "tags": self.tags,
            "source": self.source.value,
            "expiry_policy": self.expiry_policy.value,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "last_accessed": self.last_accessed,
            "access_count": self.access_count,
            "user_id": self.user_id,
            "category": self.category,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> MemoryRecord:
        """Deserialize from dict."""
        return cls(
            id=data.get("id", uuid.uuid4().hex[:12]),
            content=data.get("content", ""),
            memory_type=MemoryType(data.get("memory_type", "short_term")),
            importance=float(data.get("importance", 0.0)),
            confidence=float(data.get("confidence", 1.0)),
            tags=data.get("tags", []),
            source=MemorySource(data.get("source", "user_message")),
            expiry_policy=ExpiryPolicy(data.get("expiry_policy", "gradual")),
            created_at=float(data.get("created_at", time.time())),
            updated_at=float(data.get("updated_at", time.time())),
            last_accessed=float(data.get("last_accessed", time.time())),
            access_count=int(data.get("access_count", 0)),
            user_id=data.get("user_id", ""),
            category=data.get("category", "general"),
            metadata=data.get("metadata", {}),
        )


@dataclass
class ScoringFactors:
    """
    Individual scoring components for importance calculation.
    Each factor ranges 0.0–1.0; the scorer combines them into 0–100.
    """
    emotion: float = 0.0
    novelty: float = 0.0
    frequency: float = 0.0
    explicit_request: float = 0.0
    future_usefulness: float = 0.0
    relationship_impact: float = 0.0
    achievement: float = 0.0
    failure: float = 0.0
    preference_signal: float = 0.0
    goal_relevance: float = 0.0

    def to_dict(self) -> Dict[str, float]:
        return {
            "emotion": self.emotion,
            "novelty": self.novelty,
            "frequency": self.frequency,
            "explicit_request": self.explicit_request,
            "future_usefulness": self.future_usefulness,
            "relationship_impact": self.relationship_impact,
            "achievement": self.achievement,
            "failure": self.failure,
            "preference_signal": self.preference_signal,
            "goal_relevance": self.goal_relevance,
        }


@dataclass
class ScoringResult:
    """Result of importance scoring."""
    score: float
    factors: ScoringFactors
    level: ImportanceLevel
    reasoning: str


@dataclass
class RetrievalQuery:
    """Parameters for a memory retrieval request."""
    query: str
    user_id: str
    max_results: int = 10
    memory_types: Optional[List[MemoryType]] = None
    min_importance: float = 0.0
    tags: Optional[List[str]] = None
    context_hint: Optional[str] = None
    include_expired: bool = False


@dataclass
class RetrievalResult:
    """Result of a memory retrieval operation."""
    memories: List[MemoryRecord]
    query: str
    total_candidates: int
    retrieval_latency_ms: float
    strategy_used: str


@dataclass
class ConsolidationAction:
    """Describes a consolidation action to take."""
    action_type: str  # "merge" | "strengthen" | "archive" | "deduplicate"
    primary_id: str
    secondary_ids: List[str] = field(default_factory=list)
    merged_content: Optional[str] = None
    new_importance: Optional[float] = None
    reasoning: str = ""


@dataclass
class ForgettingDecision:
    """Describes a memory to forget."""
    memory_id: str
    reason: str
    category: str  # "low_value" | "old" | "irrelevant" | "duplicate" | "temporary"
    confidence: float = 1.0


@dataclass
class RelationshipState:
    """Tracks the current state of the Nyra–user relationship."""
    user_id: str = ""
    phase: RelationshipPhase = RelationshipPhase.STRANGER
    trust_level: float = 0.0
    intimacy_level: float = 0.0
    shared_experiences: int = 0
    inside_jokes: List[str] = field(default_factory=list)
    important_dates: Dict[str, str] = field(default_factory=dict)
    milestones: List[str] = field(default_factory=list)
    conversation_count: int = 0
    total_conversation_hours: float = 0.0
    last_interaction: float = 0.0
    affection_terms_used: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def bond_strength(self) -> float:
        """Composite bond strength (0.0–1.0)."""
        return min(1.0, (
            self.trust_level * 0.3
            + self.intimacy_level * 0.25
            + min(1.0, self.shared_experiences / 50) * 0.2
            + min(1.0, self.conversation_count / 100) * 0.15
            + min(1.0, len(self.inside_jokes) / 10) * 0.1
        ))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "user_id": self.user_id,
            "phase": self.phase.value,
            "trust_level": self.trust_level,
            "intimacy_level": self.intimacy_level,
            "shared_experiences": self.shared_experiences,
            "inside_jokes": self.inside_jokes,
            "important_dates": self.important_dates,
            "milestones": self.milestones,
            "conversation_count": self.conversation_count,
            "total_conversation_hours": self.total_conversation_hours,
            "last_interaction": self.last_interaction,
            "affection_terms_used": self.affection_terms_used,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> RelationshipState:
        return cls(
            user_id=data.get("user_id", ""),
            phase=RelationshipPhase(data.get("phase", "stranger")),
            trust_level=float(data.get("trust_level", 0.0)),
            intimacy_level=float(data.get("intimacy_level", 0.0)),
            shared_experiences=int(data.get("shared_experiences", 0)),
            inside_jokes=data.get("inside_jokes", []),
            important_dates=data.get("important_dates", {}),
            milestones=data.get("milestones", []),
            conversation_count=int(data.get("conversation_count", 0)),
            total_conversation_hours=float(data.get("total_conversation_hours", 0.0)),
            last_interaction=float(data.get("last_interaction", 0.0)),
            affection_terms_used=data.get("affection_terms_used", []),
            metadata=data.get("metadata", {}),
        )


@dataclass
class UserPreferences:
    """Evolving record of user preferences."""
    user_id: str = ""
    preferences: Dict[str, List[str]] = field(default_factory=dict)
    confidence: Dict[str, float] = field(default_factory=dict)
    last_updated: Dict[str, float] = field(default_factory=dict)
    mention_count: Dict[str, int] = field(default_factory=dict)

    def get_preference(self, category: str) -> List[str]:
        """Get preferences for a category."""
        return self.preferences.get(category, [])

    def get_confidence(self, category: str) -> float:
        """Get confidence for a category's preferences."""
        return self.confidence.get(category, 0.0)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "user_id": self.user_id,
            "preferences": self.preferences,
            "confidence": self.confidence,
            "last_updated": self.last_updated,
            "mention_count": self.mention_count,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> UserPreferences:
        return cls(
            user_id=data.get("user_id", ""),
            preferences=data.get("preferences", {}),
            confidence=data.get("confidence", {}),
            last_updated=data.get("last_updated", {}),
            mention_count=data.get("mention_count", {}),
        )


# ============================================================
# Protocols
# ============================================================


@runtime_checkable
class MemoryStoreProtocol(Protocol):
    """
    Protocol defining what the memory store backend must implement.
    This is the duck-typed interface the orchestrator and context
    engine already expect.
    """

    async def add(
        self,
        content: str,
        user_id: str,
        **kwargs: Any,
    ) -> Dict[str, Any]:
        """Store a new memory. Returns storage result."""
        ...

    async def search(
        self,
        query: str,
        user_id: str,
        limit: int = 10,
        **kwargs: Any,
    ) -> Any:
        """Search for memories. Returns list or dict with results."""
        ...

    async def get_all(
        self,
        user_id: str,
        **kwargs: Any,
    ) -> Any:
        """Get all memories for a user."""
        ...

    async def delete(
        self,
        memory_id: str,
        **kwargs: Any,
    ) -> bool:
        """Delete a memory by ID."""
        ...


@runtime_checkable
class ScorerProtocol(Protocol):
    """Protocol for memory importance scoring."""

    async def score(
        self,
        content: str,
        context: Optional[Dict[str, Any]] = None,
    ) -> ScoringResult:
        """Score a memory's importance."""
        ...


@runtime_checkable
class RetrieverProtocol(Protocol):
    """Protocol for memory retrieval."""

    async def retrieve(
        self,
        query: RetrievalQuery,
    ) -> RetrievalResult:
        """Retrieve relevant memories."""
        ...
