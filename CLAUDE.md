# CLAUDE.md

Guidance for Claude Code in this repository. Keep this file short: project rules live
in `docs/RULES.md` (imported below), and every other topic has one owning document
(see the Documentation table in `README.md`).

## Project

AI-university is a RAG knowledge assistant for the Westcliff University community.
It uses FastAPI (Python 3.12), Google Gemini + Gemini embeddings, ChromaDB, and a
React + TypeScript + Tailwind frontend. Product scope: `docs/PRD.md`. System design:
`docs/ARCHITECTURE.md`.

**Current stage:** Milestone M0 (Foundation): documentation and setup only. **No
application code exists yet.** The current phase and tasks are in `docs/TASKS.md`.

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

No runnable commands exist yet. Backend (uv) and frontend (npm) commands will be added
here in Phase 5 and documented fully in `docs/DEVELOPMENT.md`.

- Python: use `uv` with the project-pinned Python 3.12. Never modify or uninstall the
  system Python.
- Don't install dependencies unless the current approved task requires it.

## Claude Code settings

- `.claude/settings.json` (shared, committed): deny rules for `.env` reads,
  `git push`, and `git config`. These are an extra safeguard, **not** a security
  boundary (ARCHITECTURE §7.3).
- `.claude/settings.local.json` (personal, git-ignored): machine-specific permissions.
- `CLAUDE.local.md` (personal, git-ignored): optional private notes.
