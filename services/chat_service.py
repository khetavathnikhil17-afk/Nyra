"""
Chat Service — Conversation management.

Handles conversation CRUD, message history, search,
summaries, pinning, archiving, and export.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import select, func, or_
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import ConversationModel, ConversationMessageModel

logger = logging.getLogger("nyra.services.chat")


class ChatService:
    """Manages conversations and messages."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    # ----------------------------------------------------------
    # Conversation CRUD
    # ----------------------------------------------------------

    async def create_conversation(
        self,
        user_id: str,
        *,
        title: str = "New Conversation",
    ) -> ConversationModel:
        """Create a new conversation."""
        conv = ConversationModel(user_id=user_id, title=title)
        self._db.add(conv)
        await self._db.flush()
        return conv

    async def get_conversation(
        self,
        conversation_id: str,
        *,
        user_id: Optional[str] = None,
    ) -> Optional[ConversationModel]:
        """Get a conversation by ID, optionally scoped to a user."""
        stmt = select(ConversationModel).where(
            ConversationModel.id == conversation_id,
        )
        if user_id:
            stmt = stmt.where(ConversationModel.user_id == user_id)
        result = await self._db.execute(stmt)
        return result.scalar_one_or_none()

    async def list_conversations(
        self,
        user_id: str,
        *,
        include_archived: bool = False,
        include_pinned_first: bool = True,
        offset: int = 0,
        limit: int = 50,
    ) -> List[ConversationModel]:
        """List conversations for a user."""
        stmt = (
            select(ConversationModel)
            .where(ConversationModel.user_id == user_id)
        )
        if not include_archived:
            stmt = stmt.where(ConversationModel.is_archived == False)

        if include_pinned_first:
            stmt = stmt.order_by(
                ConversationModel.is_pinned.desc(),
                ConversationModel.last_message_at.desc().nullslast(),
            )
        else:
            stmt = stmt.order_by(
                ConversationModel.last_message_at.desc().nullslast(),
            )

        stmt = stmt.offset(offset).limit(limit)
        result = await self._db.execute(stmt)
        return list(result.scalars().all())

    async def count_conversations(
        self,
        user_id: str,
        *,
        include_archived: bool = False,
    ) -> int:
        """Count conversations for a user."""
        stmt = select(func.count()).select_from(ConversationModel).where(
            ConversationModel.user_id == user_id,
        )
        if not include_archived:
            stmt = stmt.where(ConversationModel.is_archived == False)
        result = await self._db.execute(stmt)
        return result.scalar_one()

    async def update_conversation(
        self,
        conversation_id: str,
        *,
        title: Optional[str] = None,
        summary: Optional[str] = None,
    ) -> Optional[ConversationModel]:
        """Update conversation metadata."""
        conv = await self.get_conversation(conversation_id)
        if conv is None:
            return None
        if title is not None:
            conv.title = title
        if summary is not None:
            conv.summary = summary
        conv.updated_at = datetime.now(timezone.utc)
        await self._db.flush()
        return conv

    async def pin_conversation(
        self,
        conversation_id: str,
        *,
        pinned: bool = True,
    ) -> Optional[ConversationModel]:
        """Pin or unpin a conversation."""
        conv = await self.get_conversation(conversation_id)
        if conv is None:
            return None
        conv.is_pinned = pinned
        conv.updated_at = datetime.now(timezone.utc)
        await self._db.flush()
        return conv

    async def archive_conversation(
        self,
        conversation_id: str,
        *,
        archived: bool = True,
    ) -> Optional[ConversationModel]:
        """Archive or unarchive a conversation."""
        conv = await self.get_conversation(conversation_id)
        if conv is None:
            return None
        conv.is_archived = archived
        conv.updated_at = datetime.now(timezone.utc)
        await self._db.flush()
        return conv

    async def delete_conversation(self, conversation_id: str) -> bool:
        """Delete a conversation and all its messages."""
        from sqlalchemy import delete

        conv = await self.get_conversation(conversation_id)
        if conv is None:
            return False

        # Bulk delete messages (avoids N+1 fetch-then-delete loop)
        await self._db.execute(
            delete(ConversationMessageModel).where(
                ConversationMessageModel.conversation_id == conversation_id,
            ),
        )

        await self._db.delete(conv)
        await self._db.flush()
        return True

    # ----------------------------------------------------------
    # Messages
    # ----------------------------------------------------------

    async def add_message(
        self,
        conversation_id: str,
        *,
        role: str,
        content: str,
        emotion_tag: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> ConversationMessageModel:
        """Add a message to a conversation."""
        msg = ConversationMessageModel(
            conversation_id=conversation_id,
            role=role,
            content=content,
            emotion_tag=emotion_tag,
            metadata_json=metadata,
        )
        self._db.add(msg)

        # Update conversation
        conv = await self.get_conversation(conversation_id)
        if conv:
            conv.message_count += 1
            conv.last_message_at = datetime.now(timezone.utc)

        await self._db.flush()
        return msg

    async def get_messages(
        self,
        conversation_id: str,
        *,
        offset: int = 0,
        limit: int = 100,
    ) -> List[ConversationMessageModel]:
        """Get messages for a conversation, oldest first."""
        stmt = (
            select(ConversationMessageModel)
            .where(ConversationMessageModel.conversation_id == conversation_id)
            .order_by(ConversationMessageModel.created_at.asc())
            .offset(offset)
            .limit(limit)
        )
        result = await self._db.execute(stmt)
        return list(result.scalars().all())

    async def search_messages(
        self,
        user_id: str,
        query: str,
        *,
        limit: int = 20,
    ) -> List[Dict[str, Any]]:
        """Search messages across all of a user's conversations."""
        pattern = f"%{query}%"
        stmt = (
            select(ConversationMessageModel)
            .join(ConversationModel)
            .where(
                ConversationModel.user_id == user_id,
                ConversationMessageModel.content.ilike(pattern),
            )
            .order_by(ConversationMessageModel.created_at.desc())
            .limit(limit)
        )
        result = await self._db.execute(stmt)
        messages = list(result.scalars().all())

        return [
            {
                "id": m.id,
                "conversation_id": m.conversation_id,
                "role": m.role,
                "content": m.content,
                "created_at": m.created_at.isoformat(),
            }
            for m in messages
        ]

    # ----------------------------------------------------------
    # Export
    # ----------------------------------------------------------

    async def export_conversation(
        self,
        conversation_id: str,
    ) -> Optional[Dict[str, Any]]:
        """Export a conversation with all messages."""
        conv = await self.get_conversation(conversation_id)
        if conv is None:
            return None

        messages = await self.get_messages(conversation_id, limit=10000)
        return {
            "id": conv.id,
            "title": conv.title,
            "summary": conv.summary,
            "message_count": conv.message_count,
            "created_at": conv.created_at.isoformat(),
            "messages": [
                {
                    "id": m.id,
                    "role": m.role,
                    "content": m.content,
                    "emotion_tag": m.emotion_tag,
                    "created_at": m.created_at.isoformat(),
                }
                for m in messages
            ],
        }

    async def export_all_conversations(
        self,
        user_id: str,
    ) -> List[Dict[str, Any]]:
        """Export all conversations for a user."""
        convs = await self.list_conversations(
            user_id, include_archived=True, limit=10000,
        )
        exports = []
        for conv in convs:
            exp = await self.export_conversation(conv.id)
            if exp:
                exports.append(exp)
        return exports
