# Tasks

| | |
|---|---|
| **Status** | Living document |
| **Last updated** | 2026-11-20 |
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

### Phase 3: Working agreements

| ID | Task | Acceptance criteria | Status |
|---|---|---|---|
| T-004 | Commit Phases 1–3 as two commits: (1) repository hygiene: `.gitignore`, `.editorconfig`, `.claude/settings.json`; (2) core documentation and working agreements: `README.md`, `CLAUDE.md`, `docs/` | Done by the owner (or on explicit request). `.claude/settings.local.json` and `.env` files are not included. Two commits instead of one per phase, because later phases edited earlier phases' files. | ⬜ To do (owner) |

### Phase 4: Technical documentation

| ID | Task | Acceptance criteria | Status |
|---|---|---|---|
| T-005 | Verify current Gemini generation/embedding model names and the `google-genai` SDK | Facts checked against official Google docs, with sources noted; input to T-007 | ⬜ To do |
| T-006 | Create `docs/DESIGN.md` | Chunking, retrieval (top-k, threshold, follow-up query method), prompt templates, conversation limits, PII check and content-level removal/retention procedure (RULES R4, ARCHITECTURE §3), UI/UX; no repeat of ARCHITECTURE content | ⬜ To do |
| T-007 | Create `docs/DECISIONS.md` | Template plus initial entries for the 8 decisions in [ARCHITECTURE §10](ARCHITECTURE.md#10-decisions-to-record-in-decisionsmd-phase-4) | ⬜ To do |
| T-008 | Create `docs/TEST_PLAN.md` | Unit/API test strategy, hand-written evaluation set format, adversarial security tests (ARCHITECTURE §7.4), PRD metrics referenced not copied | ⬜ To do |
| T-009 | Create `docs/API_SPEC.md` | `POST /api/chat` and health endpoint contracts, error format, request limits | ⬜ To do |
| T-010 | Create `docs/DATA_SOURCES.md` | Source register template with approval and usage-permission fields; no source marked approved without real approval | ⬜ To do |
| T-011 | Create `docs/DEVELOPMENT.md` | Local setup steps for uv/Python 3.12 and Node; commands marked as available from Phase 5 | ⬜ To do |
| T-012 | Create `docs/SECURITY.md` | Procedures: secret handling, key rotation, reporting issues; links to ARCHITECTURE §7 for design | ⬜ To do |
| T-013 | Create `.env.example` | All variables from ARCHITECTURE §8, with no values | ⬜ To do |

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
| T-001 | Phase 1: Repository hygiene (`.gitignore`, `.editorconfig`, Claude Code settings) | 2026-11-20 (complete, awaiting commit) |
| T-002 | Phase 2: Core documentation (PRD, ARCHITECTURE, ROADMAP, README), including v0.2 revisions | 2026-11-20 (complete, awaiting commit) |
| T-003 | Phase 3: Working agreements (`CLAUDE.md`, `docs/RULES.md`, `docs/TASKS.md`, `docs/MEMORY.md`), including the R4/R11 and session-start updates and the final audit fixes | 2026-11-20 (complete, awaiting commit) |

## Backlog

Unprioritized. Each item is promoted to a task when its milestone starts.

- M1–M4 tasks: broken down when each milestone starts (see ROADMAP).
- Install the GitHub CLI (`gh`) for PR and issue workflows (optional).
- Pre-commit hooks and a basic GitHub Actions CI workflow.
- A Claude Code hook to run linters after edits (once tooling exists).
