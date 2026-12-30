"""
Client for the Alumnx Jobs MCP server.

The server responds to tools/call with plain JSON-RPC 2.0 (application/json).
The result content is a text block containing a markdown-formatted job list.
No session ID header is needed — the token is in the URL itself.
"""
from __future__ import annotations

import re
import logging
from typing import Any

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


def _rpc(method: str, params: dict, rpc_id: int = 1) -> dict:
    return {"jsonrpc": "2.0", "id": rpc_id, "method": method, "params": params}


async def _call_tool(tool_name: str, arguments: dict[str, Any]) -> str:
    """
    Call a named MCP tool. Returns the raw text content from the response.
    The Alumnx server returns a markdown-formatted string, not a JSON array.
    """
    payload = _rpc("tools/call", {"name": tool_name, "arguments": arguments})
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    async with httpx.AsyncClient(timeout=45) as client:
        resp = await client.post(settings.alumnx_mcp_url, json=payload, headers=headers)
        resp.raise_for_status()
        data = resp.json()

    if "error" in data:
        raise RuntimeError(f"MCP error from {tool_name}: {data['error']}")

    content_blocks = data.get("result", {}).get("content", [])
    for block in content_blocks:
        if block.get("type") == "text":
            return block["text"].strip()

    return ""


def _parse_text_jobs(text: str) -> list[dict]:
    """
    Parse the markdown job listing returned by the Alumnx MCP server.

    Format per job:
        1. **Job Title**
           Mode: office | Location: ... | Experience: ...
           Apply: https://alumnx.com/jobs/xxxx
    """
    jobs = []
    # Split on numbered list items
    blocks = re.split(r"\n\d+\.\s+", text)
    for block in blocks:
        block = block.strip()
        if not block:
            continue

        job: dict[str, Any] = {}

        # Title — between ** **
        title_match = re.search(r"\*\*(.+?)\*\*", block)
        if title_match:
            job["title"] = title_match.group(1).strip()

        # Location
        loc_match = re.search(r"Location:\s*([^\|]+?)(?:\||Experience:|Apply:|$)", block)
        if loc_match:
            job["location"] = loc_match.group(1).strip()

        # Experience
        exp_match = re.search(r"Experience:\s*([^\|]+?)(?:\||Apply:|$)", block)
        if exp_match:
            job["tags"] = [exp_match.group(1).strip()]

        # Apply link
        link_match = re.search(r"Apply:\s*(https?://\S+)", block)
        if link_match:
            job["link"] = link_match.group(1).strip()

        # Company defaults to Alumnx AI Labs
        job["company"] = "Alumnx AI Labs"

        if job.get("title") and job.get("link"):
            jobs.append(job)

    return jobs


# ── Public API ────────────────────────────────────────────────────────────────

async def search_jobs_by_resume(resume_text: str) -> list[dict]:
    """Find jobs matching a resume. Returns a list of job dicts."""
    if not settings.alumnx_mcp_url:
        logger.warning("ALUMNX_MCP_URL not set — skipping job search.")
        return []
    try:
        text = await _call_tool("search_jobs_by_resume", {"resume": resume_text[:4000]})
        logger.info("MCP search_jobs_by_resume raw response (first 200): %s", text[:200])
        return _parse_text_jobs(text)
    except Exception as e:
        logger.warning("search_jobs_by_resume failed: %s", e)
        return []


async def search_jobs_by_keyword(keyword: str) -> list[dict]:
    """Find jobs matching a keyword. Returns a list of job dicts."""
    if not settings.alumnx_mcp_url:
        logger.warning("ALUMNX_MCP_URL not set — skipping job search.")
        return []
    try:
        text = await _call_tool("search_jobs_by_keyword", {"keyword": keyword})
        logger.info("MCP search_jobs_by_keyword raw response (first 200): %s", text[:200])
        return _parse_text_jobs(text)
    except Exception as e:
        logger.warning("search_jobs_by_keyword failed: %s", e)
        return []
