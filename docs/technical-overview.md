# Technical Overview

> Full backend documentation — project structure, API reference, agent flows, security, deployment.

---

## Project structure

```
Alumun-x/
├── docs/                           ← you are here
│   ├── architecture.md             # Architecture diagrams (ASCII + flow descriptions)
│   ├── architecture.mmd            # Mermaid source for the flowchart diagram
│   ├── technical-overview.md       # This file
│   └── design-decisions.md         # Every non-obvious choice + alternatives considered
│
├── backend/
│   ├── app/
│   │   ├── main.py                 # FastAPI app, static file mount, lifespan hooks
│   │   ├── core/
│   │   │   └── config.py           # Settings loaded from .env
│   │   ├── db/
│   │   │   └── database.py         # Async SQLite engine + session factory
│   │   ├── models/
│   │   │   └── models.py           # SQLModel tables: Conversation, Message
│   │   ├── api/
│   │   │   ├── chat.py             # POST /api/chat
│   │   │   ├── resume.py           # POST /api/upload-resume
│   │   │   ├── feedback.py         # POST /api/feedback
│   │   │   ├── conversations.py    # GET  /api/conversations/{session_id}
│   │   │   └── analytics.py        # GET  /api/analytics
│   │   └── services/
│   │       ├── gemini_client.py    # Gemini 1.5 Flash: chat, sentiment, resume analysis
│   │       ├── knowledge_base.py   # FAISS RAG over the Alumnx KB Google Doc
│   │       ├── jobs_mcp.py         # MCP client (Streamable HTTP + SSE) → Alumnx Jobs
│   │       ├── resume_parser.py    # PDF + DOCX → plain text
│   │       └── token_tracker.py    # Per-call token counting and cost estimation
│   ├── static/
│   │   └── index.html              # Self-contained UI (vanilla JS, no build step)
│   ├── .env                        # Your secrets — never commit
│   ├── .env.example                # Template
│   ├── requirements.txt
│   └── README.md                   # Quickstart (run instructions)
│
└── .gitignore
```

---

## Quickstart

### 1. Prerequisites

- Python 3.11, 3.12, or 3.13
- A [Gemini API key](https://aistudio.google.com/app/apikey)
- Your personal Alumnx MCP link from [alumnx.com/jobs](https://alumnx.com/jobs) → *Connect through MCP*

### 2. Create a virtual environment

```powershell
# Windows PowerShell (from repo root)
python -m venv .venv
.venv\Scripts\Activate.ps1
```

```bash
# macOS / Linux
python -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r backend/requirements.txt
```

### 4. Configure secrets

Open `backend/.env` and fill in the two required values:

```env
GEMINI_API_KEY=AIza...
ALUMNX_MCP_URL=https://api.alumnx.com/mcp/<your-personal-token>
```

Leave everything else as-is for local development.

### 5. Run the server

```bash
cd backend
uvicorn app.main:app --reload --port 8000
```

| URL | What you get |
|-----|-------------|
| `http://localhost:8000/` | WhatsApp-style chat UI |
| `http://localhost:8000/` → Analytics tab | Analytics dashboard |
| `http://localhost:8000/api/docs` | Interactive Swagger UI |
| `http://localhost:8000/health` | Liveness check |

> **First startup** fetches and indexes the Alumnx Knowledge Base (5–15 s, one-time).
> Subsequent starts reuse the cached `kb_cache.txt` and are instant.

---

## API reference

### Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `GET`  | `/` | Serves the chat UI |
| `POST` | `/api/chat` | Send a message; returns AI answer + token usage |
| `POST` | `/api/upload-resume` | Upload PDF/DOCX; returns resume summary + job matches |
| `POST` | `/api/feedback` | Submit 😊/😐/😞 feedback on a message |
| `GET`  | `/api/conversations/{session_id}` | Load full message history for a session |
| `GET`  | `/api/analytics` | Aggregated stats for the dashboard |
| `GET`  | `/health` | Liveness check |

### POST `/api/chat`

**Request**
```json
{
  "session_id": "sess_abc123",
  "message": "What programs does Alumnx offer?"
}
```

**Response**
```json
{
  "session_id": "sess_abc123",
  "answer": "Alumnx AI Labs offers…",
  "token_usage": {
    "input_tokens": 412,
    "output_tokens": 87,
    "total_tokens": 499,
    "estimated_cost_usd": 0.000057,
    "stages": {
      "rag_chat":  { "in": 400, "out": 85 },
      "sentiment": { "in": 12,  "out": 2  }
    }
  },
  "sentiment": "happy",
  "conversation_id": 1
}
```

### POST `/api/upload-resume`

Multipart form fields:
- `session_id` — string
- `file` — PDF or DOCX binary

**Response**
```json
{
  "session_id": "sess_abc123",
  "resume_summary": {
    "skills": ["Python", "LLMs", "FastAPI"],
    "roles": ["AI Engineer", "Backend Developer"],
    "experience_years": 3,
    "summary": "..."
  },
  "jobs": [
    {
      "title": "AI Engineer",
      "company": "Alumnx AI Labs",
      "location": "Remote",
      "link": "https://alumnx.com/jobs/...",
      "tags": ["Python", "LLMs"]
    }
  ],
  "token_usage": { ... },
  "conversation_id": 1
}
```

### POST `/api/feedback`

```json
// Request
{ "message_id": 42, "sentiment": "happy" }

// sentiment: "happy" | "neutral" | "not_happy"
```

### GET `/api/analytics`

Returns aggregated counts for the dashboard: total conversations, queries, tokens, cost, intent distribution, sentiment distribution, feedback source split, and the 10 most recent messages.

---

## How the agent works

### Chat flow

```
User message
    │
    ▼
① Retrieve top-4 KB chunks  (FAISS similarity search on Google embeddings)
    │
    ▼
② Build prompt: system instructions + KB context + conversation history
    │
    ▼
③ Gemini 1.5 Flash  →  answer text + usage metadata
    │
    ▼
④ Separate Gemini call: classify user message sentiment (happy/neutral/not_happy)
    │
    ▼
⑤ Persist user message + assistant message to SQLite
    │  (tokens, cost, sentiment, feedback_source=ai all stored per row)
    ▼
⑥ Return answer + full token breakdown to UI
```

### Resume + jobs flow

```
PDF / DOCX upload
    │
    ▼
① Parse to plain text in memory  (pypdf or python-docx — no disk write)
    │
    ▼
② Gemini 1.5 Flash  →  structured JSON: skills, roles, experience, summary
    │
    ▼
③ POST resume text to Alumnx MCP server  (search_jobs_by_resume tool)
    │   httpx handles: application/json response  OR  text/event-stream SSE
    ▼
④ Normalise job list → up to 8 job cards with title, company, location, link, tags
    │
    ▼
⑤ Persist as a message in the conversation (intent=resume)
    │
    ▼
⑥ Return resume summary + job cards to UI
```

---

## Security notes

- `GEMINI_API_KEY` and `ALUMNX_MCP_URL` are only ever read from `.env` — they never appear in code, logs, or responses.
- `.env`, `*.db`, and `kb_cache.txt` are in `.gitignore`.
- Uploaded resumes are parsed in memory; nothing is written to disk.
- The MCP link is personal to your Alumnx account. Do not share it publicly.
- The `post_job` MCP tool is never called — it creates a real job posting on the portal.

---

## Deployment (Render / Railway / Fly.io)

1. Set these environment variables in your host's dashboard:
   - `GEMINI_API_KEY`
   - `ALUMNX_MCP_URL`
   - `KB_DOC_URL` (leave as default unless the doc URL changes)
   - `SECRET_KEY` (any random 32-char string)

2. Set the **root directory** to `backend/`.

3. Set the **start command** to:
   ```bash
   uvicorn app.main:app --host 0.0.0.0 --port $PORT
   ```

4. SQLite works fine for the hackathon demo. For production, switch `DATABASE_URL` to a Postgres connection string and add `asyncpg` to `requirements.txt`.
