"""
Integration tests for GET /api/conversations/{session_id}.
"""
import pytest
from unittest.mock import patch, AsyncMock


async def _send_chat(client, session_id, message="Hello Alumnx"):
    with patch("app.services.knowledge_base.retrieve_context", new_callable=AsyncMock) as mc, \
         patch("app.services.gemini_client.chat_with_context") as mch, \
         patch("app.services.gemini_client.evaluate_sentiment") as ms:
        mc.return_value = "KB context"
        mch.return_value = ("Test answer", (60, 30))
        ms.return_value = ("happy", (5, 1))
        await client.post("/api/chat", json={"session_id": session_id, "message": message})


@pytest.mark.asyncio
async def test_conversation_unknown_session_returns_empty(app_client):
    r = await app_client.get("/api/conversations/nonexistent_session_xyz")
    assert r.status_code == 200
    data = r.json()
    assert data["messages"] == []


@pytest.mark.asyncio
async def test_conversation_has_user_and_assistant_messages(app_client):
    sid = "sess_conv_check"
    await _send_chat(app_client, sid, "What is Alumnx?")
    r = await app_client.get(f"/api/conversations/{sid}")
    msgs = r.json()["messages"]
    roles = [m["role"] for m in msgs]
    assert "user" in roles
    assert "assistant" in roles


@pytest.mark.asyncio
async def test_conversation_message_order(app_client):
    sid = "sess_conv_order"
    await _send_chat(app_client, sid, "First message")
    await _send_chat(app_client, sid, "Second message")
    r = await app_client.get(f"/api/conversations/{sid}")
    msgs = r.json()["messages"]
    user_msgs = [m for m in msgs if m["role"] == "user"]
    assert user_msgs[0]["content"] == "First message"
    assert user_msgs[1]["content"] == "Second message"


@pytest.mark.asyncio
async def test_conversation_message_has_token_fields(app_client):
    sid = "sess_conv_tokens"
    await _send_chat(app_client, sid)
    r = await app_client.get(f"/api/conversations/{sid}")
    msgs = r.json()["messages"]
    for m in msgs:
        assert "input_tokens" in m
        assert "output_tokens" in m
        assert "estimated_cost_usd" in m


@pytest.mark.asyncio
async def test_conversation_session_id_in_response(app_client):
    sid = "sess_conv_id_check"
    await _send_chat(app_client, sid)
    r = await app_client.get(f"/api/conversations/{sid}")
    assert r.json()["session_id"] == sid


@pytest.mark.asyncio
async def test_conversation_history_persists_across_calls(app_client):
    """Same session_id on two separate chat calls should accumulate messages."""
    import time
    sid = f"sess_conv_persist_{int(time.time())}"  # unique per run
    await _send_chat(app_client, sid, "Message one")
    await _send_chat(app_client, sid, "Message two")
    r = await app_client.get(f"/api/conversations/{sid}")
    user_msgs = [m for m in r.json()["messages"] if m["role"] == "user"]
    assert len(user_msgs) == 2
