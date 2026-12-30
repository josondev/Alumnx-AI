"""Integration tests for POST /api/chat."""
import pytest
from unittest.mock import patch, AsyncMock


@pytest.mark.asyncio
async def test_chat_returns_answer(app_client, session_id):
    with patch("app.services.knowledge_base.retrieve_context", new_callable=AsyncMock) as mock_ctx, \
         patch("app.services.gemini_client.chat_with_context") as mock_chat, \
         patch("app.services.gemini_client.evaluate_sentiment") as mock_sent:

        mock_ctx.return_value = "Alumnx AI Labs offers the AI FDE Accelerator program."
        mock_chat.return_value = ("Alumnx AI Labs offers the AI FDE Accelerator.", (100, 50))
        mock_sent.return_value = ("happy", (10, 1))

        r = await app_client.post("/api/chat", json={
            "session_id": session_id,
            "message": "What programs does Alumnx offer?"
        })

    assert r.status_code == 200
    data = r.json()
    assert "answer" in data
    assert data["answer"] == "Alumnx AI Labs offers the AI FDE Accelerator."
    assert data["session_id"] == session_id
    assert data["sentiment"] == "happy"


@pytest.mark.asyncio
async def test_chat_token_usage_returned(app_client, session_id):
    with patch("app.services.knowledge_base.retrieve_context", new_callable=AsyncMock) as mock_ctx, \
         patch("app.services.gemini_client.chat_with_context") as mock_chat, \
         patch("app.services.gemini_client.evaluate_sentiment") as mock_sent:

        mock_ctx.return_value = "KB context"
        mock_chat.return_value = ("Answer", (200, 80))
        mock_sent.return_value = ("neutral", (15, 1))

        r = await app_client.post("/api/chat", json={
            "session_id": session_id + "_tokens",
            "message": "Tell me about Vijender"
        })

    assert r.status_code == 200
    usage = r.json()["token_usage"]
    assert usage["input_tokens"] == 215   # 200 + 15
    assert usage["output_tokens"] == 81   # 80 + 1
    assert usage["total_tokens"] == 296
    assert "estimated_cost_usd" in usage
    assert "stages" in usage


@pytest.mark.asyncio
async def test_chat_missing_message_returns_422(app_client):
    r = await app_client.post("/api/chat", json={"session_id": "abc"})
    assert r.status_code == 422


@pytest.mark.asyncio
async def test_chat_creates_conversation(app_client, session_id):
    new_session = session_id + "_new"
    with patch("app.services.knowledge_base.retrieve_context", new_callable=AsyncMock) as mock_ctx, \
         patch("app.services.gemini_client.chat_with_context") as mock_chat, \
         patch("app.services.gemini_client.evaluate_sentiment") as mock_sent:

        mock_ctx.return_value = "ctx"
        mock_chat.return_value = ("answer", (50, 20))
        mock_sent.return_value = ("happy", (5, 1))

        await app_client.post("/api/chat", json={
            "session_id": new_session,
            "message": "Hello"
        })

    # Verify conversation was persisted
    r = await app_client.get(f"/api/conversations/{new_session}")
    assert r.status_code == 200
    messages = r.json()["messages"]
    assert len(messages) >= 2   # user + assistant
