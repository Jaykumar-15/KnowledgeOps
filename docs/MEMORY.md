# Project Memory

| | |
|---|---|
| **Status** | Living document |
| **Last updated** | 2026-11-20 |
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
| **Phase** | Phases 1–3 complete and committed; Phase 4 not started |
| **Application code** | None yet |
| **Uncommitted work** | None |
| **Next step** | Phase 4 (technical docs), starting with T-005 |
| **Blocking M1** | Source approval and usage permissions (T-021) |

## Progress Log

### 2026-11-20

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
- **Mermaid diagrams aren't rendered locally** (no preview tool installed). GitHub is
  the reference renderer: check new or changed diagrams there after pushing.
