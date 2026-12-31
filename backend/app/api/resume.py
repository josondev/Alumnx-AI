"""
POST /api/upload-resume  — resume upload, analysis, and job matching
"""
import json
import logging
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.db.database import get_session
from app.models.models import Conversation, Message, IntentEnum
from app.services.resume_parser import parse_resume
from app.services import gemini_client, jobs_mcp
from app.services.token_tracker import TokenUsage

logger = logging.getLogger(__name__)
router = APIRouter()


class JobResult(BaseModel):
    title: str = ""
    company: str = ""
    location: str = ""
    link: str = ""
    tags: list[str] = []


class ResumeResponse(BaseModel):
    session_id: str
    resume_summary: dict
    jobs: list[JobResult]
    token_usage: dict
    conversation_id: int


@router.post("/upload-resume", response_model=ResumeResponse)
async def upload_resume(
    session_id: str = Form(...),
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_session),
):
    # 1. Parse file to plain text (memory only — no disk write)
    try:
        resume_text = await parse_resume(file)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

    # 2. Get or create conversation
    result = await db.execute(
        select(Conversation).where(Conversation.session_id == session_id)
    )
    conv = result.scalars().first()
    if not conv:
        conv = Conversation(session_id=session_id)
        db.add(conv)
        await db.commit()
        await db.refresh(conv)

    tracker = TokenUsage()

    # 3. Extract skills/roles/summary (thinking=medium)
    summary_json, (in_tok, out_tok) = gemini_client.analyze_resume_text(resume_text)
    tracker.add_stage("resume_analysis", in_tok, out_tok)

    try:
        resume_summary = json.loads(summary_json)
    except json.JSONDecodeError:
        resume_summary = {"raw": summary_json}

    # 4. Fetch matching jobs via Alumnx MCP (non-fatal if MCP is unavailable)
    try:
        raw_jobs = await jobs_mcp.search_jobs_by_resume(resume_text)
        logger.info("MCP returned %d jobs for resume", len(raw_jobs))
        if raw_jobs:
            logger.info("First job sample: %s", raw_jobs[0])
        jobs = [_to_job_result(j) for j in raw_jobs[:8]]
        logger.info("Parsed %d job cards", len(jobs))
    except Exception as e:
        logger.warning("MCP job search failed (returning empty list): %s", e)
        jobs = []

    # 5. Persist as a clean conversation message (no raw JSON in content)
    s = resume_summary
    clean_content = f"📄 {file.filename}"
    if isinstance(s, dict) and not s.get("raw"):
        if s.get("summary"):
            clean_content += f"\n{s['summary']}"
        if s.get("roles"):
            clean_content += f"\nRoles: {', '.join(s['roles'])}"
        if s.get("skills"):
            clean_content += f"\nSkills: {', '.join(s['skills'][:8])}"
        if s.get("experience_years"):
            clean_content += f"\nExperience: ~{s['experience_years']} years"

    db.add(Message(
        conversation_id=conv.id,
        role="user",
        content=clean_content,
        intent=IntentEnum.resume,
        input_tokens=in_tok,
        output_tokens=out_tok,
        estimated_cost_usd=tracker.estimated_cost_usd,
    ))
    await db.commit()

    return ResumeResponse(
        session_id=session_id,
        resume_summary=resume_summary,
        jobs=jobs,
        token_usage=tracker.to_dict(),
        conversation_id=conv.id,
    )


def _to_job_result(raw: dict) -> JobResult:
    return JobResult(
        title=raw.get("title") or raw.get("job_title") or "",
        company=raw.get("company") or raw.get("organization") or "",
        location=raw.get("location") or "",
        link=raw.get("link") or raw.get("url") or raw.get("job_url") or "",
        tags=raw.get("tags") or raw.get("skills") or [],
    )
