import logging
import sys
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.core.config import get_settings
from app.db.database import init_db
from app.api import chat, resume, feedback, analytics, conversations

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
)
logger = logging.getLogger(__name__)

# Resolve the static directory relative to this file so it works from any cwd.
STATIC_DIR = Path(__file__).parent.parent / "static"


def _startup_checks():
    """Fail fast if critical env vars are missing."""
    settings = get_settings()
    missing = []
    if not settings.gemini_api_key or settings.gemini_api_key.startswith("your_"):
        missing.append("GEMINI_API_KEY")
    if not settings.alumnx_mcp_url or settings.alumnx_mcp_url.startswith("your_"):
        missing.append("ALUMNX_MCP_URL")
    if missing:
        logger.error(
            "⛔  Missing required env vars: %s\n"
            "    Copy backend/.env.example → backend/.env and fill in the values.",
            ", ".join(missing),
        )
        # Warn but don't hard-exit — lets the server start so / is reachable for debugging.


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("━━━  Alumnx AI Agent starting up  ━━━")
    _startup_checks()
    await init_db()
    logger.info("Database initialised.")
    # Pre-warm the FAISS vector store so the first chat isn't slow.
    try:
        from app.services.knowledge_base import get_index
        await get_index()
        logger.info("Knowledge base vector store ready ✓")
    except Exception as e:
        logger.warning("KB pre-warm skipped (will retry on first request): %s", e)
    yield
    logger.info("━━━  Alumnx AI Agent shut down  ━━━")


app = FastAPI(
    title="Alumnx AI Agent",
    version="1.0.0",
    lifespan=lifespan,
    # Hide /docs in production if desired; keep open for the hackathon demo.
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── API routers ──────────────────────────────────────────────────────────────
for module in (chat, resume, feedback, analytics, conversations):
    app.include_router(module.router, prefix="/api")


@app.get("/health", tags=["meta"])
async def health():
    return {"status": "ok"}


@app.get("/api/debug-env", tags=["meta"])
async def debug_env():
    """Check which env vars are configured — values are masked."""
    settings = get_settings()
    return {
        "gemini_api_key_set": bool(settings.gemini_api_key and not settings.gemini_api_key.startswith("your_")),
        "alumnx_mcp_url_set": bool(settings.alumnx_mcp_url and not settings.alumnx_mcp_url.startswith("your_")),
        "alumnx_mcp_url_prefix": settings.alumnx_mcp_url[:35] + "…" if settings.alumnx_mcp_url else "EMPTY",
        "llm_model": settings.llm_model,
        "embedding_model": settings.embedding_model,
    }


# ── Static UI ────────────────────────────────────────────────────────────────
# Mount /static for any extra assets (images, icons, etc.)
if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.get("/", include_in_schema=False)
    async def serve_ui():
        """Serve the WhatsApp-style chat UI."""
        return FileResponse(str(STATIC_DIR / "index.html"))
else:
    logger.warning("static/ directory not found at %s — UI will not be served.", STATIC_DIR)
    @app.get("/", include_in_schema=False)
    async def no_ui():
        return {"message": "UI not built. Create backend/static/index.html."}
