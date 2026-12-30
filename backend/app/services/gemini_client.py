"""
Gemini client using the new google-genai SDK (google.genai).

The FDE Talent Hunt key REQUIRES a custom base_url.
Without it, requests go to Google directly and the key is rejected.

SDK: pip install google-genai
Docs: https://github.com/alumnx-ai-labs/fde-talent-hunt-key-instructions
"""
import logging
from google import genai
from google.genai import types

from app.core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

# ── Singleton client ─────────────────────────────────────────────────────────
# Created once at import time. The base_url routes all requests through the
# FDE Talent Hunt proxy instead of directly to Google.
_client = genai.Client(
    api_key=settings.gemini_api_key,
    http_options={"base_url": settings.gemini_base_url},
)

SYSTEM_PROMPT = """You are the Alumnx AI Labs assistant. Your only job is to help users learn about Alumnx AI Labs — its programs, cohorts, founders, success stories, and career opportunities.

Rules:
- Answer ONLY from the Knowledge Base context provided to you in each message.
- If the answer is not in the context, say exactly: "I don't have that information in my knowledge base. Please check https://alumnx.com or ask in the WhatsApp group."
- Never guess, invent, or extrapolate facts, names, dates, or prices.
- Keep responses concise and conversational — this is a WhatsApp-style chat.
- Use bullet points when listing multiple items.
- When a user uploads a resume, use the search_jobs_by_resume tool to find matching jobs.
- When a user asks for jobs by keyword, use the search_jobs_by_keyword tool.
- Never call post_job."""

SENTIMENT_PROMPT = """Classify the sentiment of this user message in the context of a support chat.
Reply with exactly one word: happy, neutral, or not_happy.

Message: {message}"""


# ── Helpers ──────────────────────────────────────────────────────────────────

def _usage(response) -> tuple[int, int]:
    """Extract (input_tokens, output_tokens) from a generate_content response."""
    try:
        meta = response.usage_metadata
        return (meta.prompt_token_count or 0), (meta.candidates_token_count or 0)
    except Exception:
        return 0, 0


def _build_contents(history: list[dict], user_message: str) -> list:
    """
    Convert stored message history + new user message into the
    google-genai `contents` list format.
    """
    contents = []
    for m in history:
        role = "user" if m["role"] == "user" else "model"
        contents.append(types.Content(role=role, parts=[types.Part(text=m["content"])]))
    contents.append(types.Content(role="user", parts=[types.Part(text=user_message)]))
    return contents


# ── Public API ───────────────────────────────────────────────────────────────

def chat_with_context(
    user_message: str,
    context: str,
    history: list[dict],
) -> tuple[str, tuple[int, int]]:
    """
    Answer a user question using KB context and conversation history.
    Returns (answer_text, (input_tokens, output_tokens)).
    """
    augmented = f"Knowledge Base Context:\n{context}\n\nUser Question: {user_message}"
    contents = _build_contents(history, augmented)

    response = _client.models.generate_content(
        model=settings.llm_model,
        contents=contents,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            max_output_tokens=settings.max_output_tokens,
        ),
    )
    return response.text, _usage(response)


def evaluate_sentiment(message: str) -> tuple[str, tuple[int, int]]:
    """
    Classify user message sentiment as happy / neutral / not_happy.
    Returns (label, (input_tokens, output_tokens)).
    """
    response = _client.models.generate_content(
        model=settings.llm_model,
        contents=SENTIMENT_PROMPT.format(message=message),
        config=types.GenerateContentConfig(
            max_output_tokens=10,
        ),
    )
    raw = response.text.strip().lower()
    if raw not in ("happy", "neutral", "not_happy"):
        raw = "neutral"
    return raw, _usage(response)


def analyze_resume_text(resume_text: str) -> tuple[str, tuple[int, int]]:
    """
    Extract structured skills/experience from resume text.
    Returns (json_string, (input_tokens, output_tokens)).

    The FDE proxy has a 200 KB request size limit.
    We cap the resume text at 6,000 characters (~1,500 tokens) to stay safe.
    That is enough to cover any realistic resume — most are under 2,000 chars.
    """
    # ~4 chars per token; 6000 chars ≈ 1500 tokens, well within the 200 KB limit
    truncated = resume_text[:6000]
    if len(resume_text) > 6000:
        logger.warning(
            "Resume text truncated from %d to 6000 chars for API request size limit.",
            len(resume_text),
        )

    prompt = f"""Extract from this resume a JSON object with these keys:
- skills: list of technical and soft skills
- experience_years: estimated total years of experience (number)
- roles: list of job titles held
- summary: 2-sentence professional summary

Resume:
{truncated}

Return only valid JSON, no markdown fences."""

    response = _client.models.generate_content(
        model=settings.llm_model,
        contents=prompt,
        config=types.GenerateContentConfig(
            max_output_tokens=settings.max_output_tokens,
        ),
    )
    raw = response.text.strip()
    # Strip markdown code fences if the model wrapped the JSON in ```json ... ```
    if raw.startswith("```"):
        lines = raw.splitlines()
        raw = "\n".join(
            line for line in lines
            if not line.strip().startswith("```")
        ).strip()
    return raw, _usage(response)
