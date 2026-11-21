# Tasks

| | |
|---|---|
| **Status** | Living document |
| **Last updated** | 2026-11-21 |
| **Current milestone** | M0: Foundation ([ROADMAP.md](ROADMAP.md)) |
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

## Current: M0 Foundation

### Phase 5: Skeleton

| ID | Task | Acceptance criteria | Status |
|---|---|---|---|
| T-014 | Add `.python-version` (3.12) and backend `pyproject.toml` (uv) | `uv sync` works with Python 3.12; system Python untouched | ⬜ To do |
| T-015 | Create the backend folder skeleton | Layers from ARCHITECTURE §5 as empty packages; no logic | ⬜ To do |
| T-016 | Create the frontend scaffold config | Vite + React + TS strict + Tailwind + ESLint/Prettier/Vitest configured; no app logic | ⬜ To do |
| T-017 | Add `data/raw/.gitkeep` and `data/processed/.gitkeep` | Placeholders tracked; contents still ignored | ⬜ To do |
| T-018 | Add shared allow rules for test/lint commands to `.claude/settings.json` | Only project commands; deny rules unchanged | ⬜ To do |
| T-019 | Add `.vscode/extensions.json` and `.vscode/settings.json` | Recommended extensions (Python, Ruff, ESLint, Prettier, Tailwind, EditorConfig) | ⬜ To do |
| T-020 | Add commands to `CLAUDE.md` and `README.md` Getting Started | Commands match DEVELOPMENT.md and actually run | ⬜ To do |

### Owner actions and external dependencies

| ID | Task | Acceptance criteria | Status |
|---|---|---|---|
| T-021 | Obtain source approval and usage permissions (PRD Open Questions 1–2) | Approver identified; permissions recorded in DATA_SOURCES.md. **Blocks M1.** | ⛔ Blocked (university) |
| T-022 | Privacy decisions: question logging and Gemini API terms (PRD Open Questions 6, 9) | Decision recorded in DECISIONS.md. Not needed for M0. | ⬜ To do (owner) |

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

## Backlog

Unprioritized. Each item is promoted to a task when its milestone starts.

- M1–M4 tasks: broken down when each milestone starts (see ROADMAP).
- Install the GitHub CLI (`gh`) for PR and issue workflows (optional).
- Pre-commit hooks and a basic GitHub Actions CI workflow.
- A Claude Code hook to run linters after edits (once tooling exists).
- An automatic secret scanner (for example gitleaks) that blocks commits containing
  keys, possibly as part of the pre-commit hooks.
- Owner: enable GitHub Dependabot alerts ([SECURITY §5](SECURITY.md#5-dependencies)).
