"""Unit tests for the MCP markdown job parsers."""
from app.services.jobs_mcp import _parse_resume_jobs, _parse_keyword_jobs


SAMPLE_RESUME_RESPONSE = """Here are jobs matching your resume's skills and experience:

1. **AI Automation Engineer** at DataBeat
   Experience: 0-3 yrs | Location: Hyderabad, India | Skills: Python, SQL, LangChain, FastAPI
   Apply: https://alumnx.com/jobs/7896e8d9

2. **Forward Deployed Engineer – Agentic AI** at PRISM
   Experience: 0-3 yrs | Location: Gurugram, India | Skills: Python, LangChain, LangGraph
   Apply: https://alumnx.com/jobs/abc12345

3. **ML Engineer** at Nirwana AI
   Experience: 1-3 yrs | Location: Noida, India | Skills: Python, PyTorch, Computer Vision
   Apply: https://alumnx.com/jobs/xyz99999
"""

SAMPLE_KEYWORD_RESPONSE = """Here are jobs matching "AI engineer":

1. **AI Engineer Co-op (Spring 2027)**
   Mode: office | Location: San Francisco, United States | Experience: Fresher
   Apply: https://alumnx.com/jobs/cb42a442

2. **Forward Deployed Engineer**
   Mode: remote | Location: India | Experience: 1-3 years
   Apply: https://alumnx.com/jobs/abc12345

3. **Machine Learning Engineer**
   Mode: hybrid | Location: Bengaluru, India | Experience: 2+ years
   Apply: https://alumnx.com/jobs/xyz99999
"""


# ── Resume parser tests ───────────────────────────────────────────────────────

def test_resume_parses_correct_number_of_jobs():
    jobs = _parse_resume_jobs(SAMPLE_RESUME_RESPONSE)
    assert len(jobs) == 3


def test_resume_parses_title():
    jobs = _parse_resume_jobs(SAMPLE_RESUME_RESPONSE)
    assert jobs[0]["title"] == "AI Automation Engineer"


def test_resume_parses_company():
    jobs = _parse_resume_jobs(SAMPLE_RESUME_RESPONSE)
    assert jobs[0]["company"] == "DataBeat"


def test_resume_parses_link():
    jobs = _parse_resume_jobs(SAMPLE_RESUME_RESPONSE)
    assert jobs[0]["link"] == "https://alumnx.com/jobs/7896e8d9"


def test_resume_parses_location():
    jobs = _parse_resume_jobs(SAMPLE_RESUME_RESPONSE)
    assert "Hyderabad" in jobs[0]["location"]


def test_resume_parses_skills_as_tags():
    jobs = _parse_resume_jobs(SAMPLE_RESUME_RESPONSE)
    assert "Python" in jobs[0]["tags"]


def test_resume_empty_response_returns_empty_list():
    assert _parse_resume_jobs("") == []


def test_resume_malformed_response_returns_empty_list():
    assert _parse_resume_jobs("No jobs found at this time.") == []


# ── Keyword parser tests ──────────────────────────────────────────────────────

def test_keyword_parses_correct_number_of_jobs():
    jobs = _parse_keyword_jobs(SAMPLE_KEYWORD_RESPONSE)
    assert len(jobs) == 3


def test_keyword_parses_title():
    jobs = _parse_keyword_jobs(SAMPLE_KEYWORD_RESPONSE)
    assert jobs[0]["title"] == "AI Engineer Co-op (Spring 2027)"


def test_keyword_parses_link():
    jobs = _parse_keyword_jobs(SAMPLE_KEYWORD_RESPONSE)
    assert jobs[0]["link"] == "https://alumnx.com/jobs/cb42a442"


def test_keyword_parses_location():
    jobs = _parse_keyword_jobs(SAMPLE_KEYWORD_RESPONSE)
    assert "San Francisco" in jobs[0]["location"]


def test_keyword_parses_experience_as_tag():
    jobs = _parse_keyword_jobs(SAMPLE_KEYWORD_RESPONSE)
    assert "Fresher" in jobs[0]["tags"]


def test_keyword_company_defaults_to_alumnx():
    jobs = _parse_keyword_jobs(SAMPLE_KEYWORD_RESPONSE)
    assert jobs[0]["company"] == "Alumnx AI Labs"


def test_keyword_empty_response_returns_empty_list():
    assert _parse_keyword_jobs("") == []


def test_keyword_malformed_response_returns_empty_list():
    assert _parse_keyword_jobs("No jobs found.") == []
