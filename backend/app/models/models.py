from sqlmodel import SQLModel, Field, Relationship
from typing import Optional, List
from datetime import datetime, timezone
from enum import Enum
import uuid


def utcnow():
    return datetime.now(timezone.utc)


class SentimentEnum(str, Enum):
    happy = "happy"
    neutral = "neutral"
    not_happy = "not_happy"


class FeedbackSourceEnum(str, Enum):
    human = "human"
    ai = "ai"


class IntentEnum(str, Enum):
    knowledge = "knowledge"
    resume = "resume"
    greeting = "greeting"
    other = "other"


# ---------------------------------------------------------------------------
# Conversation
# ---------------------------------------------------------------------------
class Conversation(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    session_id: str = Field(index=True, default_factory=lambda: str(uuid.uuid4()))
    user_identifier: Optional[str] = None  # optional name/email from greeting
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)

    messages: List["Message"] = Relationship(back_populates="conversation")


# ---------------------------------------------------------------------------
# Message
# ---------------------------------------------------------------------------
class Message(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    conversation_id: int = Field(foreign_key="conversation.id", index=True)
    role: str  # "user" | "assistant"
    content: str
    intent: Optional[IntentEnum] = None

    # token tracking
    input_tokens: int = 0
    output_tokens: int = 0
    estimated_cost_usd: float = 0.0

    # sentiment
    sentiment: Optional[SentimentEnum] = None
    feedback_source: Optional[FeedbackSourceEnum] = None

    created_at: datetime = Field(default_factory=utcnow)

    conversation: Optional[Conversation] = Relationship(back_populates="messages")
