from datetime import datetime, timezone, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, cast, Date

from api.auth import get_current_user
from database.engine import get_db
from database.models import (
    UserModel,
    ConversationModel,
    ConversationMessageModel,
    UserProfileModel,
)

router = APIRouter(prefix="/api/v1/brain", tags=["brain"])


@router.get("/status")
async def brain_status(
    user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    total_conversations = await db.execute(
        select(func.count()).select_from(ConversationModel).where(
            ConversationModel.user_id == user.id
        ),
    )
    total_messages = await db.execute(
        select(func.count()).select_from(ConversationMessageModel).join(
            ConversationModel, ConversationMessageModel.conversation_id == ConversationModel.id
        ).where(ConversationModel.user_id == user.id),
    )
    return {
        "user": user.username,
        "total_conversations": total_conversations.scalar_one(),
        "total_messages": total_messages.scalar_one(),
        "status": "active",
    }


@router.get("/context")
async def brain_context(
    user: UserModel = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Brain context endpoint — returns mood, relationship data, memory stats, and timeline."""
    # Counts
    total_conversations_r = await db.execute(
        select(func.count()).select_from(ConversationModel).where(
            ConversationModel.user_id == user.id,
        ),
    )
    total_conversations = total_conversations_r.scalar_one()

    total_messages_r = await db.execute(
        select(func.count()).select_from(ConversationMessageModel)
        .join(ConversationModel, ConversationMessageModel.conversation_id == ConversationModel.id)
        .where(ConversationModel.user_id == user.id),
    )
    total_messages = total_messages_r.scalar_one()

    # Recent messages (last 10)
    recent_r = await db.execute(
        select(ConversationMessageModel)
        .join(ConversationModel, ConversationMessageModel.conversation_id == ConversationModel.id)
        .where(ConversationModel.user_id == user.id)
        .order_by(ConversationMessageModel.created_at.desc())
        .limit(10),
    )
    recent_messages = recent_r.scalars().all()

    # Today's messages
    today_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    today_r = await db.execute(
        select(ConversationMessageModel)
        .join(ConversationModel, ConversationMessageModel.conversation_id == ConversationModel.id)
        .where(
            ConversationModel.user_id == user.id,
            ConversationMessageModel.created_at >= today_start,
        )
        .order_by(ConversationMessageModel.created_at.desc())
        .limit(5),
    )
    today_messages = today_r.scalars().all()

    # Memory timeline (messages per day, last 30 days)
    thirty_days_ago = datetime.now(timezone.utc) - timedelta(days=30)
    timeline_r = await db.execute(
        select(
            cast(ConversationMessageModel.created_at, Date).label("day"),
            func.count().label("count"),
        )
        .join(ConversationModel, ConversationMessageModel.conversation_id == ConversationModel.id)
        .where(
            ConversationModel.user_id == user.id,
            ConversationMessageModel.created_at >= thirty_days_ago,
        )
        .group_by(cast(ConversationMessageModel.created_at, Date))
        .order_by(cast(ConversationMessageModel.created_at, Date)),
    )
    timeline_rows = timeline_r.all()

    # Profile for relationship data
    profile_r = await db.execute(
        select(UserProfileModel).where(UserProfileModel.user_id == user.id),
    )
    profile = profile_r.scalar_one_or_none()

    # Build response
    recent_memories = [
        {"content": m.content, "created_at": m.created_at.isoformat()}
        for m in recent_messages
    ]

    today_summary = None
    if today_messages:
        today_summary = f"{len(today_messages)} messages today"

    insights = []
    if total_conversations > 0:
        insights.append(f"You have {total_conversations} conversations")
    if total_messages > 100:
        insights.append("You're an active communicator")
    if profile and profile.pronouns:
        insights.append(f"Pronouns: {profile.pronouns}")

    memory_timeline = [
        {"date": str(row.day), "count": row.count}
        for row in timeline_rows
    ]

    # Compute simple relationship score based on activity
    relationship_score = min(100.0, total_messages * 0.5) if total_messages else 0.0

    return {
        # ContextData fields (useConversation.ts)
        "mood": None,
        "relationship_stage": "developing" if total_conversations > 5 else "new",
        "recent_memories": recent_memories,
        "today_summary": today_summary,
        "insights": insights,
        "memory_timeline": memory_timeline,
        # useSettings.ts fields
        "total_memories": total_messages,
        "relationship_score": relationship_score,
        # useMemory.ts (MemoryStats) fields
        "pinned_memories": 0,
        "projects": 0,
        "preferences": 0,
        "longest_conversation": total_conversations,
        "avg_confidence": 0.7,
    }
