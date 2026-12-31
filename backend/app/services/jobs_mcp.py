"""
Client for the Alumnx Jobs MCP server.

Argument names confirmed by testing:
  search_jobs_by_resume  → { resumeText: "..." }
  search_jobs_by_keyword → { keyword: "..." }

Response format (markdown text):
  search_jobs_by_resume:
    1. **Title** at Company
       Experience: X | Location: Y | Skills: a, b, c
       Apply: https://alumnx.com/jobs/xxxx

  search_jobs_by_keyword:
    1. **Title**
       Mode: office | Location: Y | Experience: Z
       Apply: https://alumnx.com/jobs/xxxx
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
    payload = _rpc("tools/call", {"name": tool_name, "arguments": arguments})
    headers = {"Content-Type": "application/json", "Accept": "application/json"}

    async with httpx.AsyncClient(timeout=45) as client:
        resp = await client.post(settings.alumnx_mcp_url, json=payload, headers=headers)
        resp.raise_for_status()
        data = resp.json()

    if "error" in data:
        raise RuntimeError(f"MCP error from {tool_name}: {data['error']}")

    for block in data.get("result", {}).get("content", []):
        if block.get("type") == "text":
            return block["text"].strip()

    return ""


def _parse_resume_jobs(text: str) -> list[dict]:
    """
    Parse search_jobs_by_resume response format:
      1. **Title** at Company
         Experience: X | Location: Y | Skills: a, b
         Apply: https://...
    """
    jobs = []
    blocks = re.split(r"\n\d+\.\s+", text)
    for block in blocks:
        block = block.strip()
        if not block:
            continue

        job: dict[str, Any] = {}

        # Title and optional company: **Title** at Company
        title_match = re.search(r"\*\*(.+?)\*\*(?:\s+at\s+(.+))?", block)
        if title_match:
            job["title"] = title_match.group(1).strip()
            if title_match.group(2):
                job["company"] = title_match.group(2).strip()

        # Location
        loc_match = re.search(r"Location:\s*([^\|]+?)(?:\||Skills:|Apply:|$)", block)
        if loc_match:
            job["location"] = loc_match.group(1).strip()

        # Skills as tags
        skills_match = re.search(r"Skills:\s*([^\n]+)", block)
        if skills_match:
            job["tags"] = [s.strip() for s in skills_match.group(1).split(",")]

        # Experience as fallback tag
        if not job.get("tags"):
            exp_match = re.search(r"Experience:\s*([^\|]+?)(?:\||Location:|Apply:|$)", block)
            if exp_match:
                job["tags"] = [exp_match.group(1).strip()]

        # Apply link
        link_match = re.search(r"Apply:\s*(https?://\S+)", block)
        if link_match:
            job["link"] = link_match.group(1).strip()

        if not job.get("company"):
            job["company"] = "Alumnx AI Labs"

        if job.get("title") and job.get("link"):
            jobs.append(job)

    return jobs


def _parse_keyword_jobs(text: str) -> list[dict]:
    """
    Parse search_jobs_by_keyword response format:
      1. **Title**
         Mode: X | Location: Y | Experience: Z
         Apply: https://...
    """
    jobs = []
    blocks = re.split(r"\n\d+\.\s+", text)
    for block in blocks:
        block = block.strip()
        if not block:
            continue

        job: dict[str, Any] = {}

        title_match = re.search(r"\*\*(.+?)\*\*", block)
        if title_match:
            job["title"] = title_match.group(1).strip()

        loc_match = re.search(r"Location:\s*([^\|]+?)(?:\||Experience:|Apply:|$)", block)
        if loc_match:
            job["location"] = loc_match.group(1).strip()

        exp_match = re.search(r"Experience:\s*([^\|]+?)(?:\||Apply:|$)", block)
        if exp_match:
            job["tags"] = [exp_match.group(1).strip()]

        link_match = re.search(r"Apply:\s*(https?://\S+)", block)
        if link_match:
            job["link"] = link_match.group(1).strip()

        job["company"] = "Alumnx AI Labs"

        if job.get("title") and job.get("link"):
            jobs.append(job)

    return jobs


# ── Public API ────────────────────────────────────────────────────────────────

async def search_jobs_by_resume(resume_text: str) -> list[dict]:
    if not settings.alumnx_mcp_url:
        logger.warning("ALUMNX_MCP_URL not set — skipping job search.")
        return []
    try:
        text = await _call_tool(
            "search_jobs_by_resume",
            {"resumeText": resume_text[:4000]},  # correct arg name
        )
        logger.info("MCP resume response (first 300): %s", text[:300])
        jobs = _parse_resume_jobs(text)
        logger.info("Parsed %d jobs from resume search", len(jobs))
        return jobs
    except Exception as e:
        logger.warning("search_jobs_by_resume failed: %s", e)
        return []


async def search_jobs_by_keyword(keyword: str) -> list[dict]:
    if not settings.alumnx_mcp_url:
        logger.warning("ALUMNX_MCP_URL not set — skipping job search.")
        return []
    try:
        text = await _call_tool(
            "search_jobs_by_keyword",
            {"keyword": keyword},
        )
        logger.info("MCP keyword response (first 300): %s", text[:300])
        jobs = _parse_keyword_jobs(text)
        logger.info("Parsed %d jobs from keyword search", len(jobs))
        return jobs
    except Exception as e:
        logger.warning("search_jobs_by_keyword failed: %s", e)
        return []
