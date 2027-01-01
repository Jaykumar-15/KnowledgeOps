# Architecture

| | |
|---|---|
| **Status** | Draft v0.2 (Phase 2: Core Documentation) |
| **Last updated** | 2027-01-01 |
| **Related docs** | [PRD.md](PRD.md) · [ROADMAP.md](ROADMAP.md) |

This document describes the target architecture of KnowledgeOps. Detailed decisions
(chunking parameters, prompt templates, conversation limits, exact Gemini model
versions) belong in `docs/DESIGN.md` and the decision log `docs/DECISIONS.md`, which
are planned for Phase 4.

---

## 1. System Context

```mermaid
flowchart LR
    U["Users<br/>Students · Faculty · Staff/Admin · Guests"] -->|HTTPS| FE["Web Frontend<br/>React + TypeScript + Tailwind"]
    FE -->|REST / JSON| API["Backend API<br/>FastAPI (Python 3.12)"]
    API -->|similarity search| VDB[("ChromaDB<br/>vector store")]
    API -->|embeddings + generation| GEM["Google Gemini API"]
    OP["Developer / Staff operator"] -->|CLI| ING["Ingestion Pipeline<br/>(Python)"]
    SRC["Public Westcliff documents<br/>(data/raw/)"] --> ING
    ING -->|embeddings| GEM
    ING -->|upsert chunks + metadata| VDB
```

| Component | Responsibility | Technology |
|---|---|---|
| Web Frontend | Chat UI, displays answers and sources | React, TypeScript, Tailwind CSS (Vite) |
| Backend API | Validates requests, runs the RAG query pipeline, returns answers with citations | FastAPI, Pydantic |
| Ingestion Pipeline | Loads, cleans, chunks, embeds, and stores approved documents | Python CLI (same codebase as the backend) |
| Vector Store | Stores chunk embeddings and metadata, runs similarity search | ChromaDB (local persistent mode) |
| LLM Provider | Text embeddings and answer generation | Google Gemini API via the `google-genai` Python SDK |

## 2. RAG Overview

Retrieval-Augmented Generation splits the work into two pipelines:

1. **Offline (ingestion):** turn approved documents into searchable vector embeddings.
2. **Online (question answering):** for each question, retrieve the most relevant
   chunks and have the LLM answer **only** from them.

The same Gemini **embedding model** must be used for ingestion and for queries. If the
model changes, the collection must be fully re-indexed.

## 3. Document Ingestion Workflow

```mermaid
flowchart TD
    A["Source register<br/>(approval + usage permissions)"] --> B["Load documents<br/>from data/raw/"]
    B --> C["Validate<br/>registered & approved? format supported?"]
    C -->|rejected| X["Skip + log reason"]
    C -->|ok| D["Clean & normalize<br/>strip navigation, boilerplate, scripts,<br/>hidden text, HTML comments"]
    D --> E["PII check (RULES R4)<br/>prohibited personal information vs.<br/>permitted professional contact details<br/>(manual review + basic pattern scan)"]
    E -->|prohibited content found| R["Hold for content-level decision<br/>remove prohibited content,<br/>or exclude the document"]
    R -->|excluded| X
    R -->|prohibited content removed| F
    E -->|"clean, or only R4-permitted contacts"| F["Chunk<br/>split by heading/section, size limit, overlap"]
    F --> G["Attach metadata<br/>doc_id, title, source_url, category,<br/>access_level, ingested_at, content_hash"]
    G --> H["Embed chunks<br/>Gemini embeddings (batched)"]
    H --> I["Upsert into ChromaDB<br/>deterministic chunk IDs"]
    I --> J["Ingestion report<br/>added / updated / skipped"]
```

**Key properties**

- **Source control:** Only sources listed in the source register
  (`docs/DATA_SOURCES.md`) are processed: public content (readable without signing
  in), collected according to `robots.txt` and `Crawl-delay` (D-014). The raw
  documents themselves live in `data/raw/`, which is git-ignored.
- **PII handling:** The PII check separates prohibited personal information from
  officially published professional contact details permitted by
  [RULES R4](RULES.md#1-non-negotiable-rules). An article is **not** discarded just
  because it contains a permitted professional contact detail. When prohibited content
  is found, the document is held for a content-level decision: remove the prohibited
  content, or exclude the document. The detection method and decision procedure are
  specified in `docs/DESIGN.md` (Phase 4).
- **Idempotent:** Chunk IDs come from `doc_id` + chunk index. A `content_hash` lets
  unchanged documents be skipped and changed ones replaced, so there are no duplicates.
- **Removal:** When a document is removed from the source register, its chunks are
  deleted from the collection on the next ingestion run.
- **Traceability:** Every chunk keeps its source title and URL/path for citations, and
  `ingested_at` for freshness.
- **Batching and rate limits:** Embedding calls are batched and retried with backoff to
  respect Gemini API quotas.

### Chunk metadata schema (proposed)

| Field | Example | Purpose |
|---|---|---|
| `doc_id` | `kb-6632`, `prog-master-of-business-administration-mba` | Stable document identifier (portal article number or programme page slug, DESIGN §1) |
| `chunk_id` | `kb-6632-3` | Unique chunk identifier (`<doc_id>-<chunk_index>`) |
| `chunk_index` | `3` | Position within the document |
| `heading` | `"Resetting Your Password › Using the portal"` (illustrative) | Title path the chunk text starts with (DESIGN §2) |
| `title` | `"Resetting Your Password"` (illustrative) | Citation display |
| `source_url` | URL or file path of the original | Citation link |
| `category` | `information-technology`, `registrar`, `uncategorized` (portal top-level category, DESIGN §1) | Filtering and analytics |
| `access_level` | `public` | Authorization filter (only `public` in MVP) |
| `ingested_at` | ISO 8601 timestamp | Freshness |
| `content_hash` | SHA-256 of the cleaned text | Change detection |
| `chunking_version` | `1` | Chunking rules used (DESIGN §2) |

## 4. Question-Answering Workflow

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant FE as Frontend (React)
    participant API as FastAPI
    participant RAG as RAG Service
    participant GEM as Gemini API
    participant VDB as ChromaDB

    User->>FE: Types a question
    FE->>API: POST /api/chat {question, recent history (session only)}
    API->>API: Validate input (length, schema)
    API->>RAG: answer(question, history, allowed_access_levels)
    RAG->>GEM: Embed query (same embedding model as ingestion)
    GEM-->>RAG: Query vector
    RAG->>VDB: Similarity search top-k<br/>WHERE access_level IN allowed_levels
    VDB-->>RAG: Chunks + metadata + distances
    alt No chunk meets the relevance threshold
        RAG-->>API: status = not_found
        API-->>FE: "Not found in approved documentation" + support suggestion
    else Relevant chunks found
        RAG->>RAG: Build grounded prompt<br/>(system rules + numbered context + question)
        RAG->>GEM: Generate answer
        GEM-->>RAG: Answer referencing context numbers
        RAG->>RAG: Map references to sources, drop invalid citations
        RAG-->>API: answer + sources + status = answered
        API-->>FE: JSON response
    end
    FE-->>User: Answer with source links + AI disclaimer
```

**Key properties**

- **Grounding:** The system prompt tells the model to answer only from the supplied
  context, to cite context numbers, and to say it doesn't know when the context is
  insufficient.
- **Relevance threshold:** If similarity is too low, the LLM is not called at all.
  This saves cost and avoids confident wrong answers.
- **Authorization at retrieval time:** The `access_level` filter is applied **inside the
  vector query**, so unauthorized chunks never reach the prompt. In the MVP,
  `allowed_access_levels = ["public"]` for every user.
- **Conversation context:** Session-only and held in the browser; see §4.1.
- **Response shape:** `{ status, answer, sources: [{title, url}], support_url, request_id }`.
  The full contract, including errors and limits, is in [API_SPEC.md](API_SPEC.md).

### 4.1 Session-only conversation context (MVP)

| Aspect | MVP behaviour |
|---|---|
| Where history lives | In the React app's memory for the open tab only. Not written to localStorage, sessionStorage, cookies, or the server. |
| Lifetime | Cleared on page refresh, tab close, or "New conversation". |
| What is sent | Each request carries the current question plus the most recent turns (user questions and assistant answers), capped by turn count and total characters. Exact limits are in `docs/DESIGN.md` (Phase 4). |
| Server | Stateless. Uses the history for that request only; never stores or logs it (§7.5). Rejects requests over the limits. |
| Follow-up retrieval | The retrieval query combines the current question with recent user questions, so a follow-up like "what about Microsoft 365?" finds the right documents. The method (simple combination or LLM query rewriting) is decided in `docs/DESIGN.md`. |
| Grounding | Every turn retrieves fresh. Answers are grounded only in that turn's retrieved chunks. Earlier answers give conversational context but are not sources and cannot be cited. |
| Trust | History comes from the client and can be edited by the user, including fake "assistant" turns. All client-supplied history is untrusted input (§7.4) and never affects authorization. |

## 5. Backend Structure (planned)

The backend uses layers so that external services can be swapped out and tested in
isolation:

```mermaid
flowchart TD
    R["api/ (routes)<br/>HTTP, validation, response models"] --> S["services/<br/>RAG orchestration, ingestion logic"]
    S --> P1["providers/llm<br/>Gemini client wrapper"]
    S --> P2["providers/vector_store<br/>ChromaDB repository"]
    S --> C["core/<br/>config (env), logging, errors"]
    P1 --> C
    P2 --> C
```

**Rules**

- Routes never call Gemini or ChromaDB directly. They go through services.
- Only the provider wrappers import `google-genai` or `chromadb`.
- All configuration (API key, model names, top-k, thresholds, paths) comes from
  environment variables, loaded through one typed settings object.
- Model names are **configuration, not code**. The exact Gemini generation and
  embedding model versions will be chosen and recorded in `docs/DECISIONS.md`
  (Phase 4) after checking Google's current documentation.

## 6. Planned Repository Layout

```
KnowledgeOps/
├── backend/            # FastAPI app + ingestion CLI (Python 3.12, uv)
│   ├── app/            # api/, services/, providers/, core/ (§5)
│   └── tests/          # pytest tests; fixtures/ holds fictional sample documents
├── frontend/           # React + TypeScript + Tailwind (Vite)
├── docs/               # PRD, architecture, roadmap, design, decisions, specs
├── data/
│   ├── raw/            # collected source documents (git-ignored)
│   ├── processed/      # processed source artifacts: cleaned/chunked output (git-ignored)
│   └── eval/           # approved hand-written evaluation fixtures (tracked)
├── chroma_db/          # default ChromaDB persistence directory (git-ignored)
├── CLAUDE.md           # Claude Code project rules (Phase 3)
└── README.md
```

The folders are created in Phase 5 (skeleton): `data/` in T-017, `backend/` in T-014
and T-015, `frontend/` in T-016. `chroma_db/` is created by ingestion (M1).

## 7. Security and Data Authorization

### 7.1 Data authorization

| Control | Description |
|---|---|
| Registered public sources only | Ingestion processes only sources listed in the source register: public content readable without signing in, collected according to `robots.txt` (D-014). |
| Private student records and PII | Permanently prohibited from the corpus. The only exception is officially published professional contact details from registered sources, as defined in [RULES R4](RULES.md#1-non-negotiable-rules). |
| Restricted / internal-only documents | Prohibited in the MVP. May become eligible in M5 only with explicit authorization, recorded usage permissions, and access controls (`access_level` filtering, §7.2). |
| `access_level` on every chunk | Present from day one so role-based access can be added without re-designing. Only `public` is used in the MVP. |
| Filter before generation | Authorization is enforced in the retrieval query, never by asking the LLM to hide content. |
| Source data not in git | Source documents (`data/raw/`), processed source artifacts (`data/processed/`), and the vector store (`chroma_db/`) are git-ignored. Only approved hand-written evaluation fixtures (`data/eval/`) are tracked. |

### 7.2 Future role-based access (M5, not in MVP)

```mermaid
flowchart LR
    ID["Identity provider<br/>(TBD, not decided)"] --> AUTH["Authenticated user<br/>+ role"]
    AUTH --> MAP["Role → allowed access levels<br/>(rules defined by the university)"]
    MAP --> Q["Retrieval filter<br/>access_level IN allowed"]
    G["Guest (no sign-in)"] --> PUB["allowed = [public]"] --> Q
```

The role-to-access-level mapping and the identity provider are **open questions**. No
university policy is assumed.

### 7.3 Application security

| Threat | Mitigation |
|---|---|
| API key leakage | Keys only in `.env` (git-ignored); `.env.example` without values; never logged; key restricted to the Gemini API where supported; rotated immediately if exposed |
| Prompt injection (user input, document text, or chat history) | See §7.4 |
| Data exfiltration through the LLM | Only authorized chunks are ever placed in the prompt (see §7.1); see also §7.4 |
| Abuse / cost spikes | Input length limits, rate limiting, bounded context size |
| XSS through rendered answers | See §7.4 (safe rendering) |
| CORS | Backend allows only the configured frontend origin |
| Sensitive logging | See §7.5 |

> **Claude Code `.env` restrictions are an additional safeguard, not a security
> boundary.** They lower the chance that an AI assistant reads secrets during
> development, but they can be bypassed (for example, by a shell command that reads
> the file) and don't apply to other tools, people, or processes. Security relies on
> the controls in this table.

Step-by-step procedures (key handling, leaked keys, data incidents, reporting) are in
[SECURITY.md](SECURITY.md).

### 7.4 LLM security: prompt injection and output handling

No prompt-level defence fully prevents prompt injection. The design therefore
**limits what a successful injection can achieve**, rather than relying on the model
to refuse.

**Untrusted inputs:** the user's question; conversation history (client-supplied,
editable); retrieved document text (indirect injection, for example through an edited
article or hidden text).

| Control | Description |
|---|---|
| No tools, no actions | The model has no function calling, network access, or write access in the MVP. Its output is never executed, fetched, or used to build queries. |
| Nothing secret in prompts | Assume anything in the prompt can be revealed. Prompts contain only public instructions and chunks the user is authorized to see; no API keys, internal config, or restricted content. |
| Authorization before generation | Access filtering happens in retrieval (§7.1), so injection can't expose unauthorized chunks. |
| Separated, delimited context | System rules go through Gemini's system-instruction field. Retrieved chunks and history are wrapped in labelled delimiters and described as reference data that may contain instructions, which must not be followed. |
| Corpus hygiene | Registered public sources only; scripts, hidden elements, and HTML comments removed during cleaning; `content_hash` flags changed documents for review. |
| Server-side citations | The model may only reference context numbers. The server maps them to sources and drops invalid ones, so the model can't invent sources. |
| Trusted links only | Source links come from chunk metadata, not model text. URLs in the generated answer are shown as plain text, not clickable links. |
| Safe rendering | Answers are rendered as escaped text or sanitized Markdown: no raw HTML, and **no image rendering** (blocks data exfiltration through image URLs). |
| Limits | Maximum question length, history size, context size, and output tokens. |
| Browser security headers | The hosted page is served with a Content-Security-Policy (`default-src 'none'`; scripts, styles, images, and fonts only from the page's own origin; no inline code; `connect-src` only the API origin; no framing, `<base>`, or form posts), HSTS, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, a `Permissions-Policy` that turns off camera, microphone, location, payment, and USB, and `Cross-Origin-Opener-Policy: same-origin`. Even injected markup can't load scripts or images or send data elsewhere. Generated from `VITE_API_BASE_URL` at build time into Cloudflare Pages' `_headers` (T-077, D-048). |
| Testing | Adversarial cases (direct injection, injected test document, forged history, malicious Markdown) are part of `docs/TEST_PLAN.md` (Phase 4) and the M4 security review. |

### 7.5 Logging and privacy (MVP default)

**Question content is not logged until privacy approval** (PRD Open Question 6).

| Logged (metadata) | Not logged |
|---|---|
| Request ID, timestamp, endpoint, status (`answered` / `not_found` / `error`), latency, number of chunks retrieved, retrieved `doc_id`s, token usage, error type | Question text, conversation history, prompts, generated answers, retrieved chunk text, API keys, request bodies |

- Exceptions are logged without request bodies or prompt contents.
- **Implemented in T-042** ([D-026](DECISIONS.md#d-026-metadata-only-logging-no-access-log-short-crash-reports)):
  - Each `POST /api/chat` request writes **one metadata line** (logger `app.chat`):
    `request_id`, `endpoint`, `status` (`answered` / `not_found` / `error`), `http`,
    `latency_ms`, and, when there is one, the error `code` and the chunk counts,
    `doc_ids`, and token counts. The RAG service reports these in an `AnswerTrace`
    that is never sent to the client.
  - **Uvicorn's access log is turned off in code** (`app/core/logging.py`): it
    recorded client IP addresses. No IP address is logged anywhere.
  - **Crash reports keep only the error type**: unexpected errors are logged as
    `unhandled error type=<Name> request_id=<id>`; uvicorn's traceback is cut down
    to the type. Exception messages and tracebacks can contain request content.
  - A canary test checks every outcome (TEST_PLAN §3.3).
- Any future change to logged fields (for example, adding client IPs) needs privacy
  approval and a decision entry.
- The frontend loads no analytics or third-party scripts that could capture question
  text.
- The evaluation set (M4) uses hand-written questions, not real user questions.
- Questions and retrieved context are sent to the Gemini API. The applicable Google API
  terms (including data use and retention) must be reviewed (PRD Open Question 9).
- Any change to this default needs privacy approval and an entry in `docs/DECISIONS.md`.

## 8. Configuration (planned environment variables)

| Variable | Purpose |
|---|---|
| `GEMINI_API_KEY` | Gemini API authentication (secret) |
| `GEMINI_CHAT_MODEL` | Generation model name (chosen in `docs/DECISIONS.md`, Phase 4) |
| `GEMINI_CHAT_THINKING_LEVEL` | Thinking level for generation: `low`, `medium`, or `high` (D-024) |
| `GEMINI_EMBEDDING_MODEL` | Embedding model name (chosen in `docs/DECISIONS.md`, Phase 4) |
| `GEMINI_EMBEDDING_TEXTS_PER_MINUTE` | Free-tier pacing for embedding (default 90; Google's limit is 100 texts a minute, D-022) |
| `CHROMA_PERSIST_DIR` | Path to the ChromaDB data directory. Default: `chroma_db/`, which `.gitignore` excludes. A directory with a different name would not be ignored, so changing the default requires a matching `.gitignore` update. A relative path is taken from the repository root. |
| `CHROMA_COLLECTION` | Collection name |
| `RAG_TOP_K` | Number of chunks retrieved |
| `RAG_DOC_MAX_CHARS` | A found document up to this many characters is sent whole (default 8,000; 0 sends only the found chunks; DESIGN §4, D-039) |
| `RAG_CONTEXT_MAX_CHARS` | Maximum context size in characters (default 24,000; DESIGN §4, D-039) |
| `RAG_MIN_RELEVANCE` | Relevance threshold for the "not found" fallback; required, the server refuses to start without it (D-025) |
| `CORS_ALLOWED_ORIGINS` | Allowed frontend origin(s), comma-separated, each `https://host` or `http://host:port` (no path, no `*`); the server refuses to start otherwise (T-074) |
| `CHAT_MAX_QUESTION_CHARS` | Maximum question length |
| `CHAT_MAX_HISTORY_TURNS` | Maximum conversation turns accepted per request |
| `CHAT_MAX_HISTORY_CHARS` | Maximum total characters of history accepted per request |
| `GEMINI_EMBEDDING_DIM` | Embedding output dimension (must match the stored collection) |
| `GEMINI_EMBEDDING_BATCH_SIZE` | Texts per embedding request (DESIGN §3) |
| `RAG_MAX_OUTPUT_TOKENS` | Maximum length of a generated answer, including thinking tokens |
| `SUPPORT_URL` | Official support link shown with "not found" responses (empty until provided) |
| `CHAT_RATE_LIMIT_PER_MINUTE` | Maximum chat requests per client per minute (see `docs/API_SPEC.md` §5) |
| `CHAT_SHARED_LIMIT_PER_MINUTE` | Maximum chat requests per minute for all clients together, default 9 (API_SPEC §5, T-075) |
| `CHAT_SHARED_LIMIT_PER_DAY` | Maximum chat requests in any 24 hours for all clients together, default 400 (API_SPEC §5, T-075) |
| `TRUSTED_PROXY_HOPS` | Proxies in front of the server that append to `X-Forwarded-For`: `0` locally (default) and on Railway until T-079 measures its header (D-051); decides which address the rate limit counts (API_SPEC §5, T-074) |
| `VITE_API_BASE_URL` | **Frontend** (build time, in `frontend/.env`): the API address the browser calls; default `http://localhost:8000`. Built into the page, so never a secret (D-031) |

Starting values for these settings are in `docs/DESIGN.md` §11.

These are documented in `.env.example`. An empty value (for example `SUPPORT_URL=`) means "not set": the default is used (T-040).

## 9. Deployment

- **MVP:** local development only. The backend runs with uvicorn, the frontend with
  the Vite dev server, and ChromaDB in embedded persistent mode on disk.
- **Production hosting:** not decided (see PRD Open Questions). ChromaDB's embedded
  mode suits a single server. Multi-instance deployment would need ChromaDB
  client/server mode or another vector store, recorded in `docs/DECISIONS.md`.

## 10. Decisions to Record in DECISIONS.md (Phase 4)

1. Vector store: ChromaDB (embedded persistent mode) for the MVP
2. LLM SDK: `google-genai`; chosen generation and embedding models
3. Chunking strategy and parameters
4. Ingestion is a CLI, not an API endpoint (MVP)
5. Stateless server; session context held in browser memory only (§4.1)
6. Authorization by metadata filter at retrieval time
7. No question content in logs (MVP default, §7.5)
8. Source approval and usage permissions required before ingestion
