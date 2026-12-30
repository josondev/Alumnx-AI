"""Unit tests for the MCP markdown job parser."""
from app.services.jobs_mcp import _parse_text_jobs


SAMPLE_MCP_RESPONSE = """Here are jobs matching "AI engineer":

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


def test_parses_correct_number_of_jobs():
    jobs = _parse_text_jobs(SAMPLE_MCP_RESPONSE)
    assert len(jobs) == 3


def test_parses_title():
    jobs = _parse_text_jobs(SAMPLE_MCP_RESPONSE)
    assert jobs[0]["title"] == "AI Engineer Co-op (Spring 2027)"


def test_parses_link():
    jobs = _parse_text_jobs(SAMPLE_MCP_RESPONSE)
    assert jobs[0]["link"] == "https://alumnx.com/jobs/cb42a442"


def test_parses_location():
    jobs = _parse_text_jobs(SAMPLE_MCP_RESPONSE)
    assert "San Francisco" in jobs[0]["location"]


def test_parses_experience_as_tag():
    jobs = _parse_text_jobs(SAMPLE_MCP_RESPONSE)
    assert "Fresher" in jobs[0]["tags"]


def test_company_defaults_to_alumnx():
    jobs = _parse_text_jobs(SAMPLE_MCP_RESPONSE)
    assert jobs[0]["company"] == "Alumnx AI Labs"


def test_empty_response_returns_empty_list():
    assert _parse_text_jobs("") == []


def test_malformed_response_returns_empty_list():
    assert _parse_text_jobs("No jobs found at this time.") == []
