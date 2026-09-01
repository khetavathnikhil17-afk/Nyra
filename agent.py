from dotenv import load_dotenv

from livekit import agents
from livekit.agents import AgentSession, Agent, RoomInputOptions, ChatContext
from livekit.plugins import (
    noise_cancellation,

)
from livekit.plugins import google
from prompts import AGENT_INSTRUCTION, SESSION_INSTRUCTION
from tools import get_weather, search_web, send_email
from brain.orchestrator import BrainOrchestrator
from brain.input_analyzer import InputAnalyzer
from brain.reasoning_engine import ReasoningEngine
from brain.planner import Planner
from brain.response_composer import ResponseComposer
from brain.context_engine import ContextEngine
from brain.memory_graph import MemoryGraphEngine
from brain.background_consolidator import BackgroundConsolidator
from brain.relationship_engine import RelationshipEngine
from brain.timeline_engine import TimelineEngine
from brain.personal_history import PersonalHistoryEngine
from brain.routines import RoutinesEngine
from brain.milestone_detector import MilestoneDetector
from memory.retriever import HybridRetriever
from memory.scorer import MemoryScorer
from memory.consolidator import MemoryConsolidator
from memory.forgetting import MemoryForgetter
from memory.embedding import EmbeddingService
from memory.interfaces import MemoryRecord, MemoryType, ImportanceLevel, ExpiryPolicy, MemorySource, RelationshipPhase
from emotion.engine import EmotionEngine
from personality.engine import PersonalityEngine
from learning.learning_engine import LearningEngine
from persistence.service import AIStatePersistenceService
from persistence.checkpoint import AICheckpointManager
from persistence.recovery import AIStateRecoveryService
import os
import json
import logging
import asyncio
from typing import Optional, Dict, Any, List

load_dotenv()

logger = logging.getLogger("nyra.agent")


class Assistant(Agent):
    def __init__(self, chat_ctx=None, user_id: str = "default_user", *, orchestrator: Optional[BrainOrchestrator] = None) -> None:
        self.user_id = user_id
        self._orchestrator = orchestrator

        memory_store = _build_memory_store()
        emotion_engine = EmotionEngine()
        personality_engine = PersonalityEngine()
        learning_engine = LearningEngine()

        if self._orchestrator is None:
            self._orchestrator = BrainOrchestrator(
                memory_store=memory_store,
                emotion_engine=emotion_engine,
                personality_engine=personality_engine,
                learning_engine=learning_engine,
                enable_long_term=True,
            )

        super().__init__(
            instructions=AGENT_INSTRUCTION,
            llm=google.beta.realtime.RealtimeModel(
                voice="Despina",
            ),
            tools=[
                get_weather,
                search_web,
                send_email,
            ],
            chat_ctx=chat_ctx,
        )


def _build_memory_store() -> Any:
    retriever = HybridRetriever()
    scorer = MemoryScorer()
    consolidator = MemoryConsolidator()
    forgetter = MemoryForgetter()
    embedding_service = EmbeddingService()

    class InternalMemoryStore:
        def __init__(self, retriever, scorer, consolidator, forgetter, embedding):
            self._retriever = retriever
            self._scorer = scorer
            self._consolidator = consolidator
            self._forgetter = forgetter
            self._embedding = embedding
            self._memories: Dict[str, List[MemoryRecord]] = {}

        async def add(self, content: str, user_id: str, importance: float = 50.0, **kwargs) -> str:
            from memory.interfaces import MemoryRecord, MemoryType, ImportanceLevel, ExpiryPolicy, MemorySource
            import time, uuid
            now = time.time()
            mem = MemoryRecord(
                id=str(uuid.uuid4()),
                user_id=user_id,
                content=content,
                memory_type=MemoryType.LONG_TERM,
                importance=importance,
                confidence=1.0,
                category=kwargs.get("category", "general"),
                tags=kwargs.get("tags", []),
                source=MemorySource.USER_MESSAGE,
                expiry_policy=ExpiryPolicy.GRADUAL,
                created_at=now,
                last_accessed=now,
                access_count=0,
            )
            self._memories.setdefault(user_id, []).append(mem)
            return mem.id

        async def get_all(self, user_id: str, filters: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
            memories = self._memories.get(user_id, [])
            return {
                "results": [
                    {
                        "memory": m.content,
                        "updated_at": m.created_at,
                        "importance": m.importance,
                        "id": m.id,
                    }
                    for m in memories
                ],
                "count": len(memories),
            }

        async def retrieve(self, query: str, user_id: str, limit: int = 10) -> List[MemoryRecord]:
            from memory.interfaces import RetrievalQuery
            memories = self._memories.get(user_id, [])
            if not memories:
                return []
            query_obj = RetrievalQuery(
                query=query,
                user_id=user_id,
                max_results=limit,
                min_importance=0.0,
            )
            result = await self._retriever.retrieve(query_obj, candidate_memories=memories)
            return result.memories

        async def consolidate(self, user_id: str) -> List[str]:
            memories = self._memories.get(user_id, [])
            if not memories:
                return []
            actions = await self._consolidator.consolidate(memories)
            applied = []
            for action in actions:
                if action.action_type == "deduplicate":
                    for sid in action.secondary_ids:
                        self._memories[user_id] = [
                            m for m in self._memories.get(user_id, []) if m.id != sid
                        ]
                    applied.append(f"deduplicate:{action.primary_id}")
                elif action.action_type == "merge":
                    primary = next(
                        (m for m in self._memories.get(user_id, []) if m.id == action.primary_id),
                        None,
                    )
                    if primary and action.merged_content:
                        primary.content = action.merged_content
                        primary.importance = min(100.0, action.new_importance or primary.importance)
                    applied.append(f"merge:{action.primary_id}")
                elif action.action_type == "strengthen":
                    for m in self._memories.get(user_id, []):
                        if m.id == action.primary_id:
                            m.importance = min(100.0, action.new_importance or m.importance)
                    applied.append(f"strengthen:{action.primary_id}")
                elif action.action_type == "archive":
                    self._memories[user_id] = [
                        m for m in self._memories.get(user_id, []) if m.id != action.primary_id
                    ]
                    applied.append(f"archive:{action.primary_id}")
            return applied

        async def forget(self, user_id: str, memory_id: str) -> bool:
            memories = self._memories.get(user_id, [])
            for i, m in enumerate(memories):
                if m.id == memory_id:
                    del memories[i]
                    return True
            return False

        async def search(self, query: str, user_id: str, limit: int = 10) -> List[MemoryRecord]:
            return await self.retrieve(query, user_id, limit)

    return InternalMemoryStore(retriever, scorer, consolidator, forgetter, embedding_service)


async def entrypoint(ctx: agents.JobContext):
    room_name = ctx.room.name if hasattr(ctx, 'room') and ctx.room else "default"
    user_id = f"user_{room_name}"

    orchestrator = BrainOrchestrator(enable_long_term=True)

    assistant = Assistant(user_id=user_id, orchestrator=orchestrator)

    session = AgentSession()

    initial_ctx = ChatContext()

    try:
        mem0_response = await assistant._orchestrator._memory_store.get_all(user_id) if hasattr(assistant, '_orchestrator') else {"results": []}
        results = mem0_response.get("results", []) if mem0_response else []
        if results:
            memory_str = json.dumps(results)
            initial_ctx.add_message(
                role="assistant",
                content=f"The user has previous context: {memory_str}.",
            )
    except Exception as exc:
        logger.warning("Failed to load memory for %s: %s", user_id, exc)

    await session.start(
        room=ctx.room,
        agent=assistant,
        room_input_options=RoomInputOptions(
            video_enabled=True,
            noise_cancellation=noise_cancellation.BVC(),
        ),
    )

    await ctx.connect()

    await session.generate_reply(
        instructions=SESSION_INSTRUCTION,
    )

    async def shutdown_hook():
        logger.info("Shutting down, saving chat context to memory...")
        try:
            chat_ctx = session._agent.chat_ctx
            if chat_ctx is None:
                return

            messages_formatted: List[Dict[str, str]] = []

            for item in chat_ctx.items:
                if not hasattr(item, 'role') or not hasattr(item, 'content'):
                    continue
                content_str = (
                    ''.join(item.content)
                    if isinstance(item.content, list)
                    else str(item.content)
                )

                if not content_str.strip():
                    continue

                if item.role in ('user', 'assistant'):
                    messages_formatted.append({
                        "role": item.role,
                        "content": content_str.strip(),
                    })

            if messages_formatted and hasattr(assistant, '_orchestrator'):
                store = assistant._orchestrator._memory_store
                for msg in messages_formatted:
                    await store.add(
                        content=f"{msg['role']}: {msg['content']}",
                        user_id=user_id,
                        importance=50.0,
                        category="conversation",
                        tags=["conversation", "chat_history"],
                    )
                await store.consolidate(user_id)
                logger.info("Chat context saved to memory for %s (%d messages)", user_id, len(messages_formatted))
        except Exception as exc:
            logger.warning("Failed to save chat context to memory: %s", exc)

    ctx.add_shutdown_callback(shutdown_hook)


if __name__ == "__main__":
    agents.cli.run_app(agents.WorkerOptions(entrypoint_fnc=entrypoint))