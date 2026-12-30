"""
POST /api/chat  — main conversational endpoint
"""
import logging
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.db.database import get_session
from app.models.models import (
    Conversation, Message, IntentEnum, SentimentEnum, FeedbackSourceEnum
)
from app.services import knowledge_base, gemini_client
from app.services.token_tracker import TokenUsage

logger = logging.getLogger(__name__)
router = APIRouter()

# Keywords that indicate the user is asking about jobs / their resume
_JOB_KEYWORDS = {
    "job", "jobs", "apply", "role", "position", "opening", "career",
    "resume", "cv", "hire", "hiring", "opportunity", "opportunities",
    "work", "vacancy", "vacancies",
}


def _is_job_query(message: str) -> bool:
    words = set(message.lower().split())
    return bool(words & _JOB_KEYWORDS)


def _extract_resume_context(history: list[dict]) -> str | None:
    """
    Look back through history for a resume message and return its content
    so the chat agent can use it when answering job-related follow-ups.
    """
    for m in reversed(history):
        if m["role"] == "user" and m["content"].startswith("📄"):
            return m["content"]
    return None


class ChatRequest(BaseModel):
    session_id: str
    message: str


class ChatResponse(BaseModel):
    session_id: str
    answer: str
    token_usage: dict
    sentiment: str
    conversation_id: int


@router.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest, db: AsyncSession = Depends(get_session)):
    # 1. Get or create conversation
    result = await db.execute(
        select(Conversation).where(Conversation.session_id == req.session_id)
    )
    conv = result.scalars().first()
    if not conv:
        conv = Conversation(session_id=req.session_id)
        db.add(conv)
        await db.commit()
        await db.refresh(conv)

    # 2. Load message history
    hist_result = await db.execute(
        select(Message)
        .where(Message.conversation_id == conv.id)
        .order_by(Message.created_at)
    )
    all_messages = hist_result.scalars().all()
    history = [{"role": m.role, "content": m.content} for m in all_messages]

    tracker = TokenUsage()

    # 3. Build context
    #    - Always retrieve KB chunks for the query
    #    - If the user is asking about jobs AND there's a resume in history,
    #      prepend the resume summary so the agent can reason about fit
    kb_context = await knowledge_base.retrieve_context(req.message)

    extra_context = ""
    if _is_job_query(req.message):
        resume_ctx = _extract_resume_context(history)
        if resume_ctx:
            extra_context = f"\nResume on file for this user:\n{resume_ctx}\n"

    context = (extra_context + "\n" + kb_context).strip()

    # 4. Generate answer
    answer, (in_tok, out_tok) = gemini_client.chat_with_context(
        user_message=req.message,
        context=context,
        history=history,
    )
    tracker.add_stage("rag_chat", in_tok, out_tok)

    # 5. Classify sentiment
    sentiment_label, (s_in, s_out) = gemini_client.evaluate_sentiment(req.message)
    tracker.add_stage("sentiment", s_in, s_out)

    # 6. Detect intent
    intent = IntentEnum.resume if _is_job_query(req.message) else IntentEnum.knowledge

    # 7. Persist user message
    db.add(Message(
        conversation_id=conv.id,
        role="user",
        content=req.message,
        intent=intent,
        sentiment=SentimentEnum(sentiment_label),
        feedback_source=FeedbackSourceEnum.ai,
        input_tokens=in_tok,
        output_tokens=0,
        estimated_cost_usd=0,
    ))

    # 8. Persist assistant message
    db.add(Message(
        conversation_id=conv.id,
        role="assistant",
        content=answer,
        intent=intent,
        input_tokens=0,
        output_tokens=out_tok,
        estimated_cost_usd=tracker.estimated_cost_usd,
    ))
    await db.commit()

    return ChatResponse(
        session_id=req.session_id,
        answer=answer,
        token_usage=tracker.to_dict(),
        sentiment=sentiment_label,
        conversation_id=conv.id,
    )
