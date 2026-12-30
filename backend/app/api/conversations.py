"""
GET /api/conversations/{session_id}  — load history for a session
"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.db.database import get_session
from app.models.models import Conversation, Message

router = APIRouter()


@router.get("/conversations/{session_id}")
async def get_conversation(session_id: str, db: AsyncSession = Depends(get_session)):
    result = await db.execute(
        select(Conversation).where(Conversation.session_id == session_id)
    )
    conv = result.scalars().first()
    if not conv:
        return {"session_id": session_id, "messages": []}

    msgs_result = await db.execute(
        select(Message)
        .where(Message.conversation_id == conv.id)
        .order_by(Message.created_at)
    )
    messages = msgs_result.scalars().all()

    return {
        "session_id": session_id,
        "conversation_id": conv.id,
        "messages": [
            {
                "id": m.id,
                "role": m.role,
                "content": m.content,
                "intent": m.intent,
                "sentiment": m.sentiment,
                "feedback_source": m.feedback_source,
                "input_tokens": m.input_tokens,
                "output_tokens": m.output_tokens,
                "estimated_cost_usd": m.estimated_cost_usd,
                "created_at": m.created_at.isoformat(),
            }
            for m in messages
        ],
    }
