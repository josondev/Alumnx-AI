"""Integration tests for POST /api/feedback and GET /api/analytics."""
import pytest
from unittest.mock import patch, AsyncMock


async def _send_chat(client, session_id, message="Hello"):
    with patch("app.services.knowledge_base.retrieve_context", new_callable=AsyncMock) as mc, \
         patch("app.services.gemini_client.chat_with_context") as mch, \
         patch("app.services.gemini_client.evaluate_sentiment") as ms:
        mc.return_value = "context"
        mch.return_value = ("answer", (50, 20))
        ms.return_value = ("neutral", (5, 1))
        r = await client.post("/api/chat", json={"session_id": session_id, "message": message})
    return r.json()


@pytest.mark.asyncio
async def test_feedback_happy(app_client):
    chat = await _send_chat(app_client, "sess_fb_1")
    conv_r = await app_client.get(f"/api/conversations/sess_fb_1")
    asst_msg = next(m for m in conv_r.json()["messages"] if m["role"] == "assistant")

    r = await app_client.post("/api/feedback", json={
        "message_id": asst_msg["id"],
        "sentiment": "happy"
    })
    assert r.status_code == 200
    assert r.json()["sentiment"] == "happy"
    assert r.json()["source"] == "human"


@pytest.mark.asyncio
async def test_feedback_invalid_sentiment(app_client):
    r = await app_client.post("/api/feedback", json={
        "message_id": 999,
        "sentiment": "ecstatic"   # not a valid enum value
    })
    assert r.status_code == 400


@pytest.mark.asyncio
async def test_feedback_nonexistent_message(app_client):
    r = await app_client.post("/api/feedback", json={
        "message_id": 99999,
        "sentiment": "happy"
    })
    assert r.status_code == 404


@pytest.mark.asyncio
async def test_analytics_returns_summary(app_client):
    await _send_chat(app_client, "sess_analytics_1", "What is Alumnx?")
    r = await app_client.get("/api/analytics")
    assert r.status_code == 200
    data = r.json()
    assert "summary" in data
    assert "total_conversations" in data["summary"]
    assert "total_queries" in data["summary"]
    assert "total_tokens" in data["summary"]
    assert "sentiment_distribution" in data
    assert "feedback_source_distribution" in data
    assert "recent_conversations" in data
