from pydantic_settings import BaseSettings, SettingsConfigDict
from functools import lru_cache


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # ── Alumnx FDE Talent Hunt key (required) ───────────────────────────────
    gemini_api_key: str = ""
    # Base URL is mandatory for the FDE Talent Hunt key to work.
    # Without it requests go directly to Google and the key is rejected.
    gemini_base_url: str = "https://fde-talent-hunt-geminikeys.onrender.com"

    # ── Other services ───────────────────────────────────────────────────────
    alumnx_mcp_url: str = ""
    kb_doc_url: str = ""
    database_url: str = "sqlite+aiosqlite:///./alumnx_agent.db"
    secret_key: str = "changeme"
    environment: str = "development"

    # ── Model names ──────────────────────────────────────────────────────────
    # gemini-3.5-flash-lite  → everyday work, recommended starting point
    # gemini-3.1-flash-lite  → lowest cost
    # gemini-3.6-flash       → harder tasks, uses budget faster
    llm_model: str = "gemini-3.5-flash-lite"

    # gemini-embedding-001  → up to 100 texts per call, 2K token limit per chunk
    # gemini-embedding-2    → 1 text per call,  8K token limit per chunk
    embedding_model: str = "gemini-embedding-001"

    # ── Cost (USD per 1M tokens) for gemini-3.5-flash-lite ──────────────────
    # Exact FDE key pricing is not published; using gemini-3.1-flash-lite
    # public rates as a conservative estimate.
    input_cost_per_1m: float = 0.10
    output_cost_per_1m: float = 0.40

    # ── Key limits ───────────────────────────────────────────────────────────
    # Max output: 4,096 tokens (including thinking tokens)
    # Rate limit: 30 requests/minute
    # Monthly budget: ~$0.55 (₹50)
    max_output_tokens: int = 4096
    rate_limit_rpm: int = 30


@lru_cache
def get_settings() -> Settings:
    return Settings()
