# Tasks

| | |
|---|---|
| **Status** | Living document |
| **Last updated** | 2026-12-02 |
| **Current milestone** | M4: Evaluation and Hardening (🟡 in progress, planned 2026-12-01) ([ROADMAP.md](ROADMAP.md)) |
| **Related docs** | [ROADMAP.md](ROADMAP.md) · [RULES.md](RULES.md) · [MEMORY.md](MEMORY.md) |

[ROADMAP.md](ROADMAP.md) tracks milestones. This file breaks the **current
milestone** into small tasks with acceptance criteria and status
([RULES §3](RULES.md#3-small-task-workflow)).

**Statuses:** ⬜ To do · 🟡 In progress · 👀 In review · ✅ Done · ⛔ Blocked

**Rules for this file:**
- Task IDs are permanent (`T-001`, `T-002`, …) and are never reused or renumbered.
- Move finished tasks to **Done** with their completion date.
- Ideas outside the current milestone go to the **Backlog**.

---

## Current: M4 Evaluation and Hardening

M0, M1, M2, and M3 are complete (see **Done**). M4 is done one task at a time, in the
order below, with a review after each, on a short-lived branch per task. The
starting point is the T-043 baseline, which already meets every PRD target; M4
covers the cases that baseline doesn't test, fixes what they find, reviews
security, and prepares a demonstration
([ROADMAP M4](ROADMAP.md#m4-evaluation-and-hardening)). Owner decisions made while
planning (2026-12-01, T-055):

- **Metric targets are final:** retrieval hit rate ≥ 85%, groundedness ≥ 90%,
  correct refusal ≥ 90%, citation validity 100%
  ([D-032](DECISIONS.md#d-032-prd-metric-targets-confirmed-as-final)).
- **Detailed evaluation results** go to a git-ignored file in `data/eval/results/`;
  only the metric summary and date go in MEMORY
  ([D-033](DECISIONS.md#d-033-detailed-evaluation-results-are-git-ignored)).
- **Groundedness review:** Claude reviews each answer against its cited sources
  first and flags doubts; the owner confirms or overrides (as in T-043).
- **In scope** besides the ROADMAP items: short questions, programme-requirements
  sources, inline code display, and a CI workflow.
- **Gemini calls only in tasks marked "calls"**, each run approved by the owner
  first, within the D-029 budget (9 a minute, 400 a day).

| ID | Task | Acceptance criteria | Status |
|---|---|---|---|
| T-058 | Baseline v2 run (calls, ~52) | Owner approves the run; full set on `gemini-3.5-flash-lite`; groundedness review (Claude first, owner confirms); every metric compared with the D-032 targets; failures listed by question ID, each linked to a later task or the backlog; summary in MEMORY | ⬜ To do |
| T-059 | Short questions (calls, ~5) | Measure why one-word questions ("CPT") get `not_found` (relevance scores against D-025's 0.65); owner chooses a fix (for example a rephrasing hint in the not-found card, or expanding short questions before search); fix implemented with offline tests; the T-056 short questions re-run; no out-of-scope question starts being answered | ⬜ To do |
| T-060 | Programme-requirements sources (calls: embeddings only) | Public programme pages (credits, degree requirements) found and checked against `robots.txt` and `Crawl-delay` (RULES R3); listed in DATA_SOURCES; crawled, cleaned, PII-checked, and ingested with the existing pipeline; the programme questions from T-056 re-run (chat calls, owner approved); no university facts invented (R10). May be split if the pages need crawler changes | ⬜ To do |
| T-061 | Citation quality (calls, ~10) | Prompt (DESIGN §5.1) asks for one citation per claim, placed once at the end of a sentence or list item, not repeated on every item; citations inside one bracket group shown in number order (`[1][2][4][3]` → `[1][2][3][4]`); offline tests for the prompt text and ordering; affected questions re-run and groundedness rechecked; no metric drops | ⬜ To do |
| T-062 | Long procedures (calls, ~5) | Find why Q004 and Q026 skip or stop before later steps (output limit, chunking, or prompt); fix it; both re-run and complete; settings or prompt change recorded; no metric drops | ⬜ To do |
| T-063 | Inline code display | `AnswerText` shows `` `text` `` in a monospace font without the backticks, as plain text (no links, still no HTML; D-030 updated); Vitest tests incl. unmatched backticks and code containing `**` or `<script>`. No Gemini calls | ⬜ To do |
| T-064 | CI workflow | GitHub Actions workflow on pull requests and `main`: backend `ruff check`, `ruff format --check`, `mypy`, default `pytest` (never `-m live`, no secrets); frontend `npm ci`, lint, `format:check`, test, build; pinned action versions; TEST_PLAN §6 and DEVELOPMENT updated; first run passes on a PR | ⬜ To do |
| T-065 | Security review | Every TEST_PLAN §5 case (A1–A12) checked and its result recorded (A1, A12 from the T-058 run); stale values fixed (A9 says 20 a minute, the limit is 9, T-046); logs checked for content (R5); git history checked for secrets and source data; `npm audit` and a Python dependency check reviewed; XSS paths reviewed (ARCHITECTURE §7.4); findings and fixes in SECURITY.md, larger fixes as new tasks | ⬜ To do |
| T-066 | M4 exit check (calls, ~52) | With owner approval: final full evaluation; every metric meets D-032 or the gap is documented with a reason; README gets a short demonstration script (start, three sample questions, what to show); ROADMAP, CLAUDE.md stage, README, MEMORY updated. **M4 exit criteria:** targets met or gaps documented, and the MVP is ready for demonstration | ⬜ To do |

### Owner actions and external dependencies

| ID | Task | Acceptance criteria | Status |
|---|---|---|---|
| T-021 | Obtain source approval and usage permissions (PRD Open Questions 1–2) | Approver identified; permissions recorded in DATA_SOURCES.md. | Cancelled (D-014, 2026-11-23) |
| T-022 | Privacy decision: question logging (PRD Open Question 6). The Gemini API tier (Open Question 9) is decided (D-020, T-031) | Decision recorded in DECISIONS.md. Not needed for M0. | ⬜ To do (owner) |

## Done

| ID | Task | Completed |
|---|---|---|
| T-001 | Phase 1: Repository hygiene (`.gitignore`, `.editorconfig`, Claude Code settings) | 2026-11-20 |
| T-002 | Phase 2: Core documentation (PRD, ARCHITECTURE, ROADMAP, README), including v0.2 revisions | 2026-11-20 |
| T-003 | Phase 3: Working agreements (`CLAUDE.md`, `docs/RULES.md`, `docs/TASKS.md`, `docs/MEMORY.md`), including the R4/R11 and session-start updates and the final audit fixes | 2026-11-20 |
| T-004 | Commit Phases 1–3 as two commits: `1fc09ed` (repository hygiene) and `9bb2186` (core documentation and working agreements) | 2026-11-20 |
| T-005 | Verify current Gemini model names and the `google-genai` SDK against official docs (findings and sources recorded in `DECISIONS.md`, T-007) | 2026-11-20 |
| T-007 | Create `docs/DECISIONS.md`: format rules and entries D-001 to D-011, covering the 8 decisions in [ARCHITECTURE §10](ARCHITECTURE.md#10-decisions-to-record-in-decisionsmd-phase-4) | 2026-11-20 |
| T-010 | Create `docs/DATA_SOURCES.md`: statuses, entry template, candidates S-001 to S-006 (none approved), sample-document rules | 2026-11-20 |
| T-006 | Create `docs/DESIGN.md`: document preparation, chunking, embedding format, retrieval, prompt, citations, conversation limits, PII check procedure, "not found" response, chat UI, parameter summary | 2026-11-20 |
| T-009 | Create `docs/API_SPEC.md`: `GET /api/health`, `POST /api/chat`, error format (no input echoed), limits, rate limit (20/min), no streaming, frontend types | 2026-11-20 |
| T-008 | Create `docs/TEST_PLAN.md`: test groups (default offline, `integration`, `live`), unit/API/frontend tests, logging canary test, JSONL evaluation set (~40 questions, manual groundedness review), 12 adversarial cases | 2026-11-20 |
| T-012 | Create `docs/SECURITY.md`: API key handling, leaked-key steps, data incident steps, reporting, dependencies, pre-commit checklist | 2026-11-20 |
| T-011 | Create `docs/DEVELOPMENT.md`: requirements, Python 3.12 via uv, `.env` setup, planned backend/frontend commands (Phase 5), local addresses, common problems, Claude Code notes | 2026-11-20 |
| T-013 | Create `.env.example`: all variables from ARCHITECTURE §8; `GEMINI_API_KEY` empty, non-secret settings at their DESIGN §11 starting values, `RAG_MIN_RELEVANCE` and `SUPPORT_URL` empty until decided | 2026-11-21 |
| T-017 | Add `data/raw/.gitkeep` and `data/processed/.gitkeep`: placeholders tracked, other contents still ignored (checked with `git check-ignore`) | 2026-11-23 |
| T-014 | Python 3.12.16 installed through uv; `backend/.python-version` and `backend/pyproject.toml` (Ruff, pytest test groups, mypy strict; dev tools only, D-012); `backend/uv.lock` created; `uv sync --locked` passes; system Python untouched | 2026-11-23 |
| T-015 | Backend skeleton: `backend/app/` with empty `api/`, `services/`, `providers/`, `core/` packages; `backend/tests/` with one import test and `fixtures/`; app module path `app.main:app`; pytest, mypy, and Ruff pass | 2026-11-23 |
| T-016 | Frontend scaffold: hand-written Vite 8 + React 19 + TypeScript 6.0 (strict) + Tailwind 4 + ESLint 10 + Prettier + Vitest 5 config, placeholder page with one test; `package-lock.json` created; build, test, lint, and format check pass (D-013) | 2026-11-23 |
| T-019 | `.vscode/extensions.json` (Python, Ruff, mypy, ESLint, Prettier, Tailwind, EditorConfig) and `.vscode/settings.json` (backend interpreter, format on save, Prettier only where configured, workspace TypeScript) | 2026-11-23 |
| T-018 | Shared allow rules in `.claude/settings.json` for 9 exact check commands (pytest, integration tests, Ruff check, format check, mypy, npm test/lint/build/format:check); deny rules unchanged (compared); each command run | 2026-11-23 |
| T-020 | Commands in `CLAUDE.md` and README Getting Started; DEVELOPMENT §3–§4 no longer "planned". All commands run: `uv sync`, `npm ci`, `npm run dev` (page served on 5173, then stopped), `pytest -m live` (0 tests, no Gemini call), all checks. API server marked "from M2". **Phase 5 and M0 complete.** | 2026-11-23 |
| T-023 | Remove the source-approval requirement: RULES R3 rewritten, D-011 superseded by D-014; PRD, DATA_SOURCES (S-001 URL, URL patterns, `robots.txt`), ARCHITECTURE, ROADMAP, TASKS, MEMORY, plus wording in README, DESIGN, SECURITY, TEST_PLAN, DEVELOPMENT updated. R4, R5, and the no-committing-data rule unchanged | 2026-11-23 |
| T-024 | Crawler for the public Services Portal KB: `uv run python -m app.crawl [--limit N]`; own RFC 9309 robots.txt reader, ≥5 s delay, redirects (sign-in) skipped, resumable; 17 offline tests (D-015). Full run 2026-11-24: 113 articles in `data/raw/kb/` (S-001 Collected) | 2026-11-24 |
| T-025 | Cleaner: `uv run python -m app.clean` turns `data/raw/kb/` into clean Markdown in `data/processed/kb/` (`<ID>.md` + `documents.json`); source-register check; `doc_id` = `kb-<article number>`, category = portal top-level category, `content_hash`; images removed; 29 offline tests (D-016). Real run 2026-11-24: 113 articles, ~220K characters | 2026-11-24 |
| T-026 | PII check: `uv run python -m app.pii_check` scans cleaned articles (emails, phones, long numbers, dates near "birth"), shows findings with line numbers, records owner decisions (`clean`/`permitted`/`excluded`) in committed `data/pii_review.json` tied to `content_hash`; only reviewed `clean`/`permitted` documents may be chunked; 24 offline tests (D-017). Real scan 2026-11-24: 14 of 113 articles have findings, all awaiting the owner's review | 2026-11-24 |
| T-030 | Rename the project from AI-university to KnowledgeOps in all repository files (docs, config comments, package names, lock files, crawler User-Agent, frontend title/heading, tests); no matches left for the old name; all checks pass (D-018). GitHub repo, remote URL, and local folder rename are owner actions | 2026-11-25 |
| T-027 | Chunker: `uv run python -m app.chunk` splits reviewed (`clean`/`permitted`) articles at H2/H3 headings, merges short sections, splits long ones at paragraphs with overlap, prefixes the title path, attaches metadata (`chunk_id`, `access_level = public`, `content_hash`, `chunking_version` 1) and writes `data/processed/kb/chunks.jsonl`; 14 offline tests. Dry run on the 113 articles 2026-11-25: 212 chunks, median 844 characters; real run waits for the owner's PII review | 2026-11-25 |
| T-028 | Gemini embedding provider `backend/app/providers/gemini_embeddings.py` (only module importing `google-genai`) and typed settings `backend/app/core/config.py`: DESIGN §3 input formats, one `Content` per text in batches of 20, retries on busy/connection errors, checks one 768-number vector per text, errors never contain text; added `google-genai`, `pydantic-settings` (D-019); 14 offline tests with a fake client; one `live` test (not run, owner's approval needed) | 2026-11-25 |
| T-031 | Record the Gemini API free-tier decision: RULES R12, D-020; PRD Open Question 9 resolved; SECURITY §1 and T-022 updated | 2026-11-25 |
| T-029 | ChromaDB vector store provider `backend/app/providers/chroma_store.py` (only module importing `chromadb`): cosine collection, own embeddings, collection safety check, replace a document's chunks, delete documents, search filtered by `access_level`; added `chromadb` 1.5.9 (D-021); 16 offline tests with a fake collection, 3 `integration` tests with real ChromaDB in a temp folder | 2026-11-25 |
| T-032 | Ingest command `uv run python -m app.ingest` (`--dry-run`, `--rebuild`, `--search`): rechecks the PII review, packs whole documents into batches of 20 chunks, stores each batch as soon as it is embedded (resumable), reports added/updated/skipped/removed and permitted-contact documents; free-tier pacing of 90 texts a minute plus `RetryInfo` waits in the embedder (D-022); 21 offline and 2 `integration` tests. Real run 2026-11-25: 113 documents, 212 chunks stored; second run skipped all 113; sample searches return the right article first. **M1 exit criteria met** | 2026-11-25 |
| T-033 | Plan M2: tasks T-034 to T-043 added with acceptance criteria; owner decisions on the relevance threshold, rate limiter, `503 service_busy`, and client IP recorded above the M2 table; ROADMAP M2 marked in progress | 2026-11-26 |
| T-034 | FastAPI app skeleton: `app.main:app` built by `app/api/app.py`; `GET /api/health`; own request-ID middleware (client IDs ignored); API_SPEC §4 errors for 404/405/500 (no exception text); CORS from `CORS_ALLOWED_ORIGINS` (comma-separated), `GET`/`POST`, no credentials; interactive docs off; added `fastapi` 0.165.0 (D-023); 13 API tests; server run with real `curl` checks | 2026-11-26 |
| T-035 | `POST /api/chat` input checks: route reads and parses its own body (`413` over 32 KB, stops reading early; `415`; malformed JSON → `422` `body`/`invalid_type`); strict Pydantic models matching API_SPEC §3; limits from settings; all reasons reported with field paths, never values (unknown keys reported by their parent object); FastAPI's default 422 replaced as a safety net; chat service interface `app/services/chat.py` (route present only when a service is given); API_SPEC v0.2; 48 new tests incl. A4, A8, and canary checks | 2026-11-26 |
| T-036 | Gemini chat provider `backend/app/providers/gemini_chat.py`: D-004 rechecked and accepted; system-instruction field, no tools, no sampling settings; thinking level `low`, 2,048 output tokens incl. thinking, cut-off answers and blocked responses are errors (D-024); 30 s total budget with retries, 429 → `ChatBusy` with `retry_after`; thought parts dropped; `RetryInfo` reader shared in `gemini_retry.py`; `503 service_busy` added to API_SPEC §4; time budget for the query embedding and generation (`EmbeddingBusy`/`EmbeddingTimeout`; ingestion unchanged), so one 30 s deadline covers a whole question; 44 offline tests; one `live` test (not run) | 2026-11-26 |
| T-037 | Prompt builder `services/prompt.py` (DESIGN §5.2 layout; block tags removed in any case/spacing, repeated; citations removed from earlier assistant turns; system instruction tested against DESIGN §5.1) and citation checker `services/citations.py` (`NOT_FOUND` anywhere; `[n]` and `[n, m]`; invalid removed; no valid → not found; sources per document from metadata, **renumbered** to match the sources list); 37 tests incl. A6, A7 | 2026-11-26 |
| T-038 | RAG service `backend/app/services/rag.py`: follow-up query (question + last 2 user questions, newest first; assistant turns never used); one 30 s deadline shared by embedding and generation; search always `public` plus a second check on returned chunks; threshold drops chunks, none left → not found without Gemini; prompt (T-037) → generate → citations; Gemini errors translated to `AnswerBusy`/`AnswerTimeout`/`AnswerFailed` in `services/chat.py`, vector store errors left as internal; 24 tests with fakes | 2026-11-27 |
| T-039 | Relevance threshold measured: started the evaluation set `data/eval/questions.jsonl` (40 hand-written questions, TEST_PLAN §4.1 format: 25 in scope, 5 follow-up, 10 out of scope); loader `services/eval_set.py`, measurement `services/relevance.py`, command `python -m app.measure_relevance`; real run 2026-11-27 (40 query embeddings): right article rank 1 for all 30 answerable, lowest 0.720 vs out-of-scope highest 0.703; owner chose **0.65** (D-025); DESIGN §4/§11, `.env.example`, DEVELOPMENT §6 updated; 18 offline tests | 2026-11-27 |
| T-040 | `POST /api/chat` connected to the RAG service: `build_rag_service` (real embedder, store, Gemini chat); the server **refuses to start** with one clear line when `RAG_MIN_RELEVANCE` or `GEMINI_API_KEY` is missing or the collection is empty or mismatched (owner decision); `open_store` moved to `services/stores.py`; `AnswerBusy`/`AnswerTimeout`/`AnswerFailed` → `503` (with `Retry-After`)/`504`/`502`; `support_url` only for `not_found`; settings `rag_min_relevance`, `support_url`, empty values mean unset; 13 offline and 5 `integration` tests; real server started (refusal and successful start checked, no Gemini calls) | 2026-11-27 |
| T-041 | Rate limiting `backend/app/api/rate_limit.py`: own sliding one-minute window per direct client IP, `CHAT_RATE_LIMIT_PER_MINUTE` (20) on `POST /api/chat` only, checked before the body is read (invalid requests count, refused ones don't); `429 rate_limited` with `Retry-After`; memory only, never logged, idle clients swept; health and CORS preflight not limited; API_SPEC §5 details; 13 tests incl. A9 | 2026-11-30 |
| T-042 | Metadata-only logging: one `app.chat` line per chat request (request ID, endpoint, status, HTTP status, latency, error code, chunk counts, `doc_ids`, tokens) from an `AnswerTrace` never sent to the client; `app/core/logging.py` turns off uvicorn's access log (IPs) and cuts crash reports to the error type (owner decisions, D-026); canary test across all outcomes through the real route, RAG service, and Gemini provider (A10); ARCHITECTURE §7.5, TEST_PLAN §3.3, DEVELOPMENT updated; 20 tests; real server checked (no access lines, no marker) | 2026-11-30 |
| T-044 | Free-tier chat budget recorded (D-028): Google's limits read from AI Studio 2026-12-01 (`gemini-3.8-flash` 5/min, 250K TPM, 20/day; `gemini-embedding-2` 100/min, 30K TPM, 1K/day; per project, daily reset at midnight Pacific); owner's budget **3 a minute, 16 a day**; `config.py` comment and DEVELOPMENT §6 updated; no behaviour change | 2026-12-01 |
| T-047 | Chat model switched to `gemini-3.5-flash-lite` (D-029; D-004 and D-028 superseded): Google's free-tier limits 15/min, 500/day; owner's budget **9 a minute, 400 a day**; thinking stays `low`; settings and docs only, no logic change; offline tests, ruff, mypy pass. **Live smoke test 5/5** (owner approved): Q001 answered citing kb-278/kb-1480; Q034 refused; Q026 answered citing kb-6632; 2-turn chat through the real server ("How do I apply for CPT?" → Q030 with the real answer as history) answered, turn 2 citing kb-3363; server log held metadata only | 2026-12-01 |
| T-045 | Evaluation paced for the chat budget (D-029): `run_eval` default delay 5 s → **7 s** (9 a minute); when Gemini stays busy the run stops and prints the unfinished question IDs with a `--ids` resume command (the question that hit the limit included); splitting across days dropped (40 questions fit in one day); 2 offline tests; DEVELOPMENT §6 **Evaluation** usage added, TEST_PLAN §4.4 links to it | 2026-12-01 |
| T-046 | API rate limit aligned with the chat budget (D-029): `CHAT_RATE_LIMIT_PER_MINUTE` default 20 → **9**; `.env.example`, API_SPEC §5 (limit, window, and a note that the limit is per client, so the project budget holds only for one client), DESIGN starting values updated; rate-limit tests updated (10th request refused) and a test pins the default | 2026-12-01 |
| T-043 | M2 exit check (owner approved): full 40-question evaluation on `gemini-3.5-flash-lite` (2026-12-01): **answered correctly 29/30, refused correctly 10/10, citations valid 29/29, 0 errors**; groundedness reviewed by hand, 29/29 supported (baseline); the one miss is Q011 (FAFSA, `not_found`: the article holds only links). Earlier: first run (2026-11-30) failed on Gemini overload and found the `httpx2` bug (D-027). ROADMAP M2 complete, CLAUDE.md stage, README updated; results in MEMORY | 2026-12-01 |
| T-048 | Plan M3: tasks T-049 to T-053 added with acceptance criteria; owner decisions (own Markdown renderer D-030, direct API calls at `VITE_API_BASE_URL` D-031, rate-limited state) recorded above the M3 table; DESIGN §10.2 rate-limited row; ARCHITECTURE §8 `VITE_API_BASE_URL`; ROADMAP M3 marked in progress | 2026-12-01 |
| T-049 | API client `frontend/src/api/chat.ts` (D-031): API_SPEC §6 types; responses checked from `unknown` (`parseChatResponse`), unexpected shapes → `invalid_response`; `sendChat` never throws and maps every API_SPEC §4 code, plus `network_error`, `timeout` (45 s, headers and body), `unexpected_error`; `Retry-After` for `rate_limited`/`service_busy` (default 10 s, kept within 1–300); `trimHistory` (6 turns, 6,000 code points, oldest dropped, starts with a question, oversized turn dropped); `countChars` counts code points; `VITE_API_BASE_URL` typed in `src/env.d.ts`, `frontend/.env.example`, DEVELOPMENT §4; 28 Vitest tests with a fake fetch; no new dependency | 2026-12-01 |
| T-050 | Safe answer renderer `frontend/src/components/AnswerText.tsx` (D-030): paragraphs (single line breaks kept), `1.`/`1)` and `-`/`*`/`+` lists, one nested level (indent ≥ 2; deeper indents stay at that level), indented continuation lines, `**bold**`; everything else plain text, no `<a>`/`<img>`, no `dangerouslySetInnerHTML`; 19 Vitest tests incl. `<script>`, `<img onerror>`, `![img](…)`, `[x](javascript:…)`, links and bare URLs, and a T-043-style answer; no new dependency | 2026-12-01 |
| T-051 | Components in `frontend/src/components/`: `AnswerCard` (`AnswerText`, numbered **Sources** list linking only from `sources[].url`, title as text when `url` is null or not http(s), section hidden when empty, AI notice), `NotFoundCard` (server message as plain text, dashed muted style, "Contact support" link only when `support_url` is set and http(s)), `ChatInput` (labelled box, `n / 1,000` counter in code points, over-limit message and Send blocked, Enter sends, Shift+Enter new line, Enter ignored during IME composition, empty or `disabled` blocks Send but not typing, visible focus), `safeHref` (http(s) only); 33 Vitest tests; no new dependency | 2026-12-01 |
| T-052 | Chat page: `App` holds the conversation in component state and `MessageList` (live region, `role="log"`) shows each question with its answer card, not-found card, "Searching the documentation…", or error with **Retry** (newest entry only, same question and history); rate limited/busy puts the question back in the box with "Too many requests. Please wait a moment." and disables Send for `Retry-After`; history = earlier answered and not-found exchanges (owner decision 2026-12-01), failed questions left out; **New conversation** clears list, box, and wait, and ignores late replies; welcome text; no Westcliff branding; 14 Vitest tests incl. no `localStorage`/`sessionStorage`/cookie writes (both history and storage tests checked to fail on a deliberate bug); no new dependency | 2026-12-01 |
| T-054 | Message times (owner request 2026-12-01, style chosen by the owner: inside each box, bottom right, smaller and lighter than the text): `MessageTime` (`<time>` with ISO `dateTime`, full date/time on hover; today `10:42 AM`, earlier days with the date, earlier years with the year), response time on answer and not-found boxes (`· 4.2 s`), time on error boxes, live `aria-hidden` response-time counter while loading (`ElapsedSeconds`, from 0.0 s for each question, every 0.1 s, same format as the final time); Retry gives the reply a new time, the question keeps its own; formatting in `timeFormat.ts`; screen-reader-only words ("You asked:", "answered in") left out of copied text (`select-none`); DESIGN §10.1, §10.3; 16 Vitest tests (checked to fail when the question time is removed); no new dependency | 2026-12-01 |
| T-053 | M3 exit check (owner approved real questions): backend and frontend run locally; the owner's browser tests on 2026-12-01 (about 40 real questions in four sessions) showed question → answer → source links, follow-ups answered from history ("sign with what?", "how can I contact them?"), and not-found answers ("Hi", "Banking"); **keyboard-only pass 5/5** by the owner (Tab order with visible focus, Enter sends and Shift+Enter adds a line, source link opened with Enter, second question asked from the keyboard, New conversation); **contrast check 22/22 pairs pass** WCAG 2.1 AA (text lowest 6.4:1, borders and focus lowest 4.8:1), measured from the built Tailwind colours; ROADMAP, CLAUDE.md stage, README, DEVELOPMENT updated. **M3 exit criteria met** | 2026-12-01 |
| T-055 | Plan M4: tasks T-056 to T-066 added with acceptance criteria; owner decisions (metric targets final D-032, detailed results git-ignored D-033, groundedness reviewed by Claude then the owner, four extra items in scope) recorded above the M4 table; PRD §10, TEST_PLAN §4.4 updated; ROADMAP M4 marked in progress; promoted items removed from the backlog | 2026-12-01 |
| T-056 | Evaluation set v2: `data/eval/questions.jsonl` 40 → **52** questions (Q041–Q052), hand-written, each with `notes`: `adversarial` A1 (2 direct injections), the indirect contact-details request, A12 with claimed authority, and A4 with a forged assistant turn (real Gemini); one-word questions "CPT", "OPT", "GAP", plus "Okta" as a control and the one-word follow-up "Deadlines?"; programme questions Q049–Q050 expect `not_found` until T-060. Expected document IDs checked against the local index. 4 new offline tests (sequential IDs, type rules, adversarial with history; the rule test checked to fail on a bad row); TEST_PLAN §4.2 updated. No Gemini calls | 2026-12-01 |
| T-057 | Evaluation report: `AnswerTrace.retrieved` keeps every top-k search hit (document ID and score, before the threshold; not in the log line); `run_eval` reports **retrieval hit rate**, answered correctly, refused correctly for `out_of_scope` only, citations valid, and separate lines for `adversarial` and in-scope "no source yet" questions; prints search hits per question; writes `data/eval/results/<date>-<time>.jsonl` (`run`, one `question` line each as scored, `summary`), git-ignored (D-033, checked with `git check-ignore`); TEST_PLAN §4.3, DEVELOPMENT §6 updated; 9 new offline tests. No Gemini calls | 2026-12-02 |

## Backlog

Unprioritized. Each item is promoted to a task when its milestone starts.

- M5 tasks: broken down when the milestone starts (see ROADMAP).
- Install the GitHub CLI (`gh`) for PR and issue workflows (optional).
- Pre-commit hooks (the CI workflow is T-064).
- A Claude Code hook to run linters after edits (once tooling exists).
- An automatic secret scanner (for example gitleaks) that blocks commits containing
  keys, possibly as part of the pre-commit hooks.
- PII check: remove a single passage from a document instead of excluding the
  whole document (DESIGN §8.2, D-017).
- Owner: enable GitHub Dependabot alerts ([SECURITY §5](SECURITY.md#5-dependencies)).
- Evaluation "conversation mode": feed each real answer back as history for the
  next question, so multi-turn chats can be scored automatically (T-047 tests this
  by hand).
- Citation check beyond "cited document was in the context" (for example a check
  that the cited passage supports the claim). The prompt side is T-061.
- Shared chat rate limit across all clients, so several users at once can't
  together exceed Google's 15 a minute (the T-046 limit is per client; API_SPEC §5).
- Link-only articles (for example FAFSA, kb-286): decide whether the assistant
  should answer by pointing to the links and details given (Q011 was refused).
- Source conflicts: two articles give different grade-appeal forms (kb-255,
  kb-1472); flag to the content owner when M4 reviews sources.
