# Design Decisions

Every non-obvious choice made during implementation, with the alternatives considered for each one.

---

## 1. UI delivery — static file from FastAPI vs separate frontend

**Decision:** Serve a single `static/index.html` from FastAPI using `StaticFiles` + `FileResponse`.

**Alternatives considered:**
- **Next.js / React** (separate `frontend/` dir, `npm run build`, separate dev server) — requires Node.js, an npm install, a build step, and a second process to run. Two servers to deploy, two things to break.
- **Jinja2 templated HTML** served by FastAPI — adds no value since the page has no server-side data at render time. All data is fetched via JS after load.
- **FastAPI + HTMX** — cleaner than raw JS for some patterns, but adds a CDN dependency and was unfamiliar territory for a tight deadline.

**Why chosen:** Zero build step, zero extra dependencies, one process, one URL to deploy.

---

## 2. RAG approach — FAISS in-process vs external vector DB

**Decision:** FAISS running in-process, built from the KB doc at startup, plain-text cached to `kb_cache.txt`.

**Alternatives considered:**
- **Pinecone / Weaviate / Qdrant (hosted)** — requires a third external service, an API key, an upload step, and network latency on every query.
- **ChromaDB (local)** — good alternative, slightly heavier, persists to disk automatically. Chose FAISS because it's a LangChain standard and needs no server process.
- **SQLite FTS5 (full-text search)** — faster to set up, but semantic search quality is noticeably worse for paraphrased questions.
- **Dump the entire KB into every Gemini prompt** — Gemini 1.5 Flash has a 1M token context so it would technically work for a small KB, but token cost per query would be high and rate limits would hit fast.

**Why chosen:** Zero infrastructure, in-memory, fast after warmup, pairs naturally with LangChain's `GoogleGenerativeAIEmbeddings`.

---

## 3. LLM model — Flash vs Pro vs other providers

**Decision:** `gemini-1.5-flash` for all calls (chat, sentiment, resume analysis).

**Alternatives considered:**
- **Gemini 1.5 Pro** — better reasoning, ~10× more expensive per token and slower. The KB Q&A task doesn't need it.
- **Gemini 2.0 Flash** — newer, but `google-generativeai` 0.8.x SDK support was still settling at time of writing. The model name in `.env` is a one-line swap if you want to try it.
- **OpenAI GPT-4o-mini** — requires a second API key and breaks the Alumnx-provided Gemini credits.
- **One combined call for chat + sentiment** — collapsed into a single prompt to save a round trip was considered, but rejected: a separate call keeps the main chat prompt clean and the stage-wise token breakdown accurate.

**Why chosen:** Fastest Flash model, best cost/quality ratio for this task, matches the Alumnx-provided credits.

---

## 4. Sentiment evaluation — dedicated LLM call vs rule-based vs classifier

**Decision:** Separate Gemini call that returns one word: `happy`, `neutral`, or `not_happy`.

**Alternatives considered:**
- **VADER / TextBlob** — no extra API call, but only captures lexical sentiment. Misses things like "this doesn't answer my question" (negative intent, no negative words).
- **Fine-tuned classifier** — accurate, but requires training data and a model to host.
- **Post-hoc sentiment on the assistant's response** — the spec says to evaluate *user* sentiment, which makes more sense for feedback analysis.

**Why chosen:** One cheap Flash call per message. The spec requires AI-evaluated sentiment as a distinct `feedback_source`, so a real LLM call is the right fit.

---

## 5. Conversation persistence — SQLite vs PostgreSQL vs in-memory

**Decision:** SQLite via `aiosqlite` + SQLModel, file at `./alumnx_agent.db`.

**Alternatives considered:**
- **PostgreSQL** — production-grade, but requires a running Postgres server locally and a managed instance on deployment. Overkill for a hackathon demo.
- **In-memory dict** — simplest possible, but history is lost on every server restart, breaking the "memory across sessions" requirement.
- **Redis** — good for session state, but needs a separate process and doesn't give you relational query structure for the analytics endpoint.

**Why chosen:** Zero infrastructure, ships with Python, survives restarts, supports async via `aiosqlite`, and analytics queries are straightforward SQL aggregates. `DATABASE_URL` in `.env` makes swapping to Postgres trivial.

---

## 6. MCP integration — SDK vs raw httpx

**Decision:** Raw `httpx` with a hand-rolled JSON-RPC 2.0 client that handles both `application/json` and `text/event-stream` responses.

**Alternatives considered:**
- **`mcp` Python SDK** — the official client spins up a subprocess (`stdio` transport) or expects you to manage an async context manager wrapping a persistent connection. Added 3 extra dependencies and complexity for what is essentially two HTTP calls.
- **Requests (sync)** — would block FastAPI's event loop on every job search. Must be async.
- **aiohttp** — another async HTTP library, but `httpx` is already in the project and its API is cleaner.

**Why chosen:** The Alumnx MCP URL is a plain HTTP endpoint. Two `httpx.AsyncClient.post()` calls with JSON-RPC payloads is all that's needed. The SSE fallback handles both old and new Alumnx server versions.

---

## 7. Session identity — client UUID vs server auth vs cookies

**Decision:** Browser generates a `session_id` (UUID stored in `localStorage`) and sends it with every request.

**Alternatives considered:**
- **Server-issued JWT** — adds `python-jose`/`passlib`, a login form, and a token refresh flow. Zero benefit for a single-user hackathon demo.
- **Cookie-based session** — needs HTTPS + `SameSite` config to work reliably across deployments. Complicates local testing.
- **IP-based session** — not reliable behind proxies, breaks for mobile users.

**Why chosen:** A client-generated UUID in `localStorage` lets the evaluator open the app, chat, close the tab, reopen it, and still have their history — without any auth infrastructure.

---

## 8. Token cost tracking — per-message vs per-conversation only

**Decision:** Track tokens at both levels. Each `Message` row stores its own `input_tokens`, `output_tokens`, and `estimated_cost_usd`. The analytics endpoint sums them. The UI shows a running session total in the header pill.

**Alternatives considered:**
- **Conversation-level only** — loses the per-message breakdown the spec asks for.
- **Stage-level only** — useful for debugging but not queryable in the DB. Returned in the API response as a `stages` dict for the UI token tooltip.
- **Storing raw usage metadata JSON blob** — flexible but un-queryable. Keeping numeric columns makes the analytics SQL aggregates simple.

**Why chosen:** The spec explicitly requires "token usage and cost breakdowns at both query and conversation levels." Numeric columns per message satisfy both with a single `SUM()`.

---

## 9. Resume storage — in-memory vs disk vs database blob

**Decision:** Parse the uploaded file entirely in memory; never write it to disk or database.

**Alternatives considered:**
- **Save to `uploads/` directory** — allows re-processing later, but creates a PII storage problem. Resumes contain personal data and would require a retention policy.
- **Store as a blob in SQLite** — same PII concern, inflates the database file significantly.

**Why chosen:** The spec rule says "keys and resumes are handled safely." In-memory parsing for the duration of the request is the safest approach. The extracted `summary_json` stored in the message row is enough for history replay.

---

## 10. Feedback UX — emoji buttons vs thumbs vs stars

**Decision:** Three emoji buttons (😊 😐 😞) below each assistant message, mapping to `happy / neutral / not_happy`.

**Alternatives considered:**
- **Thumbs up / down** — only two states; loses the neutral signal the spec names explicitly.
- **1–5 star rating** — more granular but doesn't map to the three sentiment buckets in the data model.
- **Separate feedback modal** — higher friction; users won't navigate to it in a chat context.

**Why chosen:** Three states exactly match the spec's enum. Inline buttons with no extra click match how WhatsApp reactions work.

---

## 11. MCP initialize handshake — always vs once vs skip

**Decision:** Run `initialize` once per process, guarded by an `asyncio.Lock`, storing a sentinel value so it never runs twice.

**Alternatives considered:**
- **Skip initialize entirely** — some MCP servers allow `tools/call` without prior initialization. Risky: the Alumnx server may reject calls without a session.
- **Initialize on every call** — correct but wastes a round trip on every job search.
- **Initialize in `lifespan`** — cleaner, but the MCP URL might not be set at startup in development. Lazy init on first call is more resilient.

**Why chosen:** Lazy singleton with a lock is safe under FastAPI's async concurrency (multiple coroutines can call `search_jobs_*` concurrently on startup) and avoids the extra round trip on subsequent calls.
