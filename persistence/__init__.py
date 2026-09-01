"""
AI State Persistence — SQLAlchemy models, service, checkpointing, recovery.

Provides durable storage for all AI subsystem state:
- Emotion snapshots, mood, relationship state
- Personality traits, adaptation profiles
- Learning progress, knowledge graph nodes
- Conversation summaries
- Reflection results
- Working memory cache
- Long-term memory metadata

Design principles:
- Reuse existing to_dict()/from_dict() serialization
- Never duplicate state fields
- Support full restoration after restart
- Automatic checkpointing after each pipeline run
"""

from persistence.models import (
    AIStateModel,
    AIMemoryMetadataModel,
    ConversationSummaryModel,
)
from persistence.service import AIStatePersistenceService
from persistence.checkpoint import AICheckpointManager
from persistence.recovery import AIStateRecoveryService

__all__ = [
    "AIStateModel",
    "AIMemoryMetadataModel",
    "ConversationSummaryModel",
    "AIStatePersistenceService",
    "AICheckpointManager",
    "AIStateRecoveryService",
]
