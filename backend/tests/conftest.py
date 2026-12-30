"""
Shared pytest fixtures.
All fixtures that touch the DB or Gemini are mocked so tests run
offline with no API keys needed.
"""
import pytest
import pytest_asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from httpx import AsyncClient, ASGITransport

# ── App bootstrap ─────────────────────────────────────────────────────────────
# Patch Gemini client creation at import time so no real API key is needed.
import os
os.environ.setdefault("GEMINI_API_KEY", "test-key")
os.environ.setdefault("GEMINI_BASE_URL", "https://fde-talent-hunt-geminikeys.onrender.com")
os.environ.setdefault("ALUMNX_MCP_URL", "https://api.alumnx.com/mcp/test")
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///./test_alumnx.db")
os.environ.setdefault("KB_DOC_URL", "")


@pytest.fixture(scope="session", autouse=True)
def mock_gemini_client():
    """Replace the google-genai client with a mock for the whole test session."""
    mock_resp = MagicMock()
    mock_resp.text = "This is a test answer from Alumnx AI Labs."
    mock_resp.usage_metadata.prompt_token_count = 100
    mock_resp.usage_metadata.candidates_token_count = 50

    mock_embed_resp = MagicMock()
    mock_embed_resp.embeddings = [MagicMock(values=[0.1] * 768)]

    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = mock_resp
    mock_client.models.embed_content.return_value = mock_embed_resp

    with patch("app.services.gemini_client._client", mock_client), \
         patch("app.services.knowledge_base._client", mock_client):
        yield mock_client


@pytest_asyncio.fixture
async def app_client():
    """Async HTTP client wired to the FastAPI app with a fresh in-memory DB."""
    from app.main import app
    from app.db.database import init_db
    await init_db()
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        yield client


@pytest.fixture
def session_id():
    return "sess_test_123"
