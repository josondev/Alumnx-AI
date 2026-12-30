"""
GET /api/analytics  — aggregated stats for the dashboard
"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import func, select as sa_select

from app.db.database import get_session
from app.models.models import Message, Conversation, IntentEnum, SentimentEnum, FeedbackSourceEnum

router = APIRouter()


@router.get("/analytics")
async def get_analytics(db: AsyncSession = Depends(get_session)):
    # Total conversations and queries
    total_convs = (await db.execute(sa_select(func.count()).select_from(Conversation))).scalar() or 0
    total_queries = (
        await db.execute(
            sa_select(func.count()).select_from(Message).where(Message.role == "user")
        )
    ).scalar() or 0

    # Token totals
    tok_result = await db.execute(
        sa_select(
            func.sum(Message.input_tokens),
            func.sum(Message.output_tokens),
            func.sum(Message.estimated_cost_usd),
        )
    )
    row = tok_result.one()
    total_input_tokens = row[0] or 0
    total_output_tokens = row[1] or 0
    total_cost = round(row[2] or 0, 4)

    # Question types (intent distribution)
    intent_rows = (
        await db.execute(
            sa_select(Message.intent, func.count().label("cnt"))
            .where(Message.role == "user")
            .group_by(Message.intent)
        )
    ).all()
    intent_dist = {r.intent or "other": r.cnt for r in intent_rows}

    # Sentiment distribution (all messages with sentiment)
    sent_rows = (
        await db.execute(
            sa_select(Message.sentiment, func.count().label("cnt"))
            .where(Message.sentiment.isnot(None))
            .group_by(Message.sentiment)
        )
    ).all()
    sentiment_dist = {r.sentiment: r.cnt for r in sent_rows}

    # Feedback source distribution
    source_rows = (
        await db.execute(
            sa_select(Message.feedback_source, func.count().label("cnt"))
            .where(Message.feedback_source.isnot(None))
            .group_by(Message.feedback_source)
        )
    ).all()
    feedback_source_dist = {r.feedback_source or "unknown": r.cnt for r in source_rows}

    # Recent conversations (last 10 user messages with metadata)
    recent_rows = (
        await db.execute(
            sa_select(Message)
            .where(Message.role == "user")
            .order_by(Message.created_at.desc())
            .limit(10)
        )
    ).scalars().all()
    recent = [
        {
            "id": m.id,
            "content": m.content[:80] + ("…" if len(m.content) > 80 else ""),
            "intent": m.intent,
            "sentiment": m.sentiment,
            "feedback_source": m.feedback_source,
            "input_tokens": m.input_tokens,
            "output_tokens": m.output_tokens,
            "estimated_cost_usd": m.estimated_cost_usd,
            "created_at": m.created_at.isoformat(),
        }
        for m in recent_rows
    ]

    return {
        "summary": {
            "total_conversations": total_convs,
            "total_queries": total_queries,
            "total_input_tokens": total_input_tokens,
            "total_output_tokens": total_output_tokens,
            "total_tokens": total_input_tokens + total_output_tokens,
            "total_cost_usd": total_cost,
        },
        "intent_distribution": intent_dist,
        "sentiment_distribution": sentiment_dist,
        "feedback_source_distribution": feedback_source_dist,
        "recent_conversations": recent,
    }
