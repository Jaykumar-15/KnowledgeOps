# Project Memory

| | |
|---|---|
| **Status** | Living document |
| **Last updated** | 2026-11-21 |
| **Related docs** | [TASKS.md](TASKS.md) · [ROADMAP.md](ROADMAP.md) · [RULES.md](RULES.md) |

Shared, version-controlled memory of **ongoing project progress**: where things stand,
what happened, and what we learned. It's written for both people and AI assistants
starting a new session.

- This is **not** Claude Code's private auto-memory; that stays on one machine. Anything
  the whole project needs to know goes here.
- Keep entries short and factual. Link to owning documents instead of repeating them.
- Never record secrets, personal data, or private university information.
- Use absolute dates. The progress log is newest first.

---

## Current State

| | |
|---|---|
| **Milestone** | M0: Foundation |
| **Phase** | Phase 4 (technical docs) complete, awaiting commit; Phase 5 (skeleton) not started |
| **Application code** | None yet |
| **Uncommitted work** | T-008, T-011, T-012, T-013 (TEST_PLAN.md, SECURITY.md, DEVELOPMENT.md, `.env.example`, README, ARCHITECTURE §7.3, ROADMAP, TASKS, MEMORY) |
| **Next step** | Owner commits Phase 4, then Phase 5 (skeleton) after approval |
| **Parked** | Collecting Westcliff Services Portal content: on hold until Phases 4–5 are done; needs approval first (RULES R3, T-021) |
| **Blocking M1** | Source approval and usage permissions (T-021) |

## Progress Log

### 2026-11-21

- **T-013 done; Phase 4 complete (awaiting commit):** `.env.example` created. The key
  is empty; non-secret settings use the DESIGN §11 starting values so that
  `cp .env.example .env` plus a key gives a working setup. `RAG_MIN_RELEVANCE` and
  `SUPPORT_URL` stay empty until decided. New collection name `university_docs`.
  Checked: `.env.example` is not git-ignored, and its variables match
  ARCHITECTURE §8 exactly.

### 2026-11-20

- **T-011 done:** `docs/DEVELOPMENT.md` created. All backend/frontend commands are
  marked *Planned* until Phase 5 confirms them (T-020). Default local addresses:
  backend `localhost:8000`, frontend `localhost:5173`.
- **T-012 done:** `docs/SECURITY.md` created (procedures only; design stays in
  ARCHITECTURE §7). A leaked key is revoked, not removed by rewriting history. The
  university's data-incident contact is to be confirmed. Backlog: secret scanner,
  Dependabot alerts.
- **T-008 done:** `docs/TEST_PLAN.md` created. Owner approved: JSONL evaluation file
  (`data/eval/questions.jsonl`), about 40 starting questions, groundedness reviewed by
  hand. Default tests are offline with fakes; `live` Gemini tests are manual only.
- **Committed `5e695cf`:** T-005, T-006, T-007, T-009, T-010.
- **T-009 done:** `docs/API_SPEC.md` created. Owner approved: no streaming in the MVP,
  rate limit of 20 chat requests per minute per client (in memory, never logged).
  Errors use one format and never echo input (FastAPI's default 422 body must be
  replaced).
- **T-006 done:** `docs/DESIGN.md` created. Owner approved: PDF postponed (HTML and
  Markdown only), strict citation rule (no valid citation → "not found"), follow-up
  retrieval by simple combination (no extra Gemini call). The relevance threshold is
  deliberately unset until measured in M1. D-006 accepted; four settings added to
  ARCHITECTURE §8.
- **T-010 done:** `docs/DATA_SOURCES.md` created: statuses, entry template, six
  Candidate sources (S-001 to S-006, none approved), and rules for hand-written sample
  documents. ROADMAP Phase 4 marked in progress.
- **T-007 done:** `docs/DECISIONS.md` created with D-001 to D-011. D-004 (chat model),
  D-005 (embedding model, 768 dimensions), and D-006 (chunking) are *Proposed*; the
  rest are *Accepted*. Gemini tier, question logging, and minimum age stay undecided.
- **T-005 done (Phase 4 started):** Gemini SDK and models checked against official docs.
  Proposed: `google-genai` (3.6.1, Python ≥3.11), chat model `gemini-3.8-flash`,
  embedding model `gemini-embedding-2` at 768 dimensions. Details and sources go in
  `DECISIONS.md` (T-007). Added PRD Open Question 10 (Gemini terms require users 18+).
  Owner parked Services Portal data collection until Phases 4–5 are complete.
- **Phases 1–3 committed and pushed to `main` (T-004):** `1fc09ed` chore: repository
  hygiene; `9bb2186` docs: core documentation and working agreements. All 7 Mermaid
  diagrams (README 1, ARCHITECTURE 5, ROADMAP 1) checked on GitHub and render correctly.
- **Final audit fixes applied; Phases 1–3 complete, awaiting commit:**
  - README, PRD, and ARCHITECTURE now agree with RULES R4: private student records
    and PII are permanently prohibited (narrow R4 exception only), and restricted or
    internal-only documents are a separate category that may become eligible in M5.
  - The ingestion PII check separates prohibited personal information from permitted
    professional contacts, with a content-level decision instead of discarding
    whole articles.
  - Precise data exclusions: `data/raw/`, `data/processed/`, and `chroma_db/` ignored
    (`chroma_db/` is the documented default); `data/eval/` fixtures tracked.
  - `.claude/settings.json` also denies reading `.env.production`, `.env.development`,
    `.env.test`, and `.envrc`.
  - T-004 now plans two commits.
- **Phase 3 updates complete:**
  - R4 now separates permanently prohibited private student records and PII from
    restricted documents, which require explicit authorization and access controls.
  - R4 has a narrow exception for officially published professional contact details
    from approved sources. PRD §5 now points to R4 as the authoritative rule.
  - New rule R11 protects existing uncommitted work from being overwritten, discarded,
    or cleaned up without explicit approval.
  - CLAUDE.md now checks the Git branch and working-tree status at session start.
- **Phase 3 drafted:** `CLAUDE.md`, `docs/RULES.md`, `docs/TASKS.md`,
  `docs/MEMORY.md`. CLAUDE.md imports RULES.md so the rules load every session.
- **Phase 2 revised (v0.2):** source approval requirements (public ≠ permission);
  no question-content logging by default; Claude Code `.env` rules documented as a
  safeguard, not a boundary; LLM security controls (ARCHITECTURE §7.4); session-only,
  browser-memory chat history (ARCHITECTURE §4.1).
- **Documentation plan finalized:** DESIGN replaces RAG_DESIGN, RULES replaces
  CODING_STANDARDS, DECISIONS replaces an ADR folder, TEST_PLAN replaces TESTING. The
  README Documentation table is the topic-ownership map.
- **Phase 2 completed:** PRD, ARCHITECTURE, ROADMAP, expanded README.
- **Phase 1 completed:** `.gitignore` cleaned (overly broad patterns anchored,
  duplicates and unused template sections removed); `.editorconfig` added;
  machine-specific Claude permissions moved to `.claude/settings.local.json`; shared
  deny rules added.
- **Decisions made:** Python 3.12 via uv; target users are Students, Faculty, Staff/Admin
  and Guests (same public corpus in MVP); browser-memory-only chat history.

## Environment Notes

- Development on macOS with VS Code and Claude Code.
- The system Python is 3.14; the project uses **3.12 through uv**. Don't modify the
  system Python.
- Node.js 24 and npm 11 are installed. pnpm and the GitHub CLI (`gh`) are not
  installed.
- The repository is a private GitHub repo; `main` is the only branch.

## Lessons and Gotchas

- **`.gitignore` template patterns can hide source code.** GitHub's Python template
  ignored `lib/`, `env/`, and `build/` at any depth, which would have hidden
  `frontend/src/lib/`. Build-output patterns are now anchored. Check new ignore
  patterns with `git check-ignore -v <path>`.
- **Claude Code `Read` deny rules don't block shell commands** (for example
  `cat .env`). They are a safeguard only.
- **Gemini model names change.** Never hard-code them from memory; verify against
  official docs (T-005) and keep them in configuration.
- **Deprecated Gemini models can be silently re-routed** to a newer model (for example
  `gemini-2.5-flash` from 2026-12-01). Re-run the evaluation set when a deprecation
  notice affects the configured model.
- **`GOOGLE_API_KEY` overrides `GEMINI_API_KEY`** in the `google-genai` SDK if both are
  set. Pass the key explicitly from the settings object.
- **`gemini-embedding-2` has no `task_type`;** the task goes in the input text as a
  prefix. Changing the embedding model or dimension requires re-embedding everything.
- **Mermaid diagrams aren't rendered locally** (no preview tool installed). GitHub is
  the reference renderer: check new or changed diagrams there after pushing.
