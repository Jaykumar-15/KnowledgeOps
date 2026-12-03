# CLAUDE.md

Guidance for Claude Code in this repository. Keep this file short: project rules live
in `docs/RULES.md` (imported below), and every other topic has one owning document
(see the Documentation table in `README.md`).

## Project

KnowledgeOps is a RAG knowledge assistant for the Westcliff University community.
It uses FastAPI (Python 3.12), Google Gemini + Gemini embeddings, ChromaDB, and a
React + TypeScript + Tailwind frontend. Product scope: `docs/PRD.md`. System design:
`docs/ARCHITECTURE.md`.

**Current stage:** Milestones M1 (Document Ingestion), M2 (RAG API), M3 (Chat UI), and
M4 (Evaluation and Hardening) complete: the MVP is ready for demonstration (README
"Demonstration"). The ingestion pipeline is built (crawl, clean, PII check, chunk,
embed, store in ChromaDB) for the help articles and programme pages, the API answers
questions with citations through `POST /api/chat` (chat model `gemini-3.5-flash-lite`,
D-029), and the React chat page shows answers with sources at `http://localhost:5173`.
CI runs on every pull request. Every M4 target is met (groundedness 95% after the
T-071 follow-up, D-043). M5 (roles) is on hold (D-044); M6 (Production Deployment)
is in progress: planned (T-073 to T-079). Tasks are in `docs/TASKS.md`; current
state is in `docs/MEMORY.md`.

## Project rules (always loaded)

@docs/RULES.md

## Session workflow

**At the start of every session, before making any changes:**
1. Check the current branch (`git branch --show-current`) and the working tree
   (`git status`). Note any uncommitted work: it must not be overwritten, discarded,
   or cleaned up without explicit approval (RULES R11). If the branch or working tree
   doesn't match what `docs/MEMORY.md` describes, report it and ask before continuing.
2. Read `docs/TASKS.md` (what's in progress) and `docs/MEMORY.md` (current state,
   recent progress, gotchas).
3. Read the owning document for the area you're about to touch before changing it.

**For every task:**
1. Confirm the task exists in `docs/TASKS.md`, or propose adding it.
2. Propose the plan and, for existing files, the exact changes. Wait for approval.
3. Make the smallest change that meets the acceptance criteria.
4. Verify it (tests, link checks, `git status`), and report failures honestly with
   their output.
5. Update `docs/TASKS.md` (status) and `docs/MEMORY.md` (progress entry). Record
   decisions in `docs/DECISIONS.md` (from Phase 4).
6. Summarize what changed, show `git status`, and **stop** for review.

## Commands

Full list and details: [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) §3–§4.

```bash
# Backend (run from backend/)
uv sync                      # install from uv.lock
uv run pytest                # default tests (offline)
uv run ruff check .          # lint
uv run ruff format .         # format (check only: --check)
uv run mypy .                # type check (strict)
uv run uvicorn app.main:app --reload --port 8000   # API server

# Frontend (run from frontend/)
npm ci                       # install from package-lock.json
npm run dev                  # dev server on http://localhost:5173
npm test                     # Vitest
npm run lint                 # ESLint
npm run format               # Prettier (check only: npm run format:check)
npm run build                # type check + production build
```

- Never run `uv run pytest -m live` without the owner's approval: it calls Gemini and
  costs money.

- Python: use `uv` with the project-pinned Python 3.12. Never modify or uninstall the
  system Python.
- Don't install dependencies unless the current approved task requires it.

## Claude Code settings

- `.claude/settings.json` (shared, committed): deny rules for `.env` reads,
  `git push`, and `git config`, plus exact allow rules for the test/lint/build check
  commands ([DEVELOPMENT §9](docs/DEVELOPMENT.md#9-working-with-claude-code)). These are an extra safeguard, **not** a security
  boundary (ARCHITECTURE §7.3).
- `.claude/settings.local.json` (personal, git-ignored): machine-specific permissions.
- `CLAUDE.local.md` (personal, git-ignored): optional private notes.
