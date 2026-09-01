"""
Nyra Memory Intelligence Layer.

Provides intelligent memory management on top of the Mem0 storage backend.
Handles importance scoring, hybrid retrieval, consolidation, forgetting,
relationship tracking, and preference management.
"""

from memory.consolidator import MemoryConsolidator
from memory.embedding import EmbeddingService
from memory.forgetting import MemoryForgetter
from memory.interfaces import (
    ConsolidationAction,
    ExpiryPolicy,
    ForgettingDecision,
    ImportanceLevel,
    MemoryRecord,
    MemorySource,
    MemoryType,
    PreferenceCategory,
    RelationshipPhase,
    RelationshipState,
    RetrievalQuery,
    RetrievalResult,
    ScoringFactors,
    ScoringResult,
    UserPreferences,
)
from memory.memory_classifier import MemoryClassifier
from memory.memory_manager import MemoryManager
from memory.preferences import PreferenceEngine
from memory.reranker import MemoryReranker
from memory.relationship import RelationshipEngine
from memory.retriever import HybridRetriever
from memory.scorer import MemoryScorer

__all__ = [
    # Manager
    "MemoryManager",
    # Core types
    "MemoryRecord",
    "MemoryType",
    "MemorySource",
    "ExpiryPolicy",
    "ImportanceLevel",
    # Scoring
    "MemoryScorer",
    "ScoringFactors",
    "ScoringResult",
    # Classification
    "MemoryClassifier",
    # Embedding
    "EmbeddingService",
    # Retrieval
    "HybridRetriever",
    "RetrievalQuery",
    "RetrievalResult",
    # Reranking
    "MemoryReranker",
    # Consolidation
    "MemoryConsolidator",
    "ConsolidationAction",
    # Forgetting
    "MemoryForgetter",
    "ForgettingDecision",
    # Relationship
    "RelationshipEngine",
    "RelationshipState",
    "RelationshipPhase",
    # Preferences
    "PreferenceEngine",
    "UserPreferences",
    "PreferenceCategory",
]
