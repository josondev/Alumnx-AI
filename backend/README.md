# Alumnx AI Agent — Run Instructions

[![CI](https://github.com/josondev/Alumnx-AI/actions/workflows/ci.yml/badge.svg)](https://github.com/josondev/Alumnx-AI/actions/workflows/ci.yml)
[![Deploy](https://github.com/josondev/Alumnx-AI/actions/workflows/cd.yml/badge.svg)](https://github.com/josondev/Alumnx-AI/actions/workflows/cd.yml)

> Full technical documentation is in [`docs/`](../docs/).

---

## Prerequisites

- Python 3.11, 3.12, or 3.13
- A [Gemini API key](https://aistudio.google.com/app/apikey)
- Your personal Alumnx MCP link from [alumnx.com/jobs](https://alumnx.com/jobs) → *Connect through MCP*

---

## Setup

```powershell
# Windows PowerShell — run from the repo root
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt
```

```bash
# macOS / Linux
python -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
```

Open `backend/.env` and fill in:

```env
GEMINI_API_KEY=AIza...
ALUMNX_MCP_URL=https://api.alumnx.com/mcp/<your-personal-token>
```

---

## Run

```bash
cd backend
uvicorn app.main:app --reload --port 8000
```

| URL | What you get |
|-----|-------------|
| `http://localhost:8000/` | WhatsApp-style chat UI + Analytics tab |
| `http://localhost:8000/api/docs` | Interactive Swagger API docs |
| `http://localhost:8000/health` | Liveness check |

The first startup downloads and indexes the Knowledge Base (~5–15 s). Subsequent starts are instant.

---

## Deploy

Set `GEMINI_API_KEY`, `ALUMNX_MCP_URL`, `KB_DOC_URL`, and `SECRET_KEY` as environment variables on your host. Root directory: `backend/`. Start command:

```bash
uvicorn app.main:app --host 0.0.0.0 --port $PORT
```
