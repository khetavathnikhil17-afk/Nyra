from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from api.auth import get_current_user
from database.engine import get_db
from database.models import UserModel, ConversationModel, ConversationMessageModel

router = APIRouter(prefix="/api/v1/agents", tags=["agents"])


@router.get("")
async def list_agents(
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    conversations = await db.execute(
        select(ConversationModel)
        .where(ConversationModel.user_id == current_user.id)
        .order_by(ConversationModel.updated_at.desc())
        .limit(50),
    )
    convs = conversations.scalars().all()
    return {
        "agents": [
            {
                "id": c.id,
                "title": c.title,
                "message_count": c.message_count,
                "last_message_at": c.last_message_at.isoformat() if c.last_message_at else None,
                "is_pinned": c.is_pinned,
                "is_archived": c.is_archived,
            }
            for c in convs
        ],
    }


@router.post("")
async def create_agent(
    title: str = "New conversation",
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Create a new conversation (agent)."""
    conv = ConversationModel(user_id=current_user.id, title=title)
    db.add(conv)
    await db.flush()
    return {"id": conv.id, "title": conv.title}


@router.get("/{agent_id}")
async def get_agent(
    agent_id: str,
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(ConversationModel).where(
            ConversationModel.id == agent_id,
            ConversationModel.user_id == current_user.id,
        ),
    )
    conv = result.scalar_one_or_none()
    if conv is None:
        return {"agent_id": agent_id, "message": "Agent not found"}
    return {
        "agent_id": conv.id,
        "title": conv.title,
        "summary": conv.summary,
        "message_count": conv.message_count,
        "is_pinned": conv.is_pinned,
        "is_archived": conv.is_archived,
        "created_at": conv.created_at.isoformat(),
        "updated_at": conv.updated_at.isoformat(),
    }


@router.delete("/{agent_id}")
async def delete_agent(
    agent_id: str,
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Delete a conversation and all its messages."""
    result = await db.execute(
        select(ConversationModel).where(
            ConversationModel.id == agent_id,
            ConversationModel.user_id == current_user.id,
        ),
    )
    conv = result.scalar_one_or_none()
    if conv is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    # Delete all messages in this conversation
    from sqlalchemy import delete
    await db.execute(
        delete(ConversationMessageModel).where(
            ConversationMessageModel.conversation_id == agent_id,
        ),
    )
    await db.delete(conv)
    await db.flush()
    return {"message": "Conversation deleted"}
