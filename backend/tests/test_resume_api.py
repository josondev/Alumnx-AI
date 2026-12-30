"""
Integration tests for POST /api/upload-resume.
Mocks Gemini + MCP so no real API calls are made.
"""
import io
import pytest
from unittest.mock import patch, AsyncMock


# ── Helpers ───────────────────────────────────────────────────────────────────

def _pdf_bytes() -> bytes:
    """Minimal valid PDF binary (will be parsed by pypdf)."""
    # We mock parse_resume so the actual bytes don't matter — just need a file.
    return b"%PDF-1.4 1 0 obj<</Type/Catalog>>endobj"


MOCK_SUMMARY_JSON = (
    '{"skills":["Python","FastAPI"],"experience_years":2,'
    '"roles":["AI Engineer"],"summary":"An experienced AI engineer."}'
)

MOCK_JOBS = [
    {
        "title": "AI Engineer Co-op",
        "company": "Alumnx AI Labs",
        "location": "Remote",
        "link": "https://alumnx.com/jobs/abc123",
        "tags": ["Fresher"],
    }
]


async def _upload(client, session_id: str, filename: str = "resume.pdf"):
    with patch("app.api.resume.parse_resume", new_callable=AsyncMock) as mp, \
         patch("app.services.gemini_client.analyze_resume_text") as ma, \
         patch("app.services.jobs_mcp.search_jobs_by_resume", new_callable=AsyncMock) as mj:

        mp.return_value = "Rex Joson — AI Engineer — Python, FastAPI, LLMs"
        ma.return_value = (MOCK_SUMMARY_JSON, (100, 80))
        mj.return_value = MOCK_JOBS

        r = await client.post(
            "/api/upload-resume",
            files={"file": (filename, io.BytesIO(_pdf_bytes()), "application/pdf")},
            data={"session_id": session_id},
        )
    return r


# ── Tests ─────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_upload_resume_success(app_client):
    r = await _upload(app_client, "sess_resume_1")
    assert r.status_code == 200
    data = r.json()
    assert data["session_id"] == "sess_resume_1"
    assert "resume_summary" in data
    assert "jobs" in data
    assert "token_usage" in data


@pytest.mark.asyncio
async def test_resume_summary_parsed(app_client):
    r = await _upload(app_client, "sess_resume_2")
    summary = r.json()["resume_summary"]
    assert summary["skills"] == ["Python", "FastAPI"]
    assert summary["experience_years"] == 2
    assert summary["roles"] == ["AI Engineer"]


@pytest.mark.asyncio
async def test_resume_jobs_returned(app_client):
    r = await _upload(app_client, "sess_resume_3")
    jobs = r.json()["jobs"]
    assert len(jobs) == 1
    assert jobs[0]["title"] == "AI Engineer Co-op"
    assert jobs[0]["link"] == "https://alumnx.com/jobs/abc123"


@pytest.mark.asyncio
async def test_resume_token_usage(app_client):
    r = await _upload(app_client, "sess_resume_4")
    usage = r.json()["token_usage"]
    assert usage["input_tokens"] == 100
    assert usage["output_tokens"] == 80
    assert "estimated_cost_usd" in usage


@pytest.mark.asyncio
async def test_resume_persisted_in_conversation(app_client):
    session = "sess_resume_persist"
    await _upload(app_client, session)
    r = await app_client.get(f"/api/conversations/{session}")
    assert r.status_code == 200
    msgs = r.json()["messages"]
    assert any(m["role"] == "user" for m in msgs)
    # The stored content should be human-readable, not raw JSON
    user_msg = next(m for m in msgs if m["role"] == "user")
    assert "{" not in user_msg["content"]  # no raw JSON blob


@pytest.mark.asyncio
async def test_resume_missing_session_id_returns_422(app_client):
    r = await app_client.post(
        "/api/upload-resume",
        files={"file": ("resume.pdf", io.BytesIO(_pdf_bytes()), "application/pdf")},
        # session_id deliberately omitted
    )
    assert r.status_code == 422


@pytest.mark.asyncio
async def test_resume_mcp_failure_still_returns_summary(app_client):
    """MCP job search failure should not crash the endpoint — returns empty jobs."""
    with patch("app.api.resume.parse_resume", new_callable=AsyncMock) as mp, \
         patch("app.services.gemini_client.analyze_resume_text") as ma, \
         patch("app.services.jobs_mcp.search_jobs_by_resume", side_effect=RuntimeError("MCP down")):

        mp.return_value = "Some resume text"
        ma.return_value = (MOCK_SUMMARY_JSON, (100, 80))

        r = await app_client.post(
            "/api/upload-resume",
            files={"file": ("resume.pdf", io.BytesIO(_pdf_bytes()), "application/pdf")},
            data={"session_id": "sess_mcp_fail"},
        )

    assert r.status_code == 200
    assert r.json()["jobs"] == []


@pytest.mark.asyncio
async def test_resume_unsupported_file_type(app_client):
    with patch("app.api.resume.parse_resume", side_effect=Exception("Unsupported")):
        r = await app_client.post(
            "/api/upload-resume",
            files={"file": ("resume.txt", io.BytesIO(b"plain text"), "text/plain")},
            data={"session_id": "sess_bad_file"},
        )
    assert r.status_code in (400, 422, 500)
