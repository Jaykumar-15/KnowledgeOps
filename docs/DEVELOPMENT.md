# Development Guide

| | |
|---|---|
| **Status** | Draft v0.1 (Phase 4, T-011) |
| **Last updated** | 2026-11-20 |
| **Related docs** | [RULES.md](RULES.md) · [SECURITY.md](SECURITY.md) · [TEST_PLAN.md](TEST_PLAN.md) · [ARCHITECTURE.md](ARCHITECTURE.md) |

How to set up and run AI-university on a development machine.

> **No application code exists yet.** Every command marked **Planned** becomes available
> in Phase 5 and is confirmed by actually running it in T-020. Until then, only the
> requirements and the `.env` setup in §1–§2 apply.

---

## 1. Requirements

| Tool | Version | Notes |
|---|---|---|
| Operating system | macOS | The only system tested so far. Linux and Windows are untested. |
| Git | Any recent version | |
| uv | Recent version | Manages Python and backend dependencies. Install it using the official guide: <https://docs.astral.sh/uv/> |
| Python | **3.12** | Installed **through uv**, not system-wide (see below). |
| Node.js and npm | Current LTS (Node 24 / npm 11 used in development) | For the frontend. |

**Install Python 3.12 without touching the system Python:**

```bash
uv python install 3.12
```

uv keeps this Python separate from the system one. **Never modify, upgrade, or
uninstall the system Python** ([RULES §5](RULES.md#5-python-backend),
[DECISIONS D-001](DECISIONS.md#d-001-python-312-managed-by-uv)).

## 2. First-Time Setup

1. **Clone the repository** and open it in VS Code.
2. **Create your local settings file** from the template:

   ```bash
   cp .env.example .env
   ```

3. **Add your own Gemini API key** to `.env` (`GEMINI_API_KEY=...`). Create the key in
   Google AI Studio. Follow [SECURITY §1](SECURITY.md#1-handling-the-gemini-api-key):
   never commit, share, or paste the key anywhere, including into an AI assistant.
4. Leave the other settings at their defaults unless you have a reason to change them.
   They are described in
   [ARCHITECTURE §8](ARCHITECTURE.md#8-configuration-planned-environment-variables),
   and their starting values are in [DESIGN §11](DESIGN.md#11-parameter-summary).

`.env` is git-ignored. Check `git status` to make sure it never appears there.

## 3. Backend (Planned: available from Phase 5)

Run from the `backend/` folder.

| Task | Command (planned) |
|---|---|
| Install dependencies | `uv sync` |
| Run the API server (port 8000, auto-reload) | `uv run uvicorn <app module>:app --reload --port 8000` |
| Run the default tests (offline, no API key needed) | `uv run pytest` |
| Run `integration` tests (real ChromaDB in a temporary folder) | `uv run pytest -m integration` |
| Run `live` tests (**real Gemini calls, costs money**, manual only) | `uv run pytest -m live` |
| Lint | `uv run ruff check .` |
| Format | `uv run ruff format .` |

- The app module path and the type checker are decided in Phase 5.
- Test groups are explained in [TEST_PLAN §2](TEST_PLAN.md#2-test-groups).

## 4. Frontend (Planned: available from Phase 5)

Run from the `frontend/` folder.

| Task | Command (planned) |
|---|---|
| Install dependencies (from the lock file) | `npm ci` |
| Run the dev server (port 5173) | `npm run dev` |
| Run tests | `npm test` |
| Lint | `npm run lint` |
| Build for production | `npm run build` |

## 5. Default Local Addresses

| Part | Address |
|---|---|
| Backend API | `http://localhost:8000` (health check: `/api/health`) |
| Frontend | `http://localhost:5173` (Vite's default port) |

For local development, `CORS_ALLOWED_ORIGINS` is set to the frontend address
(`http://localhost:5173`).

## 6. Ingestion (Planned: available from M1)

Ingestion is a command-line tool, not an API endpoint
([D-007](DECISIONS.md#d-007-ingestion-is-a-cli-not-an-api-endpoint)). Its command is
added in M1. Until a source is Approved in [DATA_SOURCES.md](DATA_SOURCES.md), it runs
only on the hand-written sample articles.

## 7. Common Problems

| Problem | Cause and fix |
|---|---|
| Gemini rejects your key, or the wrong key is used | If a `GOOGLE_API_KEY` environment variable is set on your machine, it can take priority over `GEMINI_API_KEY` in the SDK. Check without printing the value: `echo ${GOOGLE_API_KEY:+is set}`. If it prints "is set", remove it from your shell profile. The backend passes the key explicitly to avoid this ([D-003](DECISIONS.md#d-003-google-genai-sdk)). |
| Backend refuses to start with a "collection mismatch" error | The embedding model, dimension, or chunking version in your settings doesn't match the stored ChromaDB collection ([DESIGN §3](DESIGN.md#3-embedding)). Re-run ingestion to rebuild the collection. |
| Wrong Python version | Run `uv run python --version`. It should print 3.12.x. If not, run `uv python install 3.12` and check the `.python-version` file. |
| `.env` appears in `git status` | Stop. Don't commit. `.gitignore` should exclude it; check that the file is named exactly `.env`. |

## 8. Working with Claude Code

- [CLAUDE.md](../CLAUDE.md) holds the session workflow and imports the project rules
  ([RULES.md](RULES.md)), so they load in every session.
- `.claude/settings.json` (shared) contains deny rules for reading `.env` files and for
  `git push` and `git config`. They are a safeguard, not a security boundary.
- `.claude/settings.local.json` and `CLAUDE.local.md` are personal and git-ignored.
- Workflow for every change: propose → approve → implement → verify → record → stop
  ([RULES §3](RULES.md#3-small-task-workflow)). The owner commits and pushes
  ([RULES §4](RULES.md#4-git)).
