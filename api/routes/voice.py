from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from api.auth import get_current_user
from database.engine import get_db
from database.models import UserModel, ConversationModel, ConversationMessageModel

router = APIRouter(prefix="/api/v1/voice", tags=["voice"])


@router.get("/sessions")
async def list_voice_sessions(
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
        "sessions": [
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


@router.post("/sessions")
async def create_voice_session(
    current_user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from services.chat_service import ChatService
    service = ChatService(db)
    conv = await service.create_conversation(current_user.id, title="Voice Session")
    return {
        "session_id": conv.id,
        "title": conv.title,
        "message": "Voice session created",
    }
