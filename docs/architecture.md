# Agent Architecture

## System overview

```
┌─────────────────────────────────────────────────────────────────┐
│                        Browser (User)                           │
│          static/index.html — vanilla JS, no build step          │
│    Chat tab (WhatsApp UI)  │  Analytics tab (Dashboard)         │
└──────────────┬──────────────────────────┬───────────────────────┘
               │  HTTP (same origin)      │  GET /api/analytics
               ▼                          ▼
┌─────────────────────────────────────────────────────────────────┐
│                    FastAPI Application                          │
│                    (uvicorn, single process)                     │
│                                                                 │
│  GET  /                → FileResponse static/index.html         │
│  POST /api/chat        → chat.py router                         │
│  POST /api/upload-resume → resume.py router                     │
│  POST /api/feedback    → feedback.py router                     │
│  GET  /api/conversations/{id} → conversations.py router         │
│  GET  /api/analytics   → analytics.py router                    │
└──────┬───────────────────────────┬──────────────────────────────┘
       │                           │
       ▼                           ▼
┌──────────────┐         ┌─────────────────────┐
│   Services   │         │   SQLite (aiosqlite) │
│              │         │                     │
│ gemini_      │         │  Conversation       │
│  client.py   │         │  Message            │
│   ↓ chat     │         │   • role            │
│   ↓ sentiment│         │   • content         │
│   ↓ resume   │         │   • intent          │
│  analysis    │         │   • sentiment       │
│              │         │   • feedback_source │
│ knowledge_   │         │   • input_tokens    │
│  base.py     │         │   • output_tokens   │
│   ↓ FAISS    │         │   • estimated_cost  │
│   vector     │         └─────────────────────┘
│   store      │
│              │
│ jobs_mcp.py  │──────────► Alumnx Jobs MCP Server
│   ↓ httpx    │            https://api.alumnx.com/mcp/<token>
│   JSON-RPC   │            tools: search_jobs_by_resume
│   SSE/JSON   │                   search_jobs_by_keyword
│              │
│ resume_      │◄── uploaded PDF/DOCX (parsed in memory)
│  parser.py   │
│              │
│ token_       │
│  tracker.py  │
└──────────────┘
```

---

## Request flow — Chat message

```
Browser                 FastAPI / chat.py           Services
  │                           │                        │
  │── POST /api/chat ─────────►                        │
  │   {session_id, message}   │                        │
  │                           │── get_or_create ──────►│ SQLite
  │                           │   Conversation         │
  │                           │                        │
  │                           │── retrieve_context ───►│ knowledge_base.py
  │                           │                        │  FAISS similarity search
  │                           │◄─ top-4 KB chunks ─────│  (embedding via Gemini)
  │                           │                        │
  │                           │── chat_with_context ──►│ gemini_client.py
  │                           │   (history + context)  │  Gemini 1.5 Flash
  │                           │◄─ answer + usage ──────│
  │                           │                        │
  │                           │── evaluate_sentiment ─►│ gemini_client.py
  │                           │   (user message)       │  Gemini 1.5 Flash
  │                           │◄─ happy/neutral/sad ───│
  │                           │                        │
  │                           │── persist ────────────►│ SQLite
  │                           │   user msg + asst msg  │
  │                           │   + token counts       │
  │                           │                        │
  │◄─ {answer, token_usage, ──│
  │    sentiment, conv_id}    │
```

---

## Request flow — Resume upload

```
Browser                 FastAPI / resume.py         Services
  │                           │                        │
  │── POST /api/upload-resume ►                        │
  │   multipart {session_id,  │                        │
  │              file.pdf}    │                        │
  │                           │── parse_resume ───────►│ resume_parser.py
  │                           │                        │  pypdf / python-docx
  │                           │◄─ plain text ──────────│  (memory only, no disk)
  │                           │                        │
  │                           │── analyze_resume_text ►│ gemini_client.py
  │                           │                        │  Gemini 1.5 Flash
  │                           │◄─ {skills, roles,  ────│
  │                           │    summary, years}     │
  │                           │                        │
  │                           │── search_jobs_by_ ────►│ jobs_mcp.py
  │                           │   resume(text)         │  httpx POST JSON-RPC
  │                           │                        │  → Alumnx MCP server
  │                           │◄─ job list ────────────│  (JSON or SSE response)
  │                           │                        │
  │                           │── persist ────────────►│ SQLite
  │                           │                        │
  │◄─ {resume_summary, ───────│
  │    jobs, token_usage}     │
```

---

## Data model

```
Conversation
  id            INTEGER PK
  session_id    TEXT  (UUID from browser localStorage)
  user_identifier TEXT  (optional)
  created_at    DATETIME
  updated_at    DATETIME
       │
       │ 1 ──── N
       ▼
Message
  id               INTEGER PK
  conversation_id  FK → Conversation
  role             TEXT  "user" | "assistant"
  content          TEXT
  intent           ENUM  knowledge | resume | greeting | other
  sentiment        ENUM  happy | neutral | not_happy
  feedback_source  ENUM  human | ai
  input_tokens     INTEGER
  output_tokens    INTEGER
  estimated_cost_usd REAL
  created_at       DATETIME
```

---

## MCP transport detail

The Alumnx Jobs MCP server uses the **Streamable HTTP** transport (MCP spec 2025).

```
FastAPI (jobs_mcp.py)
        │
        │  1. POST initialize  (once per process, via asyncio lock)
        │     → get session id
        │
        │  2. POST tools/call
        │     body: JSON-RPC 2.0
        │     {
        │       "method": "tools/call",
        │       "params": {
        │         "name": "search_jobs_by_resume",
        │         "arguments": {"resume": "..."}
        │       }
        │     }
        │
        │  Response is one of:
        │    Content-Type: application/json   → parse directly
        │    Content-Type: text/event-stream  → scan data: lines
        │                                       for first JSON-RPC object
        ▼
   Alumnx Jobs MCP Server
   https://api.alumnx.com/mcp/<token>
```

---

## Technology choices summary

| Concern | Choice | Why |
|---------|--------|-----|
| Web framework | FastAPI | Async, fast, auto-docs |
| UI delivery | Static HTML from FastAPI | Zero build step, single process |
| LLM | Gemini 1.5 Flash | Provided credits, fast, cheap |
| Embeddings | Google `text-embedding-004` | Same API key, no extra service |
| Vector search | FAISS in-process | Zero infrastructure |
| Database | SQLite + aiosqlite | Zero infrastructure, async |
| ORM | SQLModel | Pydantic + SQLAlchemy in one |
| MCP client | httpx (raw JSON-RPC) | No SDK overhead, handles SSE |
| Resume parsing | pypdf + python-docx | Covers both required formats |
| Session identity | Client-generated UUID in localStorage | No auth infrastructure needed |
