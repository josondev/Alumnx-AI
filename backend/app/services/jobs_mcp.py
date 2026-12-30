"""
Client for the Alumnx Jobs MCP server (Streamable HTTP transport).

The MCP Streamable HTTP spec (2025) says:
  - Client POSTs JSON-RPC 2.0 to the MCP URL.
  - Server responds with Content-Type: application/json  (immediate result), OR
  - Server responds with Content-Type: text/event-stream  (SSE stream of events).

We handle both. We also run a one-off `initialize` handshake on the first call
to get a session ID, which some servers require before `tools/call`.

Reference: https://modelcontextprotocol.io/specification/2025-06-18/basic/transports
"""
from __future__ import annotations

import json
import logging
import asyncio
from typing import Any

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

# MCP session state (process-level singleton — fine for a single-worker dev server).
_mcp_session_id: str | None = None
_init_lock = asyncio.Lock()


# ─────────────────────────────────────────────────────────────────────────────
# Transport helpers
# ─────────────────────────────────────────────────────────────────────────────

def _rpc(method: str, params: dict, rpc_id: int = 1) -> dict:
    return {"jsonrpc": "2.0", "id": rpc_id, "method": method, "params": params}


async def _post(client: httpx.AsyncClient, payload: dict) -> dict:
    """
    POST a JSON-RPC payload. Handles both response types:
      - application/json  → parse directly.
      - text/event-stream → read SSE lines, extract the first 'message' event.
    """
    headers: dict[str, str] = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
    }
    if _mcp_session_id:
        headers["Mcp-Session-Id"] = _mcp_session_id

    resp = await client.post(settings.alumnx_mcp_url, json=payload, headers=headers)
    resp.raise_for_status()

    ct = resp.headers.get("content-type", "")

    if "text/event-stream" in ct:
        return _parse_sse(resp.text)
    else:
        return resp.json()


def _parse_sse(raw: str) -> dict:
    """
    Extract the JSON-RPC result from an SSE body.
    SSE lines look like:
        event: message
        data: {"jsonrpc":"2.0","id":1,"result":{...}}
    We grab the first `data:` line that parses as a JSON-RPC response.
    """
    for line in raw.splitlines():
        line = line.strip()
        if line.startswith("data:"):
            payload_str = line[len("data:"):].strip()
            if not payload_str or payload_str == "[DONE]":
                continue
            try:
                obj = json.loads(payload_str)
                if "result" in obj or "error" in obj:
                    return obj
            except json.JSONDecodeError:
                continue
    raise ValueError("No valid JSON-RPC response found in SSE stream.")


# ─────────────────────────────────────────────────────────────────────────────
# MCP handshake
# ─────────────────────────────────────────────────────────────────────────────

async def _ensure_initialized(client: httpx.AsyncClient) -> None:
    """
    Run the MCP `initialize` handshake once per process.
    Stores the session ID returned by the server (if any).
    """
    global _mcp_session_id
    async with _init_lock:
        if _mcp_session_id is not None:
            return
        try:
            payload = _rpc("initialize", {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "alumnx-agent", "version": "1.0.0"},
            }, rpc_id=0)
            resp = await _post(client, payload)
            # Some servers return a session id in the result or as a header.
            # We capture it from the result if present; header capture happens
            # outside _post, so we re-read it via the last response.
            _mcp_session_id = (
                resp.get("result", {}).get("sessionId")
                or resp.get("result", {}).get("session_id")
                or "initialized"          # sentinel: handshake done, no id needed
            )
            logger.info("MCP initialized. session_id=%s", _mcp_session_id)
        except Exception as e:
            logger.warning("MCP initialize failed (continuing anyway): %s", e)
            _mcp_session_id = "failed"   # don't retry every call


# ─────────────────────────────────────────────────────────────────────────────
# Tool caller
# ─────────────────────────────────────────────────────────────────────────────

async def _call_tool(tool_name: str, arguments: dict[str, Any]) -> Any:
    """
    Call a named MCP tool and return the parsed result content.
    Raises RuntimeError on MCP-level errors.
    """
    async with httpx.AsyncClient(timeout=45) as client:
        await _ensure_initialized(client)

        payload = _rpc("tools/call", {"name": tool_name, "arguments": arguments})
        data = await _post(client, payload)

    if "error" in data:
        raise RuntimeError(f"MCP error from {tool_name}: {data['error']}")

    # MCP result shape: {"result": {"content": [{"type": "text", "text": "..."}]}}
    content_blocks = data.get("result", {}).get("content", [])
    for block in content_blocks:
        if block.get("type") == "text":
            text = block["text"].strip()
            # The text is usually JSON-encoded job list
            try:
                return json.loads(text)
            except json.JSONDecodeError:
                return {"raw": text}

    # Fallback: return the raw result dict
    return data.get("result", {})


# ─────────────────────────────────────────────────────────────────────────────
# Public API
# ─────────────────────────────────────────────────────────────────────────────

async def search_jobs_by_resume(resume_text: str) -> list[dict]:
    """Find jobs matching a resume. Returns a list of job dicts."""
    if not settings.alumnx_mcp_url:
        logger.warning("ALUMNX_MCP_URL not set — skipping job search.")
        return []
    # Send only the first 4000 chars of resume text to MCP as well
    result = await _call_tool("search_jobs_by_resume", {"resume": resume_text[:4000]})
    return _normalise(result)


async def search_jobs_by_keyword(keyword: str) -> list[dict]:
    """Find jobs matching a keyword. Returns a list of job dicts."""
    if not settings.alumnx_mcp_url:
        logger.warning("ALUMNX_MCP_URL not set — skipping job search.")
        return []
    result = await _call_tool("search_jobs_by_keyword", {"keyword": keyword})
    return _normalise(result)


def _normalise(result: Any) -> list[dict]:
    """Coerce any MCP result shape into a plain list of job dicts."""
    if isinstance(result, list):
        return result
    if isinstance(result, dict):
        for key in ("jobs", "results", "data", "items"):
            if isinstance(result.get(key), list):
                return result[key]
    return []
