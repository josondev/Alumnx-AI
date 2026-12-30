"""
POST /api/feedback  — human-provided feedback on a message
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.db.database import get_session
from app.models.models import Message, SentimentEnum, FeedbackSourceEnum

router = APIRouter()


class FeedbackRequest(BaseModel):
    message_id: int
    sentiment: str  # "happy" | "neutral" | "not_happy"


class FeedbackResponse(BaseModel):
    message_id: int
    sentiment: str
    source: str


@router.post("/feedback", response_model=FeedbackResponse)
async def submit_feedback(req: FeedbackRequest, db: AsyncSession = Depends(get_session)):
    if req.sentiment not in ("happy", "neutral", "not_happy"):
        raise HTTPException(status_code=400, detail="Invalid sentiment value.")

    result = await db.execute(select(Message).where(Message.id == req.message_id))
    msg = result.scalars().first()
    if not msg:
        raise HTTPException(status_code=404, detail="Message not found.")

    msg.sentiment = SentimentEnum(req.sentiment)
    msg.feedback_source = FeedbackSourceEnum.human
    db.add(msg)
    await db.commit()

    return FeedbackResponse(
        message_id=msg.id,
        sentiment=msg.sentiment,
        source="human",
    )
