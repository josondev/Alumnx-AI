# Alumnx AI Agent

[![CI](https://github.com/josondev/Alumnx-AI/actions/workflows/ci.yml/badge.svg)](https://github.com/josondev/Alumnx-AI/actions/workflows/ci.yml)
[![Deploy](https://github.com/josondev/Alumnx-AI/actions/workflows/cd.yml/badge.svg)](https://github.com/josondev/Alumnx-AI/actions/workflows/cd.yml)

AI-powered conversational agent for Alumnx AI Labs — built for the AI FDE Talent Hunt.

Answers questions from the Alumnx Knowledge Base, analyses uploaded resumes, recommends matching jobs via the Alumnx Jobs MCP server, and displays an analytics dashboard. Served as a single FastAPI application with no separate frontend build step.

---

## Quick links

| | |
|---|---|
| **Run the app** | [`backend/README.md`](backend/README.md) |
| **Architecture diagram** | [`docs/architecture.md`](docs/architecture.md) | [`image`](architecture.png)
| **Full technical overview** | [`docs/technical-overview.md`](docs/technical-overview.md) |
| **Design decisions** | [`docs/design-decisions.md`](docs/design-decisions.md) |

---

## In 30 seconds

```bash
# 1. Install
pip install -r backend/requirements.txt

# 2. Add your keys to backend/.env
#    GEMINI_API_KEY=...
#    ALUMNX_MCP_URL=...

# 3. Run
cd backend
uvicorn app.main:app --reload --port 8000

# 4. Open http://localhost:8000
```

---

## What's built

| Scope | Feature | Status |
|-------|---------|--------|
| 1 | Knowledge-based chat with token + cost tracking | ✅ |
| 2 | Resume upload → analysis → job recommendations via MCP | ✅ |
| 3 | Analytics dashboard with sentiment + feedback | ✅ |

---

## Stack

- **FastAPI** + **uvicorn** — API and static file serving
- **Gemini 1.5 Flash** — chat, sentiment analysis, resume extraction
- **FAISS** + **Google `text-embedding-004`** — RAG over the Knowledge Base
- **SQLite** + **aiosqlite** + **SQLModel** — persistent conversation history
- **httpx** — MCP client (Streamable HTTP + SSE transport)
- **pypdf** + **python-docx** — resume parsing
- Vanilla JS/CSS `index.html` — WhatsApp-style UI, no build step
