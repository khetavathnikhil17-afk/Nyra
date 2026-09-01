from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete

from api.auth import get_current_user
from database.engine import get_db
from database.models import UserModel, ConversationModel, ConversationMessageModel

router = APIRouter(prefix="/api/v1/memory", tags=["memory"])


class AddMemoryRequest(BaseModel):
    content: str
    role: str = "user"


@router.get("")
async def list_memories(
    user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    conversation_id: Optional[str] = Query(None),
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
):
    stmt = (
        select(ConversationMessageModel)
        .join(ConversationModel, ConversationMessageModel.conversation_id == ConversationModel.id)
        .where(ConversationModel.user_id == user.id)
    )
    if conversation_id:
        stmt = stmt.where(ConversationMessageModel.conversation_id == conversation_id)
    stmt = stmt.order_by(ConversationMessageModel.created_at.desc()).offset(offset).limit(limit)

    result = await db.execute(stmt)
    messages = result.scalars().all()
    return {
        "memories": [
            {
                "id": m.id,
                "conversation_id": m.conversation_id,
                "role": m.role,
                "content": m.content,
                "emotion_tag": m.emotion_tag,
                "created_at": m.created_at.isoformat(),
            }
            for m in messages
        ],
    }


@router.post("")
async def add_memory(
    req: AddMemoryRequest,
    user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from services.chat_service import ChatService
    service = ChatService(db)
    conversations = await service.list_conversations(user.id, limit=1)
    if not conversations:
        conv = await service.create_conversation(user.id)
    else:
        conv = conversations[0]
    msg = await service.add_message(
        conv.id,
        role=req.role,
        content=req.content,
    )
    return {"message": "Memory added", "id": msg.id, "conversation_id": conv.id}


@router.delete("/{memory_id}")
async def delete_memory(
    memory_id: str,
    user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Delete a single memory message by ID."""
    result = await db.execute(
        select(ConversationMessageModel)
        .join(ConversationModel, ConversationMessageModel.conversation_id == ConversationModel.id)
        .where(
            ConversationMessageModel.id == memory_id,
            ConversationModel.user_id == user.id,
        ),
    )
    msg = result.scalar_one_or_none()
    if msg is None:
        raise HTTPException(status_code=404, detail="Memory not found")

    await db.delete(msg)
    await db.flush()
    return {"message": "Memory deleted"}
