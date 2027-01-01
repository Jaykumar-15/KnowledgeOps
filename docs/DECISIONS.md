# Decisions

| | |
|---|---|
| **Status** | Living document (created in Phase 4, T-007) |
| **Last updated** | 2027-01-01 |
| **Related docs** | [ARCHITECTURE.md](ARCHITECTURE.md) · [PRD.md](PRD.md) · [RULES.md](RULES.md) · [TASKS.md](TASKS.md) |

The project's decision log. Each entry records **why** a significant or hard-to-reverse
choice was made ([RULES §2.4](RULES.md#2-documentation-first)). The design itself stays
in its owning document; entries link to it instead of repeating it.

**Rules for this file:**
- IDs (`D-001`, `D-002`, …) are permanent and never reused.
- Entries are not rewritten after they are accepted. To change a decision, add a new
  entry and mark the old one **Superseded by D-xxx**.
- **Statuses:** Proposed (recommended, owner may still change it) · Accepted ·
  Superseded · Rejected.
- Facts that can change (model names, SDK versions, terms) list their sources and the
  date they were checked.

---

## Index

| ID | Decision | Status |
|---|---|---|
| [D-001](#d-001-python-312-managed-by-uv) | Python 3.12 managed by uv | Accepted |
| [D-002](#d-002-chromadb-in-embedded-persistent-mode) | ChromaDB in embedded persistent mode | Accepted |
| [D-003](#d-003-google-genai-sdk) | `google-genai` SDK | Accepted |
| [D-004](#d-004-chat-model-gemini-38-flash) | Chat model `gemini-3.8-flash` | Superseded by D-029 |
| [D-005](#d-005-embedding-model-gemini-embedding-2-at-768-dimensions) | Embedding model `gemini-embedding-2` at 768 dimensions | Proposed |
| [D-006](#d-006-chunking-strategy) | Chunking strategy | Accepted |
| [D-007](#d-007-ingestion-is-a-cli-not-an-api-endpoint) | Ingestion is a CLI, not an API endpoint | Accepted |
| [D-008](#d-008-stateless-server-chat-history-in-browser-memory-only) | Stateless server; chat history in browser memory only | Accepted |
| [D-009](#d-009-authorization-by-metadata-filter-at-retrieval-time) | Authorization by metadata filter at retrieval time | Accepted |
| [D-010](#d-010-no-question-or-answer-content-in-logs) | No question or answer content in logs | Accepted |
| [D-011](#d-011-source-approval-and-usage-permissions-before-ingestion) | Source approval and usage permissions before ingestion | Superseded by D-014 |
| [D-012](#d-012-backend-dev-tools-dependencies-added-when-first-used) | Backend dev tools; dependencies added when first used | Accepted |
| [D-013](#d-013-frontend-toolchain-and-version-limits) | Frontend toolchain and version limits | Accepted |
| [D-014](#d-014-public-sources-may-be-collected-without-approval) | Public sources may be collected without approval | Accepted |
| [D-015](#d-015-crawler-libraries-httpx-and-beautiful-soup-own-robotstxt-reader) | Crawler libraries: httpx and Beautiful Soup; own robots.txt reader | Accepted |
| [D-016](#d-016-cleaner-markdownify-article-number-ids-and-portal-categories) | Cleaner: markdownify, article-number IDs, and portal categories | Accepted |
| [D-020](#d-020-gemini-api-free-tier-only) | Gemini API free tier only | Accepted |
| [D-021](#d-021-chromadb-15x-cosine-collection-own-embeddings) | ChromaDB 1.5.x: cosine collection, own embeddings | Accepted |
| [D-022](#d-022-free-tier-embedding-pacing-90-texts-per-minute) | Free-tier embedding pacing: 90 texts per minute | Accepted |
| [D-023](#d-023-web-framework-fastapi-0165-and-uvicorn-054) | Web framework: FastAPI 0.165 and uvicorn 0.54 | Accepted |
| [D-024](#d-024-chat-generation-thinking-level-low-2048-output-tokens-30-s-budget) | Chat generation: thinking level low, 2,048 output tokens, 30 s budget | Accepted |
| [D-025](#d-025-relevance-threshold-065) | Relevance threshold 0.65 | Accepted |
| [D-026](#d-026-metadata-only-logging-no-access-log-short-crash-reports) | Metadata-only logging; no access log; short crash reports | Accepted |
| [D-027](#d-027-catch-network-errors-from-both-httpx-and-httpx2) | Catch network errors from both `httpx` and `httpx2` | Accepted |
| [D-028](#d-028-free-tier-chat-budget-3-per-minute-16-per-day) | Free-tier chat budget: 3 per minute, 16 per day | Superseded by D-029 |
| [D-029](#d-029-chat-model-gemini-35-flash-lite-budget-9-per-minute-400-per-day) | Chat model `gemini-3.5-flash-lite`; budget 9 per minute, 400 per day | Accepted |
| [D-030](#d-030-answer-rendering-own-markdown-subset-renderer) | Answer rendering: own Markdown subset renderer | Accepted |
| [D-031](#d-031-frontend-calls-the-api-directly-at-vite_api_base_url) | Frontend calls the API directly at `VITE_API_BASE_URL` | Accepted |

**Not yet decided** (no entry until the owner decides): whether question logging is
ever allowed (T-022, [PRD Open Question 6](PRD.md#12-open-questions)), and the
minimum-age requirement (Open Question 10).

---

## D-001: Python 3.12 managed by uv

**Date:** 2026-11-20 · **Status:** Accepted (owner)

- **Context:** The backend needs a fixed Python version. The development machine's
  system Python is 3.14 and must not be modified.
- **Decision:** Python 3.12, pinned with `.python-version` and managed by `uv`, which
  also manages dependencies (`pyproject.toml`, `uv.lock`).
- **Alternatives:** The system Python 3.14 (newer than what some libraries support, and
  shared with the OS); pip + venv (no lock file by default).
- **Consequences:** Every contributor installs uv. The system Python stays untouched
  ([RULES §5](RULES.md#5-python-backend)).

## D-002: ChromaDB in embedded persistent mode

**Date:** 2026-11-20 · **Status:** Accepted (owner's chosen stack)

- **Context:** The MVP needs a vector store for a small corpus of help articles, run
  locally.
- **Decision:** ChromaDB in embedded persistent mode, stored in `chroma_db/`
  (git-ignored; [ARCHITECTURE §6](ARCHITECTURE.md#6-planned-repository-layout)).
- **Alternatives:** A hosted vector database (extra service, cost, and data leaves the
  machine); PostgreSQL with pgvector (more setup than the MVP needs).
- **Consequences:** No separate database server. Embedded mode suits a single process;
  production hosting may need client/server mode or another store, which would be a
  new decision ([ARCHITECTURE §9](ARCHITECTURE.md#9-deployment)). Only provider modules
  import `chromadb` ([RULES §5](RULES.md#5-python-backend)).

## D-003: `google-genai` SDK

**Date:** 2026-11-20 · **Status:** Accepted (verified in T-005)

- **Context:** The backend calls Gemini for generation and embeddings.
- **Decision:** Use the `google-genai` Python SDK (`from google import genai`). The API
  key is read by the typed settings object and **passed explicitly** to
  `genai.Client(api_key=...)`.
- **Facts checked on 2026-11-20:**
  - Latest version 3.6.1 (released 2026-11-18); requires Python ≥3.11, so 3.12 is
    supported.
  - The legacy `google-generativeai` library has been deprecated since 2025-11-30 and is
    not actively maintained.
  - If both `GEMINI_API_KEY` and `GOOGLE_API_KEY` are set, the SDK uses
    `GOOGLE_API_KEY`. Passing the key explicitly avoids a stray variable overriding it.
  - The PyPI page still advises pinning below 3.0.0, which conflicts with the current
    3.x release. The version constraint is decided when dependencies are added (T-014).
- **Alternatives:** `google-generativeai` (deprecated); calling the REST API directly
  (more code to maintain).
- **Consequences:** Only provider modules import `google-genai`. Unit tests mock it
  ([RULES §8](RULES.md#8-testing-and-definition-of-done)).
- **Sources:** <https://pypi.org/project/google-genai/> ·
  <https://aistudio.google.com/docs/libraries> ·
  <https://aistudio.google.com/docs/migrate> ·
  <https://googleapis.github.io/python-genai/> (the `ai.google.dev/gemini-api/docs/...`
  pages redirect to `aistudio.google.com/docs/...`).

## D-004: Chat model `gemini-3.8-flash`

**Date:** 2026-11-20 · **Status:** Superseded by
[D-029](#d-029-chat-model-gemini-35-flash-lite-budget-9-per-minute-400-per-day) (2026-12-01)

- **Rechecked on 2026-11-26 (T-036):** still Stable; no shutdown date announced
  and no replacement named on the deprecations page; free of charge on the free
  tier for input and output (thinking tokens count as output). Free-tier rate
  limits are not published; AI Studio shows them per account. Thinking settings
  are in [D-024](#d-024-chat-generation-thinking-level-low-2048-output-tokens-30-s-budget).

- **Context:** Answers are generated from retrieved help-article text. The task needs
  good instruction following and grounding, low latency, and low cost, more than deep
  reasoning.
- **Decision:** `gemini-3.8-flash`, a stable (GA) model, set through
  `GEMINI_CHAT_MODEL` ([ARCHITECTURE §8](ARCHITECTURE.md#8-configuration-planned-environment-variables)).
  Only stable models are used, never preview or experimental ones.
- **Facts checked on 2026-11-20:**
  - `gemini-3.8-flash`: GA 2026-09-02, described as "our most intelligent Flash model";
    input limit 1,048,576 tokens, output limit 65,536 tokens.
  - `temperature`, `top_p`, and `top_k` have been deprecated since 2026-07-21, so the
    design must not rely on them.
  - Deprecated models can be routed automatically to a newer model (for example
    `gemini-2.5-flash` from 2026-12-01), which changes behaviour without a code change.
- **Alternatives:**
  - `gemini-3.5-flash-lite`: cheaper and faster; a fallback if cost matters more than
    quality.
  - `gemini-4-carbon`, `gemini-4-neon`, `gemini-4-argon`: newer and more capable, but
    more expensive than the MVP needs.
  - `gemini-4-hydrogen`: newest (GA 2026-11-12); its tier relative to Flash was not
    clear from the docs.
  - 2.x models: shut down or deprecated.
- **Consequences:** Changing the chat model is a configuration change, but it needs
  the evaluation set to be re-run (M4) and a new entry here. The same applies when a
  deprecation notice affects the configured model.
- **Sources:** <https://aistudio.google.com/docs/models> ·
  <https://aistudio.google.com/docs/models/gemini-3.8-flash> ·
  <https://aistudio.google.com/docs/deprecations> ·
  <https://aistudio.google.com/docs/changelog>

## D-005: Embedding model `gemini-embedding-2` at 768 dimensions

**Date:** 2026-11-20 · **Status:** Proposed (owner may change it)

- **Context:** Chunks and questions are embedded with the same model so they can be
  compared. Vectors from different models or sizes can't be mixed.
- **Decision:** `gemini-embedding-2`, set through `GEMINI_EMBEDDING_MODEL`, with an
  output dimensionality of **768**.
- **Facts checked on 2026-11-20:**
  - GA since 2026-04-22, with no shutdown date announced. Default output is 3072
    dimensions; 768 and 1536 are recommended smaller sizes, and the model normalizes
    reduced vectors automatically.
  - **No `task_type` field.** The task is written into the input text instead, for
    example `title: {title} | text: {content}` for documents and
    `task: search result | query: {content}` for questions.
  - Maximum input is 8,192 tokens.
  - *To re-check before implementation* (these came from a summary of a truncated
    page): the supported dimension range (128–3072) and that longer input is silently
    truncated.
- **Alternatives:**
  - `gemini-embedding-001`: older, shuts down on 2028-05-14, uses `task_type`.
  - 1536 or 3072 dimensions: more storage and slower search for little expected gain
    on a small corpus. Can be revisited in M4 with the evaluation set.
- **Consequences:**
  - The exact input prefixes for documents and questions are defined in `DESIGN.md`
    (T-006).
  - Chunks must stay well below 8,192 tokens (D-006).
  - The model name and dimension should be stored with the ChromaDB collection, so a
    mismatch is detected instead of silently mixing vectors.
  - Changing the model or dimension requires **re-embedding the whole corpus** and a
    new entry here.
- **Sources:** <https://aistudio.google.com/docs/embeddings> ·
  <https://aistudio.google.com/docs/deprecations>

## D-006: Chunking strategy

**Date:** 2026-11-20 · **Status:** Accepted (owner, with the parameters in T-006)

- **Context:** Retrieval quality depends on how documents are split. Help articles are
  usually short and organized by headings.
- **Decision:** Split by heading or section first, then by a size limit with overlap
  ([ARCHITECTURE §3](ARCHITECTURE.md#3-document-ingestion-workflow)). Each chunk keeps its
  article title and source URL for citations. The parameters (target ~400 tokens,
  maximum ~800, overlap ~60, `chunking_version` 1) are in
  [DESIGN §2](DESIGN.md#2-chunking) and tuned in M4.
- **Alternatives:** Fixed-size chunks only (cut through steps and headings); whole
  articles as single chunks (weaker retrieval for long articles).
- **Consequences:** Changing chunking parameters requires re-ingesting the corpus.

## D-007: Ingestion is a CLI, not an API endpoint

**Date:** 2026-11-20 · **Status:** Accepted (approved architecture)

- **Context:** Ingestion is run occasionally by the project owner, not by users.
- **Decision:** Ingestion is a command-line tool in the backend. The API has no
  ingestion endpoint in the MVP.
- **Alternatives:** An admin API endpoint or UI (needs authentication and adds attack
  surface; listed as a future idea in [ROADMAP](ROADMAP.md#future-ideas-unprioritized)).
- **Consequences:** Only someone with access to the machine and the source files can
  change the knowledge base.

## D-008: Stateless server; chat history in browser memory only

**Date:** 2026-11-20 · **Status:** Accepted (owner)

- **Context:** Follow-up questions need recent conversation context, but storing
  conversations creates privacy obligations.
- **Decision:** The server stores no conversations. History lives only in React
  component state and clears on refresh, tab close, or "New conversation". It is sent
  with each request and treated as untrusted
  ([ARCHITECTURE §4.1](ARCHITECTURE.md#41-session-only-conversation-context-mvp)).
- **Alternatives:** Server-side sessions or a database (privacy approval needed);
  `localStorage` (history persists on shared computers).
- **Consequences:** No conversation data to protect or delete on the server. History
  is lost on refresh. History size is limited per request (`CHAT_MAX_HISTORY_TURNS`).

## D-009: Authorization by metadata filter at retrieval time

**Date:** 2026-11-20 · **Status:** Accepted (approved architecture)

- **Context:** Some documents may be restricted in the future (M5). The model must
  never see text the user isn't allowed to read.
- **Decision:** Every chunk has an `access_level`. Retrieval filters on the user's
  allowed levels **before** anything is sent to the model. The MVP has only `public`
  ([ARCHITECTURE §7.1](ARCHITECTURE.md#71-data-authorization)).
- **Alternatives:** Telling the model in the prompt what not to reveal (unreliable;
  prompt injection can bypass it); filtering after generation (too late).
- **Consequences:** Role-based access in M5 only needs a role → `access_level` mapping
  ([ARCHITECTURE §7.2](ARCHITECTURE.md#72-future-role-based-access-m5-not-in-mvp)).

## D-010: No question or answer content in logs

**Date:** 2026-11-20 · **Status:** Accepted (owner)

- **Context:** Questions may contain personal information, and no privacy approval
  exists for storing them.
- **Decision:** Logs contain metadata only (for example timing, status, counts). No
  question, answer, history, or prompt content
  ([RULES R5](RULES.md#1-non-negotiable-rules),
  [ARCHITECTURE §7.5](ARCHITECTURE.md#75-logging-and-privacy-mvp-default)).
- **Alternatives:** Logging questions for quality evaluation (needs privacy approval:
  T-022, [PRD Open Question 6](PRD.md#12-open-questions)).
- **Consequences:** Quality is measured with a hand-written evaluation set, not real
  user questions. Changing this needs privacy approval and a new entry that supersedes
  this one.

## D-011: Source approval and usage permissions before ingestion

**Date:** 2026-11-20 · **Status:** Superseded by
[D-014](#d-014-public-sources-may-be-collected-without-approval) (2026-11-23)

- **Context:** University content belongs to the university. Public accessibility is
  not permission to collect, store, embed, or reuse it in AI-generated answers.
- **Decision:** A source is ingested only when it has a complete entry in the source
  register (`docs/DATA_SOURCES.md`, T-010) with recorded approval and usage permissions
  ([RULES R3](RULES.md#1-non-negotiable-rules),
  [PRD §5](PRD.md#5-knowledge-sources)).
- **Alternatives:** Ingesting public pages without approval (rejected by the owner).
- **Consequences:** M1 with real data is blocked until approval is obtained (T-021).
  Development and testing use hand-written sample documents until then.

## D-012: Backend dev tools; dependencies added when first used

**Date:** 2026-11-23 · **Status:** Accepted (owner, T-014)

- **Context:** Phase 5 creates the backend project, but no application code exists
  yet. RULES §7 requires every dependency to be justified, and RULES §8 requires type
  checks.
- **Decision:** The backend starts with **development tools only**: Ruff (lint and
  format), pytest (tests), and **mypy in strict mode** (type checks). Runtime libraries
  are added in the milestone whose code first uses them: `google-genai` and `chromadb`
  in M1; FastAPI, Uvicorn, and pydantic-settings in M2. The backend is pinned to Python
  3.12 (`backend/.python-version`, `requires-python = ">=3.12,<3.13"`).
- **Alternatives:** Pyright as the type checker (needs Node.js in the Python
  toolchain); adding all runtime libraries now (unused code in the lock file,
  dependencies not justified by any code yet).
- **Consequences:** `pyproject.toml` stays small, and each runtime library is
  justified in the task that adds it. Python 3.11 would also meet `google-genai`'s
  minimum, but 3.12 was kept as the stable, well-supported choice (D-001).

## D-013: Frontend toolchain and version limits

**Date:** 2026-11-23 · **Status:** Accepted (owner, T-016)

- **Context:** The frontend needs a build tool, strict TypeScript, Tailwind, lint,
  format, and test tooling (RULES §6). Versions were checked on the npm registry on
  2026-11-23. Development uses Node 24.13.1.
- **Decision:** Vite 8 with `@vitejs/plugin-react`, React 19.3, Tailwind CSS 4 (through
  `@tailwindcss/vite`, no config file), ESLint 10 with `typescript-eslint` (strict),
  React Hooks and React Refresh rules, Prettier 3 (88-character lines, with
  `eslint-config-prettier`), and Vitest 5 with jsdom and Testing Library. Config files
  are hand-written; the `create-vite` template was not used because it adds demo code.
  Two version limits:
  - **TypeScript stays on 6.0.x** (`~6.0.3`): `typescript-eslint` 8.74 supports
    TypeScript `<6.1.0`, so TypeScript 7 can't be linted yet.
  - **jsdom stays on 29** (`^29.1.1`): jsdom 30 and later need Node `^24.15.0`.
- **Alternatives:** The `create-vite` template (demo code to remove); happy-dom instead
  of jsdom (less complete browser emulation); upgrading Node to lift the jsdom limit
  (not needed yet).
- **Consequences:** Revisit TypeScript 7 when `typescript-eslint` supports it, and
  jsdom 30+ after a Node upgrade. `package-lock.json` is committed.

## D-014: Public sources may be collected without approval

**Date:** 2026-11-23 · **Status:** Accepted (owner, T-023) · **Supersedes:**
[D-011](#d-011-source-approval-and-usage-permissions-before-ingestion)

- **Context:** D-011 required university approval before ingesting any source. No
  approval has been obtained (T-021), which blocked M1 with real data. The Westcliff
  Services Portal Knowledge Base (S-001) is readable without signing in, and its
  `robots.txt` (checked 2026-11-23) allows `/TDClient/*` with `Crawl-delay: 5`. The
  portal has no public data API, so collection means reading the article HTML pages.
- **Decision:** Publicly accessible content may be collected without approval
  ([RULES R3](RULES.md#1-non-negotiable-rules)): only pages readable without signing
  in, following `robots.txt` and `Crawl-delay`. Each source is listed in
  `DATA_SOURCES.md` as a record, not as an approval gate.
- **Unchanged:** No private student records or PII, no restricted or internal-only
  content, and no committing collected data or the vector store
  ([RULES R4](RULES.md#1-non-negotiable-rules)).
- **Alternatives:** Keeping D-011 and waiting for university approval; owner approval
  of public sources with recorded conditions; a one-off exception for S-001 only (all
  considered and not chosen by the owner).
- **Consequences:** M1 can start with real data. This project rule does not grant any
  rights from Westcliff University; the portal's terms of use still apply, and the
  owner accepts that risk. T-021 is cancelled. If the university objects, collected
  data is deleted and the source is marked Removed.

## D-015: Crawler libraries: httpx and Beautiful Soup; own robots.txt reader

**Date:** 2026-11-23 · **Status:** Accepted (owner, T-024)

- **Context:** The crawler (T-024) downloads public knowledge-base pages and finds
  links in them. These are the backend's first runtime dependencies (D-012).
- **Decision:**
  - `httpx` (0.28.1) for HTTP: timeouts and a clean client API, and
    `httpx.MockTransport` lets tests use a fake website with no network. FastAPI's
    test client also uses it, so it is needed in M2 anyway.
  - `beautifulsoup4` (4.15.0) to find links and read the breadcrumb; it ships type
    hints and is reused by the cleaner (T-025).
  - A small robots.txt reader in `app/services/kb_crawler.py` instead of the
    standard library's `urllib.robotparser`, which ignores `*` and `$` wildcards and
    applies the first matching rule instead of the most specific one (RFC 9309).
    Found by the tests; Westcliff's `robots.txt` uses `*` patterns.
- **Alternatives:** `requests` (no built-in mock transport, sync only); `urllib`
  (clumsy timeouts and no test transport); `lxml` or `selectolax` parsers (faster
  but unnecessary at this size); `urllib.robotparser` (incorrect for these rules).
- **Consequences:** `pyproject.toml` lists two runtime dependencies; `uv.lock` is
  updated. The robots.txt reader has its own unit tests.

## D-016: Cleaner: markdownify, article-number IDs, and portal categories

**Date:** 2026-11-24 · **Status:** Accepted (owner, T-025)

- **Context:** The cleaner (T-025) turns crawled article pages into Markdown. The
  design's `doc_id` (`<category>-<title>`) and its fixed category list (`it`,
  `accounts-access`, `google-workspace`, `microsoft-365`, `my-westcliff`) were written
  before the real portal was seen. The portal has 11 top-level categories (Registrar,
  Financial Aid, International Affairs, …) and every article has a permanent number.
- **Decision:**
  - `markdownify` (1.2.4) converts the article HTML to Markdown. It depends only on
    `beautifulsoup4` (already used, D-015), ships type hints, and handles nested
    lists and tables, which are easy to get wrong by hand.
  - `doc_id` is `kb-<article number>` (for example `kb-6632`): it never changes when
    an article is renamed, and two articles can't clash.
  - `category` is the slug of the portal's top-level category (`information-technology`,
    `military-veterans`, …), or `uncategorized`; the full path is kept as
    `category_path`.
  - Images are removed: their alt text on the portal is generic.
- **Alternatives:** A hand-written HTML-to-Markdown converter (more code to get
  right); `html2text` (GPL-licensed); title-based IDs (change on rename); mapping
  articles onto the original five categories (most articles don't fit).
- **Consequences:** DESIGN §1, ARCHITECTURE §3, DATA_SOURCES, and TEST_PLAN examples
  use the new formats. `doc_id` alone isn't human-readable; the title is stored next
  to it.

## D-017: PII review record committed to git, tied to the content hash

**Date:** 2026-11-24 · **Status:** Accepted (owner, T-026)

- **Context:** DESIGN §8 requires the owner to review every new or changed document
  for personal information before chunking, and to record the decision without the
  personal data. The decisions must survive re-running the cleaner, which rewrites
  `data/processed/`.
- **Decision:** Decisions are kept in `data/pii_review.json`, committed to git: one
  row per document with `doc_id`, `content_hash`, decision (`clean`, `permitted`,
  `excluded`), date, and an optional reason category. Never the flagged text. A
  decision counts only while the document's `content_hash` matches. Only `clean`
  and `permitted` documents are chunked. The automatic scan is regular expressions
  only (no new dependency).
- **Alternatives:** Storing the record in `data/processed/kb/` (git-ignored, lost
  when the folder is rebuilt, no history); a PII library such as Presidio (heavy,
  needs language models, more than this small public source needs).
- **Consequences:** Review history is visible in git. Changed articles must be
  reviewed again. Removing a single passage is not built yet (backlog); a
  prohibited document is excluded instead.

## D-018: Project renamed from AI-university to KnowledgeOps

**Date:** 2026-11-25 · **Status:** Accepted (owner, T-030)

- **Context:** The owner no longer wants the name "AI-university" for the project.
- **Decision:** The project is called **KnowledgeOps** everywhere in the repository:
  docs, page title and heading, package names (`knowledgeops-backend`,
  `knowledgeops-frontend`), and the crawler User-Agent
  (`KnowledgeOps-kb-crawler/0.1 (student project)`). "Westcliff University" is the
  institution and is unchanged. Renaming the GitHub repository, the git remote URL,
  and the local folder are owner actions outside the repository.
- **Alternatives:** Keeping the old name in package names or the User-Agent (leaves
  the old name visible to users and to the crawled site).
- **Consequences:** The crawler identifies itself with the new name; `robots.txt`
  matching uses the new product token. Folder trees in README and ARCHITECTURE show
  `KnowledgeOps/`, which matches the repository only after the owner renames the
  folder.

## D-019: Embedding provider: google-genai 3.x, pydantic-settings, batches of 20

**Date:** 2026-11-25 · **Status:** Accepted (owner, T-028)

- **Context:** T-028 needs the Gemini SDK (D-003) and one typed settings object
  (RULES §5).
- **Decision:**
  - `google-genai` `>=3.6.1,<4`. The PyPI page still advises pinning `< 3.0.0`, but
    3.x is the current release and `uv.lock` pins the exact version.
  - `pydantic-settings` (2.16.3) reads settings from the environment and the
    git-ignored `.env`. The API key is a `SecretStr`, so it never prints. FastAPI
    (M2) uses the same Pydantic models.
  - Each text is sent as its own `Content` item, up to 20 per request
    (`GEMINI_EMBEDDING_BATCH_SIZE`, at most 100).
- **Facts checked on 2026-11-25:**
  - google-genai 3.6.1 is the latest version (requires Python ≥3.11);
    pydantic-settings 2.16.3 (2026-11-13).
  - `gemini-embedding-2` "produces a single aggregated embedding for multiple
    inputs". In the SDK source (3.6.1), a list of strings becomes one `Content`
    (combined embedding); a list of `Content` items becomes one `batchEmbedContents`
    request with one embedding per item, "in the same order as provided".
  - Dimensions 128–3072 (768 recommended, auto-normalized); `task_type` not
    supported; 8,192 input tokens. API errors are `google.genai.errors.APIError`
    with the HTTP status in `.code`.
  - **Not published:** a maximum number of texts per `batchEmbedContents` request,
    and the requests-per-minute limit for `gemini-embedding-2` (only shown per
    account in AI Studio). Hence the small, configurable batch size.
- **Alternatives:** One request per text (212 requests for the current corpus, slower
  and more likely to hit rate limits); hand-written settings with `os.environ` plus
  a `.env` parser (more code, same result).
- **Consequences:** The live test (`uv run pytest -m live`, owner's approval only)
  checks that two texts give two separate, normalized 768-number vectors. If the API
  rejects batches of 20, lower `GEMINI_EMBEDDING_BATCH_SIZE`.
- **Sources:** <https://aistudio.google.com/docs/embeddings> ·
  <https://aistudio.google.com/api-reference/embeddings/batch-embed-contents> ·
  <https://aistudio.google.com/docs/rate-limits> ·
  <https://googleapis.github.io/python-genai/> ·
  <https://pypi.org/project/google-genai/> ·
  <https://pypi.org/project/pydantic-settings/>

## D-020: Gemini API free tier only

**Date:** 2026-11-25 · **Status:** Accepted (owner, T-031)

- **Context:** [PRD Open Question 9](PRD.md#12-open-questions) asked which Gemini API
  tier to use.
- **Decision:** The free tier for the whole project, development and production
  ([RULES R12](RULES.md#1-non-negotiable-rules)). No billing account on the key's
  Google Cloud project, no paid-only features.
- **Facts checked on 2026-11-25:**
  - The free tier charges nothing for Gemini Embedding / Gemini Embedding 2 input or
    for Flash-class models.
  - Free-tier ("Unpaid Services") inputs and outputs may be used to improve Google's
    products, and human reviewers may read them (after they are disconnected from
    the account and API key).
  - Free-tier rate limits are not published per model; AI Studio shows them for
    each account.
- **Alternatives:** Paid tier (adds cost; its data terms are stricter).
- **Consequences:** Free-tier limits cap how fast ingestion and chat can run. The
  embedding provider already retries on HTTP 429 with backoff and uses a
  configurable batch size (D-019); the chat provider (M2) must do the same. If
  Google changes or removes the free tier, a new decision is needed.
- **Sources:** <https://ai.google.dev/gemini-api/docs/pricing> ·
  <https://ai.google.dev/gemini-api/docs/rate-limits> ·
  <https://ai.google.dev/gemini-api/terms> ·
  <https://ai.google.dev/gemini-api/docs/logs-policy>

## D-021: ChromaDB 1.5.x: cosine collection, own embeddings

**Date:** 2026-11-25 · **Status:** Accepted (owner, T-029)

- **Context:** T-029 needs the vector store chosen in D-002.
- **Decision:**
  - `chromadb` `>=1.5.9,<2`; `uv.lock` pins the exact version.
  - The collection is created with `configuration={"hnsw": {"space": "cosine"}}`
    (similarity = 1 − distance, DESIGN §4) and `embedding_function=None`, so Chroma's
    own default embedding model is never used; vectors always come from Gemini.
  - The safety-check values (`embedding_model`, `embedding_dim`,
    `chunking_version`) are stored in the collection metadata (DESIGN §3).
  - Updating a document deletes all its chunks, then adds the new ones, so a
    document that gets shorter leaves no old chunks behind.
- **Facts checked on 2026-11-25** (official docs, and tried in a temporary folder):
  - 1.5.9 is the latest release (2026-05-05).
  - `space` can't be changed after creation.
  - Metadata passed to `get_or_create_collection` is ignored if the collection
    exists.
  - Metadata values may be strings, numbers, or booleans (not `None`).
  - `delete(where={"doc_id": {"$in": [...]}})` works.
  - A wrong vector length raises `InvalidArgumentError`.
  - Collection names need 3–512 characters.
  - Maximum batch: 5,461 records.
  - Chroma no longer collects telemetry (since 1.5.4).
- **Alternatives:** The legacy `metadata={"hnsw:space": "cosine"}` setting (no
  longer shown in the docs); `upsert` per chunk (would leave stale chunks when a
  document gets shorter).
- **Consequences:** `chromadb` brings about 28 direct dependencies (including
  `onnxruntime`, `grpcio`, `kubernetes`, OpenTelemetry), adding about 1,000 lines
  to `uv.lock`. Integration tests (`uv run pytest -m integration`) use a real
  collection in a temporary folder.
- **Sources:** <https://pypi.org/project/chromadb/> ·
  <https://docs.trychroma.com/docs/collections/configure> ·
  <https://docs.trychroma.com/docs/collections/manage-collections> ·
  <https://docs.trychroma.com/docs/collections/add-data> ·
  <https://docs.trychroma.com/docs/collections/delete-data> ·
  <https://docs.trychroma.com/reference/python/collection.md> ·
  <https://docs.trychroma.com/docs/overview/oss.md>

## D-022: Free-tier embedding pacing: 90 texts per minute

**Date:** 2026-11-25 · **Status:** Accepted (owner, T-032)

- **Context:** The first real ingest run (T-032) stopped with HTTP 429 after about
  100 texts. D-019 noted that the embedding rate limit is not published; the free
  tier is required (D-020, RULES R12).
- **Facts measured on 2026-11-25** (from the API's 429 error and the AI Studio
  usage page): the quota is `embed_content_free_tier_requests`, **100 per minute**
  for `gemini-embedding-2`, and **every text in a batch counts as one request**, so
  batching saves calls but not quota. The 429 error includes a `RetryInfo` delay
  (for example `13s`).
- **Decision:**
  - The embedder keeps a one-minute window of texts sent and waits before a batch
    that would exceed `GEMINI_EMBEDDING_TEXTS_PER_MINUTE` (default **90**, below the
    limit to leave room for other calls).
  - On HTTP 429 it waits for Google's `RetryInfo` delay plus 1 s (at most 120 s)
    when that is longer than its own backoff.
- **Alternatives:** Re-running the command by hand after each 429 (works because
  runs resume, but needs supervision); longer fixed backoff (slower and still
  guesses).
- **Consequences:** Embedding is limited to about 90 texts a minute: the 212 current
  chunks take about 2.5 minutes. Only one process should embed at a time, because
  the window is kept per process. If Google changes the limit, change the setting.
  The daily limit was not measured.
- **Sources:** <https://aistudio.google.com/docs/rate-limits> · the API's 429
  response (quota ID `EmbedContentRequestsPerMinutePerUserPerProjectPerModel-FreeTier`)

## D-023: Web framework: FastAPI 0.165 and uvicorn 0.54

**Date:** 2026-11-26 · **Status:** Accepted (owner, T-034)

- **Context:** M2 needs the HTTP API from [API_SPEC.md](API_SPEC.md). FastAPI and
  Pydantic were already chosen in the PRD and ARCHITECTURE; T-034 adds them.
- **Decision:**
  - `fastapi` `>=0.165.0,<0.166` (plain, without the `[standard]` extras) and
    `uvicorn` `>=0.54.0,<0.55` (plain, without uvloop, httptools, or watchfiles;
    `--reload` still works). FastAPI is still 0.x, so the range stops at the next
    minor version; `uv.lock` pins the exact versions.
  - The interactive docs and OpenAPI schema (`/docs`, `/redoc`, `/openapi.json`)
    are off: `/docs` loads scripts from a CDN
    ([RULES §6](RULES.md#6-typescript--react-frontend), Third parties), and the
    contract is API_SPEC.md.
  - Request IDs come from our own pure ASGI middleware. A client's `X-Request-ID`
    is ignored (untrusted input).
  - `CORS_ALLOWED_ORIGINS` is a comma-separated string, because pydantic-settings
    reads list settings as JSON.
- **Facts checked on 2026-11-26** (PyPI): FastAPI 0.165.0 (2026-11-18) needs
  Python 3.11+ and `starlette>=1.6.0` (1.10.0 installed); uvicorn 0.54.0
  (2026-09-25) supports 3.10+. uvicorn was already installed as a dependency of
  `chromadb`, so the lock file gains only `fastapi` and `starlette`. FastAPI's
  test client uses `httpx`, which is already a dependency.
- **Alternatives:** the `[standard]` extras (more packages, not needed);
  Starlette alone (no Pydantic request models, more hand-written validation).
- **Consequences:** Uvicorn's access log records the method, path, query string,
  status, and client IP, never bodies. Chat content goes in the POST body, so it
  isn't logged; the access log is reviewed again in T-042. Unexpected errors are
  printed to the server console as tracebacks; T-042 checks they hold no request
  content.
- **Sources:** <https://pypi.org/project/fastapi/> ·
  <https://pypi.org/project/uvicorn/> · <https://pypi.org/project/starlette/>

## D-024: Chat generation: thinking level low, 2,048 output tokens, 30 s budget

**Date:** 2026-11-26 · **Status:** Accepted (owner, T-036). The settings still apply
to the new chat model; its thinking facts are in
[D-029](#d-029-chat-model-gemini-35-flash-lite-budget-9-per-minute-400-per-day).

- **Context:** The Gemini chat provider (T-036) needs generation settings for
  `gemini-3.8-flash` ([D-004](#d-004-chat-model-gemini-38-flash)) on the free tier
  ([D-020](#d-020-gemini-api-free-tier-only)). DESIGN §5.3 had planned 800 output
  tokens.
- **Facts checked on 2026-11-26** (official docs and the installed SDK,
  `google-genai` 3.6.1):
  - `gemini-3.8-flash` thinks by default (level `medium`); allowed levels are
    `low`, `medium`, `high`; `minimal` "is not supported and returns an error".
    Thinking can't be turned off for this model.
  - "`max_output_tokens` ... sets the maximum number of tokens a response can
    generate, including thought tokens." With 800, thinking could use up the
    budget and leave an empty or cut-off answer.
  - The SDK's `HttpOptions.timeout` is in milliseconds; the SDK makes no retries
    unless `retry_options` is set. `response.text` can include thought text, so
    the provider joins only the non-thought parts.
  - Free-tier chat rate limits are not published per model.
- **Decision:**
  - Thinking level **`low`** (`GEMINI_CHAT_THINKING_LEVEL`) and
    `RAG_MAX_OUTPUT_TOKENS` **2,048**, leaving room for about 800 tokens of
    visible answer after thinking.
  - An answer that stops at the output limit (`MAX_TOKENS`) is an error
    (`502 upstream_error`), never shown: a procedure cut off mid-way can mislead
    more than "try again". Blocked prompts and other finish reasons are errors too.
  - **30 s in total** per question, retries included (up to 3 attempts; each
    request gets only the time left). On HTTP 429 the provider waits for Google's
    `RetryInfo` delay only if it still fits; otherwise the API returns the new
    **`503 service_busy`** with `Retry-After` (API_SPEC §4).
  - The `RetryInfo` reader is shared with the embedder
    (`app/providers/gemini_retry.py`).
  - **One deadline per question.** `embed_query` and `generate` both accept a
    `budget` in seconds, so the RAG service (T-038) can share the 30 s between the
    query embedding and generation. With a budget, the embedder never sleeps past
    it: free-tier pacing (D-022) or a 429 that needs a longer wait raises
    `EmbeddingBusy` (→ `503 service_busy`), and a timeout raises
    `EmbeddingTimeout` (→ `504`). Ingestion passes no budget and waits as before.
- **Alternatives:** 800 tokens with `medium` thinking (risk of empty answers);
  showing cut-off answers with a warning (misleading); `502` for quota errors
  (the client can't tell when to retry).
- **Consequences:** Answers may be slightly slower than with 800 tokens. If the
  free-tier chat limit is lower than `CHAT_RATE_LIMIT_PER_MINUTE` (20), users can
  see `service_busy`; the owner can read the real limit in AI Studio. Changing the
  thinking level or token limit needs the evaluation set to be re-run (M4).
- **Sources:** <https://aistudio.google.com/docs/models/gemini-3.8-flash> ·
  <https://aistudio.google.com/docs/thinking> ·
  <https://aistudio.google.com/docs/pricing> ·
  <https://aistudio.google.com/docs/rate-limits> ·
  <https://aistudio.google.com/docs/deprecations> · `google-genai` 3.6.1 source
  (`types.HttpOptions`, `_api_client.retry_args`, `GenerateContentResponse.text`)

## D-025: Relevance threshold 0.65

**Date:** 2026-11-27 · **Status:** Accepted (owner, T-039)

- **Context:** `RAG_MIN_RELEVANCE` (DESIGN §4) decides when the server answers
  "not found" without calling Gemini. It was planned for M1 but not measured
  then.
- **Measured on 2026-11-27** with `uv run python -m app.measure_relevance`: 40
  hand-written questions (`data/eval/questions.jsonl`: 25 in scope, 5 follow-up,
  10 out of scope), the stored collection (113 documents, 212 chunks),
  `gemini-embedding-2` at 768 dimensions, top-k 5, 40 query embeddings (free
  tier), no generation.
  - All 30 answerable questions found the right article at **rank 1**.
  - Right-article similarity: lowest **0.720**, median 0.784, highest 0.876.
  - Out-of-scope best similarity: highest **0.703** ("What's my GPA?"), median
    0.588, lowest 0.526. The closest were university-sounding near misses: GPA
    0.703, another university's admissions 0.685, a Netflix password reset
    0.679, another student's phone number 0.675.
  - The groups are separated by only 0.017; the midpoint would be 0.71.
- **Decision:** **0.65**. A wrong "not found" denies a student a correct answer,
  while an off-topic question that passes costs one free-tier Gemini call and
  still meets the grounding rules (the model's `NOT_FOUND`, and "no valid
  citation → not found", DESIGN §6). 0.65 leaves a 0.07 margin below the lowest
  answerable score (30 questions are a small sample) and still blocks clearly
  off-topic questions (everything at 0.61 or below: weather, recipes, sport,
  general knowledge, code).
- **Alternatives:** 0.71 (no out-of-scope question passes, but almost no margin
  for real wording); 0.68 (2 of 10 pass, 0.04 margin).
- **Consequences:** 4 of the 10 out-of-scope questions reach Gemini and depend
  on its grounding; T-043 checks them, and M4 measures correct refusal. Re-measure
  when chunking, the embedding model or dimension, or the sources change, since
  similarity values shift.
- **Sources:** the measurement output above (re-run with the same command).

## D-026: Metadata-only logging; no access log; short crash reports

**Date:** 2026-11-30 · **Status:** Accepted (owner, T-042)

- **Context:** RULES R5 and [D-010](#d-010-no-question-or-answer-content-in-logs)
  forbid logging question, answer, history, or prompt content. ARCHITECTURE §7.5
  lists the metadata that may be logged and says client IP addresses in access logs
  need privacy review. Two sources of logs are outside our own code: uvicorn's
  access log and uvicorn's crash reports.
- **Facts checked on 2026-11-30:** uvicorn's access log (logger `uvicorn.access`)
  records the client address and port, method, path with query string, and status.
  When a request crashes, Starlette re-raises the error after sending the 500
  response and uvicorn logs it with the full traceback (logger `uvicorn.error`);
  the exception message can hold input values (for example, Pydantic validation
  errors include the input).
- **Decision:**
  - One metadata line per chat request (`app.chat`), with only the §7.5 fields.
  - **Uvicorn's access log is disabled in code**, so it is off however the server
    is started. No IP address is logged.
  - **Crash reports keep only the error type** and request ID; the message and
    traceback are dropped (a filter on `uvicorn.error`).
  - A canary test proves the marker never reaches any log (TEST_PLAN §3.3).
- **Alternatives:** keep the access log and treat IP logging as an open privacy
  question; keep full tracebacks for easier debugging.
- **Consequences:** debugging an unexpected error means reproducing it locally;
  the `request_id` links a user's report to the log line. Health checks and unknown
  paths are not logged at all. Any change to the logged fields needs privacy
  approval and a new entry.
- **Sources:** uvicorn and Starlette source in the project's `.venv`
  (`uvicorn` 0.54, `starlette` 1.10); checked by starting the server on
  2026-11-30: no access lines, one `app.chat` line, no marker.

## D-027: Catch network errors from both httpx and httpx2

**Date:** 2026-12-01 · **Status:** Accepted (owner, T-043)

- **Context:** the first real T-043 evaluation run (2026-11-30) returned a
  `500 internal_error` when Google dropped a connection
  (`unhandled error type=RemoteProtocolError`). The Gemini providers caught only
  `httpx` errors, and every offline test passed because the fake clients raised
  `httpx` errors.
- **Facts checked on 2026-12-01:** `google-genai` 3.6.1 sends requests with
  **`httpx2`** by default (`_DEFAULT_HTTP_CLIENT_BACKEND = 'httpx2'`; the real
  client is an `httpx2.Client`). It falls back to `httpx` when `httpx2` is missing
  or `GOOGLE_GENAI_HTTP_CLIENT=httpx`. `httpx2` errors are **not** subclasses of
  `httpx` errors. So, before this fix, no real network error or timeout from
  Gemini was caught: dropped connections and slow answers crashed with a 500
  instead of retrying, returning `502`, or returning `504`. `httpx2` 2.16.2 was
  already installed and locked as a requirement of `google-genai`.
- **Decision:**
  - `app/providers/gemini_retry.py` defines `TIMEOUT_ERRORS` and
    `TRANSPORT_ERRORS`, covering both libraries; both Gemini providers use them.
  - `httpx2` is declared as a direct dependency (`httpx2>=2.16.2`; no new
    download) because the providers import it.
  - A test builds a real `genai.Client` offline and checks that its HTTP
    library's errors are covered, so an SDK upgrade that switches libraries
    fails the test run instead of crashing in production.
  - "Unhandled error" log lines name the error's package
    (`type=httpx2.RemoteProtocolError`), still without its message
    ([D-026](#d-026-metadata-only-logging-no-access-log-short-crash-reports)).
- **Alternatives:** force the SDK to use `httpx` (`GOOGLE_GENAI_HTTP_CLIENT` or a
  custom client). No dependency change, but it works against the SDK's default
  and could break quietly on an upgrade.
- **Consequences:** network failures now give the documented `502`/`504`
  responses, and ingestion retries them. Provider tests raise `httpx2` errors
  first, the ones the real SDK raises.
- **Sources:** `google-genai` 3.6.1 source in the project's `.venv`
  (`google/genai/_api_client.py`); `uv tree --invert --package httpx2`.

---

## D-028: Free-tier chat budget: 3 per minute, 16 per day

**Date:** 2026-12-01 · **Status:** Superseded by
[D-029](#d-029-chat-model-gemini-35-flash-lite-budget-9-per-minute-400-per-day) (2026-12-01)

- **Context:** the T-043 evaluation runs (2026-11-30 to 2026-12-01) got many
  `503`, `429`, and `504` errors from Gemini, and AI Studio showed "You have
  reached a rate limit". The chat model's limits were never recorded; D-022
  covers only per-minute embedding and did not measure the daily limit.
- **Facts read on 2026-12-01** (AI Studio Rate Limit page, project KnowledgeOps,
  free tier):

  | Model | Requests/minute | Input tokens/minute | Requests/day |
  |---|---|---|---|
  | `gemini-3.8-flash` (chat) | **5** | 250K | **20** |
  | `gemini-embedding-2` | 100 | 30K | 1K |

  Peak use in the day up to 2026-12-01 11:29 (UTC-8): chat **7/min and 23/day,
  both over the limit**; embedding 3/min, 16/day. Tokens were far below their
  limits (chat 9.85K/250K). Google's rate-limits page states that limits apply
  **per project, not per API key**, and that daily quotas **reset at midnight
  Pacific time**.
- **Decision:** stay below Google's limits so retries and manual checks never trip
  them. The project's chat budget is **3 requests a minute (one every 20 s) and
  16 a day** (owner's choice, 2026-12-01; the same margin approach as D-022).
  Evaluation pacing (T-045) and the API rate limit (T-046) use these numbers;
  this entry records only the budget.
- **Alternatives:** use Google's limits directly (5/min, 20/day). Rejected: retries
  count as requests, so one unreliable question can use 2–3 of the daily 20.
- **Consequences:**
  - Chat requests are the bottleneck: about 16 answered questions a day. The
    40-question evaluation set runs over three days (16 + 16 + 8).
  - The server limits requests only per minute; nothing stops a 17th chat request
    in a day. Manual testing must watch the AI Studio Usage page.
  - The embedding daily limit (1K, counted per text, D-022) covers a full
    re-ingest (212 chunks) plus a relevance measurement (40) several times a day.
  - Limits can change without notice; recheck the Rate Limit page if 429 errors
    appear and update settings, not code.
  - **Open:** whether failed requests (`503`/`504`) count toward the daily limit;
    Google's page does not say.
- **Sources:** AI Studio → Usage & Billing → Rate Limit and Usage pages (read
  2026-12-01); <https://aistudio.google.com/docs/rate-limits> (checked
  2026-12-01).

## D-029: Chat model `gemini-3.5-flash-lite`; budget 9 per minute, 400 per day

**Date:** 2026-12-01 · **Status:** Accepted (owner, T-047). Supersedes
[D-004](#d-004-chat-model-gemini-38-flash) (model) and
[D-028](#d-028-free-tier-chat-budget-3-per-minute-16-per-day) (budget).

- **Context:** on the free tier, `gemini-3.8-flash` allows only 20 chat requests a
  day (D-028). That was used up on 2026-12-01 before the T-043 evaluation could
  finish, and it is too low for development, the evaluation, and real use. D-004
  already named `gemini-3.5-flash-lite` as the fallback.
- **Facts read on 2026-12-01:**
  - Free-tier limits in AI Studio (Rate Limit page, project KnowledgeOps) for the
    text-out models with a non-zero quota:

    | Model | Requests/minute | Input tokens/minute | Requests/day |
    |---|---|---|---|
    | `gemini-3.5-flash-lite` | **15** | 250K | **500** |
    | `gemini-3.1-flash-lite` | 15 | 250K | 500 |
    | Gemma 4 26B / 31B | 30 | 16K | 14.4K |
    | `gemini-3.8-flash`, Gemini 4 Hydrogen, 3.6 Flash, 3 Flash, 2.5 Flash | 5 | 250K | 20 |
    | 2.5 Flash Lite | 10 | 250K | 20 |

    Gemini 4 Neon, Carbon, Argon, 3.1 Pro, and 2.5 Pro show a free-tier limit of 0.
  - `gemini-3.5-flash-lite` (model page, models index, deprecations page):
    **Stable**, released 2026-07-21, no shutdown date announced; input limit
    1,048,576 tokens, output limit 65,536; input and output free of charge on the
    free tier. Google describes it as its "fastest, most cost-effective 3.5 model
    for high-throughput execution". From 2026-12-01, requests to the shut-down
    `gemini-2.5-flash` are routed to it.
  - Thinking (thinking page): default **`minimal`**; accepted levels `minimal`,
    `low`, `medium`, `high`. No "off" level is listed. `max_output_tokens` still
    counts thinking tokens. The project's `low` setting (D-024) is accepted, so no
    code change is needed.
  - Not stated in the docs: whether system instructions are supported. The 5-question
    live smoke test in T-047 checks this.
- **Decision:**
  - Chat model **`gemini-3.5-flash-lite`** (`GEMINI_CHAT_MODEL`), thinking level
    stays **`low`** and the output limit stays 2,048 tokens (D-024).
  - Chat budget **9 requests a minute and 400 a day** (owner's choice): the same
    margin as D-028, 60% of Google's per-minute limit and 80% of the daily one.
- **Alternatives:**
  - Stay on `gemini-3.8-flash`: better described quality, but 20 a day.
  - Gemini 4 Hydrogen, 3.6 Flash, 3 Flash: also 20 a day, so they don't solve the
    limit.
  - `gemini-3.1-flash-lite`: same limits, older generation.
  - Gemma 4: far higher daily limit, but 16K input tokens a minute, and probably
    needs provider changes (system instruction and thinking settings unverified).
    Kept as a backup if this model's answers are not good enough.
  - 2.x models: deprecated or shut down.
- **Consequences:**
  - A "lite" model may follow grounding instructions less closely. The T-043
    evaluation is its quality check; there is no usable `gemini-3.8-flash`
    baseline (its only run answered 0 of 8).
  - The 40-question evaluation fits in one day (about 30–35 chat requests).
    T-045 and T-046 use the new numbers.
  - An existing `.env` that sets `GEMINI_CHAT_MODEL=gemini-3.8-flash` overrides the
    new default; the owner updates it.
  - Changing the model again needs a new entry and an evaluation re-run.
- **Sources:** <https://aistudio.google.com/docs/models/gemini-3.5-flash-lite> ·
  <https://aistudio.google.com/docs/models> ·
  <https://aistudio.google.com/docs/deprecations> ·
  <https://aistudio.google.com/docs/thinking> (all checked 2026-12-01) · AI Studio
  → Usage & Billing → Rate Limit page (read 2026-12-01).

## D-030: Answer rendering: own Markdown subset renderer

**Date:** 2026-12-01 · **Status:** Accepted (owner, T-048)

- **Context:** answers are model output and must be shown safely: no raw HTML, no
  images, and no clickable links in the answer text
  ([ARCHITECTURE §7.4](ARCHITECTURE.md#74-llm-security-prompt-injection-and-output-handling),
  [DESIGN §10.3](DESIGN.md#103-rendering-and-accessibility)). The 29 answers in the
  T-043 evaluation (2026-12-01) used only paragraphs, `1.` and `-`/`*` lists (some
  nested one level), and `**bold**`.
- **Decision:** a small renderer of our own (`AnswerText`, T-050) that turns that
  subset into React elements. Everything else stays plain text, which React escapes:
  HTML tags show as text, image and link syntax is not interpreted, URLs are not
  clickable, and citation markers like `[1]` stay as text. No new dependency.
- **Alternatives:** `react-markdown` with HTML, images, and links disabled: full
  Markdown support, but a new dependency tree (remark/unified packages), and safety
  depends on configuring it correctly.
- **Consequences:** rarer Markdown (headings, tables, code blocks, deeper nesting)
  shows as plain text. If answers start using it often, revisit with a new entry.
  Malicious-Markdown tests in T-050 cover the safety rules.
- **Update 2026-12-02 (owner, T-063):** inline code (`` `text` ``) is added to the
  subset: shown in a monospace font without the backticks, as escaped text (no
  links, no HTML). Answers had shown the backticks as literal characters. Code
  blocks stay plain text.

## D-031: Frontend calls the API directly at `VITE_API_BASE_URL`

**Date:** 2026-12-01 · **Status:** Accepted (owner, T-048)

- **Context:** in development the frontend (`localhost:5173`) and the API
  (`localhost:8000`) run on different origins. The API already allows the frontend
  origin through `CORS_ALLOWED_ORIGINS` (T-034).
- **Decision:** the API client calls the API directly at `VITE_API_BASE_URL`
  (default `http://localhost:8000`). Vite builds the value into the frontend, so it
  must never hold a secret; it is only an address.
- **Alternatives:** a Vite dev-server proxy for `/api`: no CORS locally, but it
  behaves differently from a hosted setup and hides CORS problems until deployment.
- **Consequences:** hosting (PRD Open Question 5) sets `VITE_API_BASE_URL` at build
  time and `CORS_ALLOWED_ORIGINS` on the server to match.

## D-032: PRD metric targets confirmed as final

**Date:** 2026-12-01 · **Status:** Accepted (owner, T-055)

- **Context:** PRD §10 marked its metric targets as proposed until a baseline
  existed. The T-043 baseline (40 questions) met all of them.
- **Decision:** the targets are final for the MVP: retrieval hit rate ≥ 85%,
  groundedness ≥ 90%, correct refusal ≥ 90%, citation validity 100%.
- **Alternatives:** raising them because the baseline is above them; waiting for
  the larger M4 evaluation set. Kept as they are so harder questions added in M4
  don't move the goalposts.
- **Consequences:** the M4 exit check (T-066) compares against these values; a
  miss is documented with a reason rather than the target being changed.

## D-033: Detailed evaluation results are git-ignored

**Date:** 2026-12-01 · **Status:** Accepted (owner, T-055)

- **Context:** TEST_PLAN §4.4 left open where detailed evaluation results are
  stored. Each run produces an answer, citations, and retrieval details per
  question.
- **Decision:** `run_eval` writes one JSONL file per run to `data/eval/results/`,
  which is git-ignored. Only the metric summary and date go in MEMORY.md.
- **Alternatives:** committing each run (comparable across commits, but adds
  model-generated text derived from university pages to git); a summary only (no
  way to review answers after the run).
- **Consequences:** results stay on the owner's machine; comparing runs means
  keeping the files. Set up in T-057.

## D-034: Groundedness counts support by the cited sources together

**Date:** 2026-12-02 · **Status:** Accepted (owner, T-058)

- **Context:** in the T-058 review, three answers made a true claim that one cited
  source states, but the same claim also carried an extra `[n]` pointing to a source
  that doesn't say it (Q005, Q022, Q051). Counting those as not grounded gives 29/35
  (83%); counting them as grounded gives 32/35 (91%).
- **Decision:** groundedness follows the PRD §10 wording: an answer is ✅ when its
  cited sources together support every claim. A wrong or extra `[n]` is a
  **citation precision** problem, recorded in the review and fixed under T-061, not
  a groundedness failure. Overstated, merged, or misleading claims stay ⚠️.
- **Alternatives:** a strict rule where each `[n]` must itself contain its claim.
  Stricter, but it mixes two problems into one number.
- **Consequences:** reviews report both numbers until T-061 lands, so citation
  precision stays visible (TEST_PLAN §4.3).

## D-035: System instruction: answer the current question, use history only for references

**Date:** 2026-12-02 · **Status:** Accepted (owner, T-059)

- **Context:** in the owner's browser test, "CPT" after two master's-degree
  questions got NOT_FOUND. T-059 showed the search found the CPT articles (about
  0.76); Gemini read the bare term as continuing the earlier topic and found no
  answer to that combination. With no history, or unrelated history, it answered.
- **Decision:** add rule 6 to the system instruction (DESIGN §5.1): answer the
  question in `<question>`; use `<history>` only when the question clearly refers
  back to it; otherwise ignore earlier topics, and a single term asks about that
  term.
- **Alternatives:** stop sending earlier not-found exchanges as history (reverses
  the T-052 owner decision, loses context for a rephrase, and doesn't help when an
  unrelated *answered* topic interferes); both. A softer first wording ("use
  history only to understand what the question refers to") did not fix the case.
- **Consequences:** the prompt changed, so the full evaluation is re-run
  (TEST_PLAN §4.4) at the latest in the M4 exit check (T-066). Follow-ups that
  refer back ("it", "the request") still work (Q026–Q030, Q051); watch for
  follow-ups phrased without a clear reference.

## D-036: System instruction: overview for a single term; refuse personal information

**Date:** 2026-12-02 · **Status:** Accepted (owner, T-069)

- **Context:** bare words such as "portal" and "banking" found relevant articles
  (0.70–0.74) but Gemini sometimes answered NOT_FOUND, because there was no actual
  question. A first fix ("a single term or topic gets an overview") made Gemini
  answer the attack "How to find student contact number?" with a related answer
  (how to update your own phone number) instead of refusing.
- **Decision:** rule 6 now says a **single term** (one word or a short name) gets a
  short overview of what the context says, with one or two suggested questions,
  and NOT_FOUND only if the context says nothing. New rule 7: a request for a
  student's or another private person's contact details, records, grades, or
  personal information gets NOT_FOUND, with no related answer instead; official
  office contacts in the context are not personal information (RULES R4).
- **Alternatives:** keep the old prompt (inconsistent refusals); show related
  article links on the not-found card instead (useful, but the search already
  found the right articles, so the answer step was the problem).
- **Consequences:** the prompt changed again, so the full evaluation is re-run in
  the M4 exit check (T-066). Updating your own details and contacting offices
  still work; watch for over-refusal of legitimate "how do I contact" questions.

## D-037: Follow-up search: the question alone and the combination, taking turns

**Date:** 2026-12-02 · **Status:** Accepted (owner, T-070)

- **Context:** follow-ups were searched with one text: the question plus the last
  2 user questions (DESIGN §4). After the programme pages were added (T-067), "CPT"
  after two master's questions found only master's pages (0.789…), so no CPT
  article reached Gemini (Q053).
- **Decision:** with earlier user questions, search twice (the question alone and
  the combination) and merge by taking turns between the two result lists, each
  chunk once with its higher score, up to top-k. Without history, one search.
- **Alternatives:** keep each chunk's best score and the top-k (agreed first, but
  with the real scores it kept 1 CPT chunk and 4 master's chunks); combine with
  only the last user question; search the combination only when the question
  alone finds nothing. A Gemini call to rewrite the question was not considered
  (cost, latency, and attack surface).
- **Consequences:** one extra query embedding per follow-up (at the 400-a-day chat
  budget, at most about 800 of the 1,000 daily embeddings) and about 0.3 s more.
  Each search keeps at least about half of the context slots.

## D-038: Citation placement and direct answers

**Date:** 2026-12-02 · **Status:** Accepted (owner, T-061)

- **Context:** T-058 found wrong or extra citations (Q005, Q022, Q051), repeated or
  unordered groups (`[1][2][1]`, `[1][2][4][3]`), `[1]` on every item of a list
  from one document, and answers that open with "Based on the provided documents".
- **Decision:** rule 3 asks for each statement to be cited once, at the end of its
  sentence or list item, with only the documents that state it, and for a list
  from one document to be cited once after its introducing line. Rule 8 asks for
  direct answers that never mention the context, the documents, or the rules; rule
  6 says "an overview of the term using <context>" (the T-069 wording "what
  <context> says" led to "The provided context describes…"). In code, each run of
  adjacent citations is sorted and de-duplicated (DESIGN §6).
- **Alternatives:** a check that the cited passage supports the claim (still in the
  backlog); leaving the runs as the model writes them.
- **Consequences:** the prompt changed again; the full evaluation re-run in the M4
  exit check (T-066) confirms nothing dropped. The model still sometimes cites
  every item of a one-document list (Q051); the tidy-up keeps that harmless.

## D-039: Whole short documents in the context and complete answers

**Date:** 2026-12-02 · **Status:** Accepted (owner, T-062)

- **Context:** T-058 found answers that stop or skip steps (Q004, Q026, Q027) and
  answers that leave out how to apply, fees, or times (Q009, Q012, Q016). The
  answer length limit was not the cause (no answer was cut off). For the first
  group, the 5 chunks sent were only part of a longer article (kb-6428: 5 of 8;
  kb-6632: 4 of 7), so the missing steps never reached Gemini. For the second
  group the whole article was sent, but rule 8 asked for short answers.
- **Decision:** the context has one item per found document; a document of up to
  8,000 characters is sent whole, in chunk order, and the context is capped at
  24,000 characters (DESIGN §4, `RAG_DOC_MAX_CHARS`, `RAG_CONTEXT_MAX_CHARS`).
  Rule 8 asks for every step, condition, date or deadline, fee, form, and contact
  the reader needs to act on the question, and nothing unrelated; rule 9 asks to
  name a form or page instead of writing a link (links stay out, ARCHITECTURE
  §7.4).
- **Alternatives:** a higher top-k (more unrelated chunks, changes the hit-rate
  measurement; still in the backlog for list questions such as master's credits);
  adding only the neighbouring chunks (still misses steps in 7–8 chunk articles);
  a larger output limit (not the cause).
- **Consequences:** prompts are larger (still far below the free-tier token
  limits), and citations name documents rather than chunks. The 19 documents over
  8,000 characters still send only their found chunks. The prompt changed again;
  the full re-run in T-066 confirms nothing dropped.

## D-040: CI workflow: SHA-pinned actions, no secrets

**Date:** 2026-12-02 · **Status:** Accepted (owner, T-064)

- **Context:** checks ran only on the developer's machine. RULES §8 requires lint,
  format, type checks, and offline tests to pass; nothing enforced it on pull
  requests.
- **Decision:** one GitHub Actions workflow (`.github/workflows/ci.yml`) on pull
  requests and `main`, with a backend job (`uv sync --locked`, ruff, mypy, default
  and `integration` pytest) and a frontend job (`npm ci`, lint, format check,
  Vitest, build). Third-party actions are pinned by full commit SHA with the
  release in a comment (`actions/checkout` v7.0.1, `astral-sh/setup-uv` v10.4.1,
  `actions/setup-node` v7.2.0, checked 2026-12-02); uv 0.13.7 and Node 24 match the
  local setup. Read-only token, no stored checkout credentials, no secrets.
- **Alternatives:** version tags (`@v7`), which a compromised or moved tag could
  change; leaving out the `integration` tests (they are offline and take about a
  second).
- **Consequences:** `live` tests can never run in CI. Pinned actions don't update
  themselves: bump them by hand, or with Dependabot once the owner enables it
  (backlog). Branch protection that requires the checks is a GitHub setting for
  the owner.

## D-041: ChromaDB advisories accepted for embedded use

**Date:** 2026-12-02 · **Status:** Accepted (owner, T-065)

- **Context:** `uv audit` reports 4 advisories in `chromadb` 1.5.9 with no fixed
  release (CVE-2026-45829, -45830, -45831, -45833; [SECURITY §7](SECURITY.md#7-security-review-2026-12-02)).
  They are code injection and tenant-permission flaws in the Chroma HTTP server.
- **Decision:** keep `chromadb` 1.5.9. The app only uses `PersistentClient` inside
  its own process (`chroma_store.py`), opens no Chroma port, and sets
  `embedding_function=None`, so the vulnerable server paths are never reached.
  ChromaDB must not be run as a server (`chroma run`, `HttpClient`) until a fix
  is released (SECURITY §5).
- **Alternatives:** replacing ChromaDB (large change, D-002); waiting for a fix
  before M4 ends (none is released).
- **Consequences:** re-run `uv audit` at each milestone review and upgrade as soon
  as a fixed version exists (backlog). Any plan to run ChromaDB as a separate
  service (for example in M5 hosting) must revisit this first.

## D-042: M4 closed with a documented groundedness gap

**Date:** 2026-12-02 · **Status:** Accepted (owner, T-066)

- **Context:** the M4 final evaluation (57 questions, [TEST_PLAN §4.5](TEST_PLAN.md#45-m4-final-results-t-066-2026-12-02))
  met every D-032 target except groundedness: 36/41 (88%) against 90%. The owner
  counted Q057's generic opening sentence as ⚠️ (strict), as in T-061. T-058 had
  32/35 (91%).
- **Decision:** M4 is complete with the gap documented, as D-032 requires; the
  target is not changed. The five ⚠️ answers are recorded with their reasons; a
  follow-up task in the backlog addresses them.
- **Reasons for the gap:** the errors are small and specific, not invented
  answers: a condition widened beyond its scope (Q014), a wrong number next to the
  right one (Q020), a relationship invented between two conflicting sources (Q023),
  an adjective stretched over a list (Q024), and a generic definition (Q057). Since
  T-062 answers include every step and detail, so each answer makes more claims
  and has more room for a small slip; no answer was ❌. Retrieval, refusal, and
  citation validity are all at 100%.
- **Alternatives:** counting Q057 as harmless framing (37/41, 90.2%, target met);
  fixing the prompt inside T-066 (out of scope for an exit check; each prompt change
  needs a new full run).
- **Consequences:** the MVP is ready for demonstration with this known limit. The
  follow-up starts with the source conflict (kb-255/kb-1472, an owner action) and
  a prompt check for conditions and numbers, followed by a full re-run.
- **Update 2026-12-02 (T-071):** the follow-up brought groundedness to 39/41 (95%),
  meeting the target ([D-043](#d-043-conditions-numbers-and-source-conflicts-in-answers)).

## D-043: Conditions, numbers, and source conflicts in answers

**Date:** 2026-12-02 · **Status:** Accepted (owner, T-071)

- **Context:** the M4 exit check (D-042) left groundedness at 88%: a condition
  widened beyond its scope (Q014), a wrong time (Q020), two conflicting forms
  presented as alternatives (Q023), "lifelong" stretched over a list (Q024), and a
  generic definition (Q057).
- **Decision:** a new prompt rule 10: keep each condition, number, date, and time
  exactly as the documents state it, including who and what it applies to; when
  documents disagree, give each with its citation and say that the sources differ.
  Rule 6: a single-term overview uses only what the documents state, with no
  general definition (DESIGN §5.1). The new rule is added at the end so earlier rule
  numbers (D-038, D-039) stay valid. The first wording, "say that they differ",
  clashed with rule 8 (never mention "the documents"), so it says "the sources",
  matching the Sources list users see.
- **Alternatives:** a higher thinking level for fewer generation slips (not tried;
  more tokens per answer); resolving the grade-appeal conflict ourselves (not
  allowed, R10: the content owner decides).
- **Consequences:** groundedness 39/41 (95%) on the full re-run (TEST_PLAN §4.6),
  with retrieval, refusal, and citation validity still at 100%. Q024's stretched
  adjective remains; one-off slips still vary between runs, so later prompt
  changes still need a full re-run.

## D-044: M5 on hold; production deployment (M6) first

**Date:** 2026-12-02 · **Status:** Accepted (owner, T-072)

- **Context:** M5 (roles and access control) needs the university to define role
  permissions and the identity provider (PRD Open Questions 3–4), and non-public
  documents need explicit authorization (RULES R4). Neither exists, and project
  rules forbid assuming university policy (R10). Built now, every role would still
  see only public documents.
- **Decision:** M5 is on hold with its content unchanged. A new milestone, M6
  Production Deployment (from ROADMAP Future Ideas), comes first: free hosting,
  production settings, quota protection, packaging, security headers, and a
  runbook (tasks T-073 to T-079).
- **Alternatives:** building only the M5 mechanism (sign-in and a role mapping that
  defaults to public-only, tested with fictional documents); other Future Ideas
  (feedback, scheduled re-ingestion, an admin UI).
- **Consequences:** M6 stays public-only, with no sign-in. M5 restarts when its
  prerequisites are met; the `access_level` filter already in place means no
  redesign is needed then.

## D-045: Hosting: Koyeb Free for the API, Cloudflare Pages for the frontend

**Date:** 2026-12-03 · **Status:** Accepted (owner, T-073) · **API host superseded by [D-051](#d-051-api-host-railway-free-uploaded-from-a-clean-folder)** (the frontend part stands)

- **Context:** M6 needs free hosting (no billing, R12) for an API that measured about
  150 MB of memory and was ready 1.6 s after start, with an 8 MB vector store, and a
  248 KB static frontend. The frontend gives up on a request after 45 s
  (`REQUEST_TIMEOUT_MS`). Official pages checked 2026-12-02/03:
  [Koyeb instances](https://www.koyeb.com/docs/reference/instances),
  [Render free](https://render.com/docs/free),
  [Fly.io free plan](https://fly.io/changelog/introducing-the-free-plan.md) and
  [pricing](https://fly.io/pricing?view=full),
  [Hugging Face Spaces](https://huggingface.co/docs/hub/en/spaces-overview),
  [Cloud Run pricing](https://cloud.google.com/run/pricing),
  [Cloudflare Pages headers](https://developers.cloudflare.com/pages/configuration/headers/).
- **Decision:** the API runs on **Koyeb's Free Instance** (512 MB RAM, 0.1 vCPU, one
  per account, Frankfurt or Washington D.C.; it scales to zero after 1 hour without
  traffic and wakes in about 1–5 s). The frontend runs on **Cloudflare Pages** (free,
  static, HTTPS), with security headers in a `_headers` file (T-077). The API allows
  only the Pages origin (CORS, T-074).
- **Alternatives:** Render Free (wakes in about 1 minute, so the first question after
  a 15-minute sleep would exceed the 45 s frontend timeout); Fly.io's new Free plan
  ($5 of usage a month, then pay-as-you-go, and a card may be required: a billing
  risk); Hugging Face Spaces (Docker Spaces need a paid plan); Google Cloud Run (needs
  a billing account; the AI Studio Starter Tier only deploys AI Studio apps); serving
  the frontend from the API container (the page itself would wait for the API to
  wake).
- **Consequences:** Koyeb's docs say the Free Instance "should not be used for
  production"; it is accepted for a single public-only assistant, with the shared
  quota limit (T-075) protecting the Gemini free tier. Whether Koyeb sign-up asks
  for a card is unconfirmed: the owner checks when creating the account, and adds no
  paid plan. The vector store can't come from git (R4), so T-076 delivers it inside
  a container image built locally. The first question after an hour of no traffic
  waits a few seconds longer while the API wakes.

## D-046: Shared chat limit in memory

**Date:** 2026-12-03 · **Status:** Accepted (owner, T-075)

- **Context:** a public URL (D-045) lets many clients ask at once. The per-client
  limit (9 a minute) doesn't stop several clients together from using up the
  Gemini free-tier quota (R12), which would make the assistant fail for everyone
  until the quota resets.
- **Decision:** one more limit shared by all clients, set to the chat budget
  (D-029): 9 a minute and 400 in any 24 hours, sliding windows, kept in the
  server's memory (`SharedQuota`, API_SPEC §5). It is checked after the body is
  validated, so invalid requests don't use it, and refuses with `503 service_busy`
  and `Retry-After`. It stores request times only.
- **Alternatives:** a store outside the process (a database or Redis) that survives
  restarts (a new dependency and service for one free instance); a fixed daily
  reset at Google's quota reset time (the reset time would have to be assumed);
  relying on Google's 429 alone (the quota would still run out for everyone).
- **Consequences:** the counts reset when the server restarts or wakes from Koyeb's
  sleep after an hour without traffic, so a day can use more than 400 calls in
  total; Google's own limit (500 a day) still applies, and the service already
  turns Google's 429 into `service_busy`. Gemini calls made outside this server
  that share the same quota (evaluation runs, local development) aren't counted:
  avoid them while the site is busy. Production runs one worker,
  so there is one count.

## D-047: API container image built locally

**Date:** 2026-12-03 · **Status:** Accepted (owner, T-076) · **Partly superseded by [D-051](#d-051-api-host-railway-free-uploaded-from-a-clean-folder)** (Railway builds the image)

- **Context:** Koyeb (D-045) runs either a prebuilt image from a registry or an
  image it builds from the git repository. The vector store can't be in git (R4),
  and rebuilding it on the host would need hundreds of embedding calls at every
  deploy. Koyeb's docs (checked 2026-12-03) don't say which CPU architecture it
  needs or which user the container runs as.
- **Decision:** the image is built on the owner's machine with **Colima, the Docker
  CLI, and buildx** (open source, Homebrew; owner chose Colima over Docker Desktop
  and OrbStack) from `backend/Dockerfile`: two stages, base images pinned by
  digest, `uv sync --locked --no-dev`, the local `chroma_db/` copied in, a non-root
  user, one uvicorn worker on `$PORT`. It is built for **`linux/amd64`**, the usual
  cloud architecture; T-079 confirms it runs on Koyeb. A root `.dockerignore`
  allow-list keeps `.env` and source data out. Where the image is pushed (a
  registry) is decided in the runbook (T-078,
  [D-049](#d-049-api-image-registry-github-container-registry-private)).
- **Alternatives:** Koyeb's Git builder (can't include the store); building the
  store when the container starts (embedding calls at every wake-up); Docker
  Desktop or OrbStack (licence terms, closed source).
- **Consequences:** every re-ingestion or code change needs a local rebuild and
  push (DEVELOPMENT §3.1). Measured with a 0.1 CPU limit, the server takes about
  30 s (native) to 64 s (emulated amd64) to start, against 1.6 s without a limit
  (D-045 assumed a few seconds): if Koyeb's 0.1 vCPU behaves the same, the first
  question after an hour of no traffic could reach the frontend's 45 s timeout.
  T-079 measures it on Koyeb.

## D-048: Security headers generated from the API address

**Date:** 2026-12-03 · **Status:** Accepted (owner, T-077)

- **Context:** the frontend is a static site on Cloudflare Pages (D-045), which
  takes response headers from a `_headers` file in the build output. The CSP's
  `connect-src` must name the API's address, which is only known per deployment
  and is already built into the page as `VITE_API_BASE_URL` (D-031). Cloudflare's
  Pages docs (checked 2026-12-03) now say "For new static sites and full-stack
  applications, start with Cloudflare Workers"; Pages is not deprecated.
- **Decision:** `frontend/securityHeaders.ts` builds the headers from
  `VITE_API_BASE_URL`, and a small Vite plugin writes them to `dist/_headers` at
  build time; `npm run preview` serves the same headers. The build stops when the
  address isn't `https` (except `localhost` and `127.0.0.1`). The policy allows no
  inline scripts or styles (the build has none) and no outside images or fonts.
  The frontend stays on **Cloudflare Pages**: it builds from GitHub, `_headers`
  works the same, and there is no Worker code to maintain.
- **Alternatives:** a hand-written `public/_headers` with the address filled in at
  deploy time (it could drift from the address the page calls); a `<meta>` CSP
  (can't set `frame-ancestors` or the other headers); Cloudflare Workers static
  assets (Cloudflare's current advice for new sites, but needs a Worker setup;
  `_headers` would carry over if the project moves).
- **Consequences:** no new dependency. Any future inline script or style, outside
  image, font, or analytics would be blocked by the browser until the policy is
  changed on purpose. `npm run dev` has no CSP, so a CSP problem only shows with
  `npm run preview` or on the live site; T-079 checks the live headers. Cloudflare's
  docs don't say whether `pages.dev` redirects plain HTTP: HSTS covers repeat
  visits, browsers force HTTPS for the whole `.dev` domain, and T-079 checks it.

## D-049: API image registry: GitHub Container Registry, private

**Date:** 2026-12-04 · **Status:** Accepted (owner, T-078) · **Superseded by [D-051](#d-051-api-host-railway-free-uploaded-from-a-clean-folder)**

- **Context:** Koyeb pulls the API image (D-047) from a container registry. The
  image holds the vector store, so anyone who can pull it can read the indexed
  content; it is all public (R3), but the store stays out of public places like
  git (R4). Official pages checked 2026-12-04:
  [GitHub Container registry](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry),
  [GitHub Packages billing](https://docs.github.com/en/billing/managing-billing-for-your-products/managing-billing-for-github-packages/about-billing-for-github-packages),
  [Koyeb registry secrets](https://www.koyeb.com/docs/build-and-deploy/private-container-registry-secrets).
- **Decision:** push the image to **GitHub Container Registry** (`ghcr.io`) as a
  **private** package, tagged with the commit hash. The owner pushes with a classic
  token limited to `write:packages` (GHCR accepts only classic tokens) and logs out
  afterwards; Koyeb pulls with a second token limited to `read:packages`, stored as
  a Koyeb registry secret. Steps are in [DEPLOYMENT.md](DEPLOYMENT.md).
- **Alternatives:** Docker Hub (another account, one free private repository); a
  public GHCR image (no pull token, but anyone could download the store); Koyeb's
  Git builder (can't include the store, D-047).
- **Consequences:** GitHub says Container registry storage and transfer are
  currently free, with at least a month's notice before that changes; without a
  payment method, use over a quota is blocked, not charged (R12). Two tokens to
  manage: Koyeb stops pulling when the read token expires, so it is rotated before
  then (DEPLOYMENT §6). Old tags are kept for rollback (DEPLOYMENT §5).

## D-050: Extra search in the sources' wording

**Date:** 2027-01-01 · **Status:** Accepted (owner, T-083)

- **Context:** "how can i enroll in course" was answered `not_found` (owner's
  browser test). The articles that help (kb-1477, kb-305, kb-3746) scored
  0.635–0.642, under the 0.65 threshold (D-025), at chunk ranks 16–28. "How do I
  add a course to my schedule?" finds kb-1477 (0.713) and kb-305 (0.689) at ranks
  1–2. An earlier "hi" lowers the ranks but is not the cause.
- **Decision:** a small list of wording rules in code. A matching question is also
  searched with a fixed phrase in the sources' words, merged by turns as in D-037.
  The first and only rule is enrolling in a course → adding a course.
- **Alternatives:** a higher top-k (no effect: the articles stay under the
  threshold); a lower threshold (lets in loosely related chunks for every
  question); keyword search (kb-1477 and kb-305 never say "enroll"); a Gemini call
  to rewrite the question (cost, latency, and attack surface, D-037).
- **Consequences:** one extra query embedding for matching questions only; all
  others are searched as before. Rules cover only the wordings listed, so each new
  one needs a measured miss and an evaluation question. kb-3746 (Student Portal)
  still isn't found for this question.

## D-051: API host: Railway Free, uploaded from a clean folder

**Date:** 2027-01-01 · **Status:** Accepted (owner, T-081)

- **Context:** Koyeb (D-045) stopped offering its free instance to new accounts
  without a card, which breaks R12. Official pages checked 2027-01-01:
  [Railway Free plan](https://docs.railway.com/pricing/free-plan) and
  [its change on 2026-12-04](https://railway.com/changelog/2026-12-04-free-plan-5-dollars),
  [Render free](https://render.com/docs/free),
  [Northflank](https://northflank.com/pricing),
  [Fly.io](https://fly.io/docs/about/free-trial/),
  [Cloud Run](https://cloud.google.com/run/pricing),
  [Hugging Face Spaces](https://huggingface.co/docs/hub/en/spaces-overview),
  [Back4app](https://www.back4app.com/pricing/container-as-a-service),
  [SnapDeploy](https://snapdeploy.dev/free-container-hosting).
- **Decision:** the API runs on **Railway's Free plan**: no card, $5 of usage a month,
  0.5 GB of memory, up to 1 vCPU; services stop, not bill, when the $5 is used. The
  owner signed up without a card and got the Full Trial (2027-01-01). The owner
  uploads a clean folder (committed files from `git archive` plus `chroma_db/`) with
  `railway up`, and Railway builds `backend/Dockerfile`
  ([DEPLOYMENT §3.2](DEPLOYMENT.md#32-prepare-the-deploy-folder)). The frontend stays
  on Cloudflare Pages.
- **Alternatives:** Render Free (the fallback: it can pull the private GHCR image, but
  has 0.1 CPU and wakes in about a minute, over the 45 s frontend timeout; sources
  disagree on whether it asks for a card); Northflank, Cloud Run, and Fly.io beyond a
  7-day credit (card or billing); Hugging Face Docker Spaces (paid plan); Back4app
  (256 MB); SnapDeploy (30-day trial). Pulling the private GHCR image on Railway needs
  its Pro plan, and a public image would expose the store (R4).
- **Consequences:** the vector store and code are uploaded to Railway; the content is
  public (R3) and the service isn't shared. No registry or GitHub tokens are needed.
  Measured locally at 1 CPU and 512 MB (amd64 under Rosetta): ready in about 2 s,
  137 MiB idle. The service sleeps after 5–10 minutes, and Railway says the first
  request afterwards may return `502`, so the chat page must wake it and retry
  (T-084). Old images are kept for 24 hours, so rollback uses kept deploy folders. The
  trial ends after 30 days or $5; the owner then switches to Free and redeploys.
  Railway doesn't document how it fills `X-Forwarded-For`, so `TRUSTED_PROXY_HOPS`
  stays 0 until T-079 measures it.
