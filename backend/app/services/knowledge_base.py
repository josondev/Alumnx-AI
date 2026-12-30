"""
RAG service: loads the Alumnx Knowledge Base, embeds chunks using the
google-genai SDK (required for the FDE Talent Hunt key), and builds a
FAISS index for similarity search.

LangChain is NOT used here because its Google embedding integration has
no base_url setting, which means it cannot route through the FDE proxy.
"""
import asyncio
import logging
import numpy as np
from pathlib import Path
from typing import Optional

import httpx
import faiss

from app.core.config import get_settings
from app.services.gemini_client import _client  # reuse the same configured client

logger = logging.getLogger(__name__)
settings = get_settings()

_KB_CACHE_PATH = Path("./kb_cache.txt")
# Local KB text file — loaded directly without an HTTP call.
# Packed into the repo so the app works offline and on cold Render starts.
_KB_LOCAL_PATH = Path(__file__).parent.parent.parent / "kb.txt"

# FAISS index + raw chunks stored in parallel lists
_index: Optional[faiss.IndexFlatL2] = None
_chunks: list[str] = []


# ── Text splitting (no LangChain needed) ─────────────────────────────────────

def _split_text(text: str, chunk_size: int = 800, overlap: int = 100) -> list[str]:
    """
    Recursive character text splitter.
    Tries to split on paragraph breaks first, then sentences, then characters.
    chunk_size=800: fits one KB section (program desc, cohort entry, success story).
    overlap=100: preserves context across chunk boundaries.
    """
    separators = ["\n\n", "\n", ". ", " ", ""]
    return _recursive_split(text, separators, chunk_size, overlap)


def _recursive_split(
    text: str, separators: list[str], chunk_size: int, overlap: int
) -> list[str]:
    if len(text) <= chunk_size:
        return [text.strip()] if text.strip() else []

    sep = ""
    for s in separators:
        if s in text:
            sep = s
            break

    if not sep:
        # Hard split by characters as last resort
        chunks = []
        start = 0
        while start < len(text):
            end = min(start + chunk_size, len(text))
            chunks.append(text[start:end].strip())
            start += chunk_size - overlap
        return [c for c in chunks if c]

    parts = text.split(sep)
    chunks: list[str] = []
    current = ""

    for part in parts:
        candidate = (current + sep + part).strip() if current else part.strip()
        if len(candidate) <= chunk_size:
            current = candidate
        else:
            if current:
                chunks.append(current)
            if len(part) > chunk_size:
                # Recurse on oversized part with next separator
                sub = _recursive_split(
                    part, separators[separators.index(sep) + 1:], chunk_size, overlap
                )
                chunks.extend(sub)
                current = sub[-1] if sub else ""
            else:
                current = part.strip()

    if current:
        chunks.append(current)

    # Apply overlap: prepend the tail of the previous chunk
    overlapped: list[str] = []
    for i, chunk in enumerate(chunks):
        if i > 0 and overlap > 0:
            prev_tail = chunks[i - 1][-overlap:]
            chunk = (prev_tail + " " + chunk).strip()
        overlapped.append(chunk)

    return overlapped


# ── Embedding ─────────────────────────────────────────────────────────────────

def _embed_batch(texts: list[str]) -> list[list[float]]:
    """
    Embed up to 100 texts in one call using gemini-embedding-001.
    gemini-embedding-001 supports batch calls (up to 100 texts, ~2K tokens each).
    gemini-embedding-2 would need one call per text — much slower for 50-100 chunks.
    """
    result = _client.models.embed_content(
        model=settings.embedding_model,
        contents=texts,
    )
    return [e.values for e in result.embeddings]


def _embed_one(text: str) -> list[float]:
    result = _client.models.embed_content(
        model=settings.embedding_model,
        contents=[text],
    )
    return result.embeddings[0].values


# ── KB fetch ──────────────────────────────────────────────────────────────────

async def _fetch_kb_text() -> str:
    # 1. Prefer the bundled kb.txt (always available, no network needed)
    if _KB_LOCAL_PATH.exists():
        logger.info("Loading KB from bundled kb.txt (%s).", _KB_LOCAL_PATH)
        return _KB_LOCAL_PATH.read_text(encoding="utf-8")

    # 2. Fall back to cached download
    if _KB_CACHE_PATH.exists():
        logger.info("Using cached KB text.")
        return _KB_CACHE_PATH.read_text(encoding="utf-8")

    # 3. Last resort: fetch from Google Doc URL
    if not settings.kb_doc_url:
        raise RuntimeError("No KB source available: kb.txt missing and KB_DOC_URL not set.")

    async with httpx.AsyncClient(follow_redirects=True, timeout=30) as client:
        resp = await client.get(settings.kb_doc_url)
        resp.raise_for_status()
        text = resp.text

    _KB_CACHE_PATH.write_text(text, encoding="utf-8")
    logger.info("KB text fetched and cached (%d chars).", len(text))
    return text


# ── Index build ───────────────────────────────────────────────────────────────

def _build_index(chunks: list[str]) -> faiss.IndexFlatL2:
    """
    Embed all chunks in batches of 100 and build a FAISS L2 index.
    gemini-embedding-001 rate limit: 30 req/min.
    With <100 chunks the whole KB fits in one API call.
    """
    logger.info("Embedding %d chunks…", len(chunks))
    all_vectors: list[list[float]] = []

    batch_size = 100  # gemini-embedding-001 max per call
    for i in range(0, len(chunks), batch_size):
        batch = chunks[i : i + batch_size]
        all_vectors.extend(_embed_batch(batch))
        logger.info("Embedded chunks %d–%d.", i, i + len(batch) - 1)

    matrix = np.array(all_vectors, dtype="float32")
    dim = matrix.shape[1]
    index = faiss.IndexFlatL2(dim)
    index.add(matrix)
    logger.info("FAISS index built: %d vectors, dim=%d.", len(all_vectors), dim)
    return index


async def _init_index() -> None:
    global _index, _chunks
    text = await _fetch_kb_text()
    _chunks = _split_text(text, chunk_size=800, overlap=100)
    # Run the CPU-bound embedding call in a thread so it doesn't block the event loop
    loop = asyncio.get_event_loop()
    _index = await loop.run_in_executor(None, _build_index, _chunks)


# ── Public API ────────────────────────────────────────────────────────────────

async def get_index() -> tuple[faiss.IndexFlatL2, list[str]]:
    global _index, _chunks
    if _index is None:
        await _init_index()
    return _index, _chunks


async def retrieve_context(query: str, k: int = 4) -> str:
    """Return the top-k relevant KB chunks as a single string."""
    index, chunks = await get_index()

    loop = asyncio.get_event_loop()
    query_vec = await loop.run_in_executor(None, _embed_one, query)

    q = np.array([query_vec], dtype="float32")
    _, indices = index.search(q, k)

    results = [chunks[i] for i in indices[0] if i < len(chunks)]
    return "\n\n".join(results)
