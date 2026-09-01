from __future__ import annotations

import logging
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Dict, List

from .interfaces import (
    Confidence,
    FeedbackRecord,
    FeedbackType,
    KnowledgeNode,
    LearnedFact,
    KnowledgeType,
    LearningSource,
)

logger = logging.getLogger("nyra.learning.feedback_processor")


class InMemoryFeedbackProcessor:
    """Processes explicit user feedback and corrections."""

    def __init__(self, knowledge_graph: object) -> None:
        self._kg = knowledge_graph
        self._feedback: Dict[str, FeedbackRecord] = {}
        self._user_feedback: Dict[str, List[str]] = defaultdict(list)

    async def process_feedback(self, feedback: FeedbackRecord) -> bool:
        self._feedback[feedback.id] = feedback
        self._user_feedback[feedback.user_id].append(feedback.id)
        feedback.processed = True
        if feedback.feedback_type == FeedbackType.CORRECTION:
            await self._handle_correction(feedback)
        elif feedback.feedback_type == FeedbackType.CONFIRMATION:
            await self._handle_confirmation(feedback)
        elif feedback.feedback_type == FeedbackType.PREFERENCE:
            await self._handle_preference(feedback)
        logger.info(
            "Processed feedback %s (type=%s, user=%s)",
            feedback.id,
            feedback.feedback_type.value,
            feedback.user_id,
        )
        return True

    async def _handle_correction(self, feedback: FeedbackRecord) -> None:
        if not feedback.corrected_value:
            return
        new_fact = LearnedFact(
            user_id=feedback.user_id,
            fact=feedback.corrected_value,
            knowledge_type=KnowledgeType.FACT,
            confidence=feedback.confidence,
            source=LearningSource.EXPLICIT_FEEDBACK,
            validated=True,
        )
        node = KnowledgeNode(
                user_id=feedback.user_id,
                knowledge_type=new_fact.knowledge_type,
                subject=feedback.target_type or "user_stated",
                predicate=feedback.target_id or "correction",
                obj=feedback.corrected_value,
                confidence=feedback.confidence,
                source=LearningSource.EXPLICIT_FEEDBACK,
                tags=["corrected"],
            )
        await self._kg.add_node(node)
        if feedback.original_value:
            existing = await self._kg.search_nodes(
                feedback.user_id, feedback.original_value, limit=5
            )
            for exp_node in existing:
                if feedback.original_value.lower() in exp_node.obj.lower():
                    exp_node.is_active = False
                    exp_node.updated_at = datetime.now(timezone.utc)
                    await self._kg.update_node(exp_node)
                    logger.info(
                        "Deactivated old fact %s due to correction", exp_node.id
                    )

    async def _handle_confirmation(self, feedback: FeedbackRecord) -> None:
        if not feedback.content:
            return
        existing = await self._kg.search_nodes(
            feedback.user_id, feedback.content, limit=5
        )
        if existing:
            node = existing[0]
            if node.confidence != Confidence.VERY_HIGH:
                conf_order = [Confidence.LOW, Confidence.MEDIUM, Confidence.HIGH, Confidence.VERY_HIGH]
                idx = conf_order.index(node.confidence)
                if idx < len(conf_order) - 1:
                    node.confidence = conf_order[idx + 1]
                    node.updated_at = datetime.now(timezone.utc)
                    await self._kg.update_node(node)
                    logger.info(
                        "Boosted confidence for node %s (now=%s)", node.id, node.confidence.value
                    )

    async def _handle_preference(self, feedback: FeedbackRecord) -> None:
        if not feedback.corrected_value:
            return
        node = KnowledgeNode(
            user_id=feedback.user_id,
            knowledge_type=KnowledgeType.PREFERENCE,
            subject="user",
            predicate="prefers",
            obj=feedback.corrected_value,
            confidence=feedback.confidence,
            source=LearningSource.EXPLICIT_FEEDBACK,
            tags=["preference"],
        )
        await self._kg.add_node(node)

    async def get_pending_feedback(
        self, user_id: str, limit: int = 100
    ) -> List[FeedbackRecord]:
        fids = self._user_feedback.get(user_id, [])
        results: List[FeedbackRecord] = []
        for fid in fids:
            fb = self._feedback.get(fid)
            if fb and not fb.processed:
                results.append(fb)
                if len(results) >= limit:
                    break
        return results

    async def get_feedback_summary(
        self, user_id: str, days: int = 30
    ) -> Dict[str, Any]:
        fids = self._user_feedback.get(user_id, [])
        type_counts: Dict[str, int] = defaultdict(int)
        total = 0
        cutoff = datetime.now(timezone.utc).timestamp() - (days * 86400)
        for fid in fids:
            fb = self._feedback.get(fid)
            if fb is None:
                continue
            if fb.created_at.timestamp() < cutoff:
                continue
            type_counts[fb.feedback_type.value] += 1
            total += 1
        return {
            "user_id": user_id,
            "total_feedback": total,
            "by_type": dict(type_counts),
            "period_days": days,
        }

    async def get_user_stats(self, user_id: str) -> Dict[str, Any]:
        fids = self._user_feedback.get(user_id, [])
        total = len(fids)
        processed = sum(1 for fid in fids if self._feedback.get(fid, FeedbackRecord()).processed)
        return {
            "user_id": user_id,
            "total_feedback": total,
            "processed": processed,
            "pending": total - processed,
        }
