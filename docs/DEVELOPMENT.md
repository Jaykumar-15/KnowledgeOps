# Development Guide

| | |
|---|---|
| **Status** | v0.2 (commands confirmed in Phase 5, T-020) |
| **Last updated** | 2027-01-01 |
| **Related docs** | [RULES.md](RULES.md) · [SECURITY.md](SECURITY.md) · [TEST_PLAN.md](TEST_PLAN.md) · [ARCHITECTURE.md](ARCHITECTURE.md) |

How to set up and run KnowledgeOps on a development machine.

> **Commands confirmed on 2026-11-23 (T-020)** by running them on the project skeleton.
> The API server command was confirmed on 2026-11-26 (T-034) and 2026-11-27
> (T-040): it serves `GET /api/health` and `POST /api/chat`. The server needs a
> complete setup to start (§7).

---

## 1. Requirements

| Tool | Version | Notes |
|---|---|---|
| Operating system | macOS | The only system tested so far. Linux and Windows are untested. |
| Git | Any recent version | |
| uv | Recent version | Manages Python and backend dependencies. Install it using the official guide: <https://docs.astral.sh/uv/> |
| Python | **3.12** | Installed **through uv**, not system-wide (see below). |
| Node.js and npm | Current LTS (Node 24 / npm 11 used in development) | For the frontend. |
| Colima, Docker CLI, buildx | Colima 0.10, Docker CLI 29, buildx 0.39 (Homebrew) | Only to build the API image (§3.1, D-047). `brew install colima docker docker-buildx`; start with `colima start --vm-type vz --vz-rosetta`. |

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

## 3. Backend

Run from the `backend/` folder.

| Task | Command |
|---|---|
| Install dependencies | `uv sync` |
| Run the API server (port 8000, auto-reload) | `uv run uvicorn app.main:app --reload --port 8000` (needs `GEMINI_API_KEY`, `RAG_MIN_RELEVANCE`, and an ingested collection; §7) |
| Run the default tests (offline, no API key needed) | `uv run pytest` |
| Run `integration` tests (real ChromaDB in a temporary folder) | `uv run pytest -m integration` |
| Run `live` tests (**real Gemini calls, costs money**, manual only) | `uv run pytest -m live` |
| Lint | `uv run ruff check .` |
| Format | `uv run ruff format .` |

- Type checks: `uv run mypy .` (strict mode, [D-012](DECISIONS.md#d-012-backend-dev-tools-dependencies-added-when-first-used)).
- Backend code lives in `backend/app/` (layers: `api/`, `services/`, `providers/`,
  `core/`); tests live in `backend/tests/`. `app/main.py` is the server entry point;
  the app itself is built in `app/api/app.py` (T-034). The interactive API docs
  (`/docs`, `/redoc`, `/openapi.json`) are turned off; the contract is
  [API_SPEC.md](API_SPEC.md).
- Test groups are explained in [TEST_PLAN §2](TEST_PLAN.md#2-test-groups).
- **Production settings (T-074):** the server runs as
  `uv run uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 1 --no-proxy-headers`.
  Use exactly **one** worker: the rate limits are kept in memory per process. Set
  `CORS_ALLOWED_ORIGINS` to the frontend's address only, and leave
  `TRUSTED_PROXY_HOPS` at 0 on Railway for now
  ([API_SPEC §5](API_SPEC.md#5-rate-limiting),
  [D-051](DECISIONS.md#d-051-api-host-railway-free-uploaded-from-a-clean-folder)).
  `--no-proxy-headers` stops uvicorn from rewriting the client address, so
  `TRUSTED_PROXY_HOPS` is the only rule. A setting with a bad value stops the server
  with one line naming the setting, never its value.
- **CI:** every pull request runs the same checks as §3 and §4 (backend lint,
  format, types, default and `integration` tests; frontend lint, format, tests,
  build) in GitHub Actions, without secrets ([TEST_PLAN §6](TEST_PLAN.md#6-continuous-integration)).
  Run them locally before pushing; a red check is fixed before review.

### 3.1 API container image (T-076)

The API runs on Railway, which builds this image from a clean folder uploaded from
this machine: the vector store (`chroma_db/`, git-ignored, R4) can't come from git
([D-051](DECISIONS.md#d-051-api-host-railway-free-uploaded-from-a-clean-folder)).
Build it locally to check it before a deployment. Run from the **repo root** after
ingestion and after committing, so the tag names the code:

```bash
colima start --vm-type vz --vz-rosetta        # once per login
BUILDX=/opt/homebrew/lib/docker/cli-plugins/docker-buildx
$BUILDX build --platform linux/amd64 --load -f backend/Dockerfile \
  -t knowledgeops-api:$(git rev-parse --short HEAD) .
```

- `backend/Dockerfile` installs exactly `uv.lock` (no dev tools), copies
  `backend/app/` and `chroma_db/`, and runs as the non-root user `app` (uid 10001)
  with the production command from §3. The root `.dockerignore` is an allow-list:
  `.env`, `data/`, tests, and the frontend never enter the image. No settings or
  secrets are inside; the host provides them as environment variables.
- `docker-buildx` is called by its full path, so `~/.docker/config.json` doesn't
  need changing.
- **Check it locally** with Railway Free's limits and a placeholder key (no Gemini
  call is made):
  ```bash
  docker run --rm --platform linux/amd64 --memory 512m --cpus 1 -p 8001:8000 \
    -e GEMINI_API_KEY=placeholder -e RAG_MIN_RELEVANCE=0.65 knowledgeops-api:<tag>
  curl localhost:8001/api/health                # {"status":"ok"}
  ```
  A store that is empty or doesn't match the settings stops the server with one
  line (DESIGN §3).
- **Measured 2026-12-03** (image from commit `637ccca`): 186 MB compressed,
  877 MB on disk (the Python environment is 523 MB, the store 8 MB); 140 MiB of
  memory when idle; ready in about 1–2 s without a CPU limit, but about **30 s**
  with `--cpus 0.1` (native arm64) and about **64 s** (amd64 under Rosetta). The
  time is Python imports (FastAPI, ChromaDB, google-genai: about 0.8 s of CPU)
  stretched by the 0.1 CPU limit. At `--cpus 1` (amd64 under Rosetta, 2027-01-01) it
  was ready in about 2 s and used 137 MiB. Railway's real wake-up is measured in T-079.
- **Deploying:** [DEPLOYMENT.md](DEPLOYMENT.md) (§3.2–§3.3).

## 4. Frontend

Run from the `frontend/` folder.

| Task | Command |
|---|---|
| Install dependencies (from the lock file) | `npm ci` |
| Run the dev server (port 5173) | `npm run dev` |
| Run tests | `npm test` |
| Lint | `npm run lint` |
| Format (write / check only) | `npm run format` / `npm run format:check` |
| Build for production (type check + build) | `npm run build` |
| Serve the build with the production security headers (port 4173) | `npm run preview` |

**Settings (optional):** the frontend calls the API at `http://localhost:8000` by
default. To change it, copy `frontend/.env.example` to `frontend/.env` and set
`VITE_API_BASE_URL` ([D-031](DECISIONS.md#d-031-frontend-calls-the-api-directly-at-vite_api_base_url)).
Vite builds the value into the page, so it is never a secret.

**Security headers (T-077):** `npm run build` also writes `dist/_headers` for
Cloudflare Pages: a Content-Security-Policy whose `connect-src` is the origin of
`VITE_API_BASE_URL`, plus HSTS, `nosniff`, `no-referrer`, and no framing
([ARCHITECTURE §7.4](ARCHITECTURE.md#74-llm-security-prompt-injection-and-output-handling),
[D-048](DECISIONS.md#d-048-security-headers-generated-from-the-api-address)). The
build stops if the address isn't `https` (plain `http` is allowed only for
`localhost` and `127.0.0.1`). For production, set the API's `https` address when
building, for example
`VITE_API_BASE_URL=https://<api-host> npm run build`. `npm run preview` serves the
build with the same headers, so a CSP problem shows up in the browser console
before deployment; `npm run dev` has no CSP because Vite's dev server injects
inline scripts. The page must never need inline scripts or styles, images from
other sites, or other connections (RULES §6).

## 5. Default Local Addresses

| Part | Address |
|---|---|
| Backend API | `http://localhost:8000` (health check: `/api/health`) |
| Frontend | `http://localhost:5173` (Vite's default port) |

For local development, `CORS_ALLOWED_ORIGINS` is set to the frontend address
(`http://localhost:5173`).

**Run the whole app (chat page):**

1. Backend, from `backend/`: `uv run uvicorn app.main:app --reload --port 8000`. It
   needs `GEMINI_API_KEY`, `RAG_MIN_RELEVANCE`, and an ingested collection, or it
   refuses to start with one clear line (§6).
2. Frontend, from `frontend/`: `npm run dev`. If port 5173 is already in use, a dev
   server is probably still running: use it (it reloads changed files) or stop it
   first; the port is fixed (`strictPort`), so a second one won't start.
3. Open `http://localhost:5173`. Each question is one real Gemini call and counts
   toward the free-tier budget (§6, D-029). Refreshing the page clears the
   conversation by design (D-008).

## 6. Ingestion (Planned: available from M1)

Ingestion is a command-line tool, not an API endpoint
([D-007](DECISIONS.md#d-007-ingestion-is-a-cli-not-an-api-endpoint)). It runs on
sources listed in [DATA_SOURCES.md](DATA_SOURCES.md); unit tests use the hand-written
sample articles.

**Step 1: download the Services Portal knowledge base (S-001, T-024).** Run from
`backend/`. It needs internet access, follows `robots.txt`, and waits at least
5 seconds between requests, so a full run takes a while. It can be stopped with
Ctrl+C and resumed: articles already saved are skipped.

```bash
uv run python -m app.crawl --limit 5   # test run: 5 new articles
uv run python -m app.crawl             # full run
```

Output goes to `data/raw/kb/` (git-ignored): one `<article ID>.html` per article and
`manifest.json` (ID, title, URL, category path, fetch time).

**Step 1b: download the programme pages (S-007, T-060).** Same rules (internet,
`robots.txt`, at least 5 seconds between requests, resumable). It reads the
programme sitemap and saves only the pages it lists; about 6 minutes for 53 pages.

```bash
uv run python -m app.crawl_programs --limit 2   # test run: 2 new pages
uv run python -m app.crawl_programs             # full run
```

Output goes to `data/raw/programs/` (git-ignored): one `<slug>.html` per page and
`manifest.json` (slug, title, URL, college, fetch time). They are cleaned in
step 2b.

**Step 2: clean the articles (T-025).** Offline; reads `data/raw/kb/` and checks that
S-001 is listed in `DATA_SOURCES.md` and not Removed.

```bash
uv run python -m app.clean
```

Output goes to `data/processed/kb/` (git-ignored): one `<article ID>.md` of clean
Markdown per article and `documents.json` (`doc_id`, title, URL, category,
`content_hash`, length).

**Step 2b: clean the programme pages (S-007, T-067).** Offline; reads
`data/raw/programs/` and checks that S-007 is listed and not Removed.

```bash
uv run python -m app.clean_programs
```

Output goes to `data/processed/programs/` (git-ignored): one `<slug>.md` per page
and `documents.json`, with `doc_id` `prog-<slug>`.

**Step 3: PII check (T-026, [DESIGN §8](DESIGN.md#8-pii-check-procedure)).** Offline;
scans every source (`data/processed/kb/` and `data/processed/programs/`) and records
the owner's decisions in `data/pii_review.json`.
Flagged text is printed to the terminal only, never saved.

```bash
uv run python -m app.pii_check                          # summary: pending documents
uv run python -m app.pii_check --show kb-1190           # findings with line numbers
uv run python -m app.pii_check --approve-clean          # no findings -> clean
uv run python -m app.pii_check --decide kb-1190 permitted
uv run python -m app.pii_check --decide kb-1190 excluded --reason "private contact details"
```

**Step 4: chunk the reviewed articles (T-027, [DESIGN §2](DESIGN.md#2-chunking)).**
Offline; chunks only documents marked `clean` or `permitted` in step 3.

```bash
uv run python -m app.chunk
```

Output goes to `data/processed/chunks.jsonl` (git-ignored, every source in one
file; before T-067 it was `data/processed/kb/chunks.jsonl`, which is no longer
used): one chunk per line, with its text and metadata. It prints how many documents were chunked or skipped and
the chunk sizes.

**Step 5: embed and store (T-032).** Reads `chunks.jsonl`, checks that every document
still matches an approved PII review, embeds new or changed documents with Gemini,
and stores them in ChromaDB (`chroma_db/` at the repository root, git-ignored).
Unchanged documents are skipped, and documents no longer in the file are removed,
so the file must hold every source (step 4 does this).
Ingesting and `--search` call Gemini (free tier, RULES R12) and need `GEMINI_API_KEY`
in `.env`; `--dry-run` doesn't.

```bash
uv run python -m app.ingest --dry-run      # what would change; no Gemini calls
uv run python -m app.ingest                # embed and store
uv run python -m app.ingest --search "How do I order a diploma?"   # top 5 chunks
uv run python -m app.ingest --rebuild      # after a "collection mismatch" error
```

It prints how many documents were added, updated, skipped, and removed, and how many
include permitted official contacts (DESIGN §8). If a run stops (for example, at the
free-tier quota), run it again: finished documents are skipped.

**Free-tier limits** ([D-029](DECISIONS.md#d-029-chat-model-gemini-35-flash-lite-budget-9-per-minute-400-per-day)):
Google allows chat answers (`gemini-3.5-flash-lite`) 15 requests a minute and 500 a
day; the project's budget is **9 a minute and 400 a day**. Embeddings allow 100 texts a
minute and 1,000 a day. Limits apply per Google Cloud project and the daily count
resets at midnight Pacific time. Check current use in AI Studio under Usage &
Billing → Rate Limit. If you reach the daily chat limit, wait for the reset rather
than retrying.

**Relevance threshold** (T-039): after ingestion, measure how similar the
hand-written questions in `data/eval/questions.jsonl` are to the stored chunks.
It makes one embedding call per question (free tier), generates no answers, and
writes nothing:

```bash
uv run python -m app.measure_relevance
```

Re-run it when chunking, the embedding model, or the sources change, and update
`RAG_MIN_RELEVANCE` if needed (DESIGN §4, D-025).

**Evaluation** (T-043, T-045, T-057; [TEST_PLAN §4](TEST_PLAN.md#4-evaluation-set-m4)):
run the hand-written questions through the real chat API and score the answers.
It **calls Gemini**, so run it only with the owner's approval. A full run (60
questions) uses one embedding per question (two for questions with history, T-070;
one more when a wording rule matches, T-083) and at most one chat request per question
(questions with no chunk over the threshold skip Gemini), and takes about 8–9 minutes.

- **Terminal:** each question's top-k search hits with scores, its sources, and its
  answer (for the manual groundedness review), then a summary: retrieval hit rate,
  answered correctly, refused correctly (out of scope), citations valid,
  adversarial refused, no source yet, and errors.
- **Results file:** `data/eval/results/<date>-<time>.jsonl` (git-ignored, D-033):
  a `run` line (start time, models, `top_k`, threshold, question IDs), one
  `question` line per question as soon as it's scored, and a `summary` line at the
  end. A stopped run keeps the lines it wrote.

```bash
uv run python -m app.run_eval                           # all questions, 7 s apart
uv run python -m app.run_eval --ids Q001,Q034,Q026      # only these
uv run python -m app.run_eval --delay 20                # slower
```

The default delay of 7 s keeps within the chat budget of 9 a minute (D-029). If
Gemini stays busy (free-tier limit), the run stops and prints the unfinished
question IDs with a `--ids` command to resume them later.

### Server logs

The server prints one metadata line per chat request (ARCHITECTURE §7.5), for
example:

```
2026-11-30T10:15:02Z INFO app.chat request_id=6f1c… endpoint=POST /api/chat status=answered http=200 latency_ms=2140 chunks_retrieved=5 chunks_used=3 doc_ids=kb-785,kb-3566 prompt_tokens=1210 output_tokens=96 thinking_tokens=180
```

Question text, answers, and IP addresses are never logged, and uvicorn's per-request
access log is off. To investigate a problem, find its `request_id` (in the response
and the `X-Request-ID` header) in the log. An unexpected error shows only its type
(`unhandled error type=ValueError`): reproduce it locally to see the details
([D-026](DECISIONS.md#d-026-metadata-only-logging-no-access-log-short-crash-reports)).

## 7. Common Problems

| Problem | Cause and fix |
|---|---|
| Gemini rejects your key, or the wrong key is used | If a `GOOGLE_API_KEY` environment variable is set on your machine, it can take priority over `GEMINI_API_KEY` in the SDK. Check without printing the value: `echo ${GOOGLE_API_KEY:+is set}`. If it prints "is set", remove it from your shell profile. The backend passes the key explicitly to avoid this ([D-003](DECISIONS.md#d-003-google-genai-sdk)). |
| Server stops with "KnowledgeOps API cannot start: RAG_MIN_RELEVANCE is not set" | Add `RAG_MIN_RELEVANCE=0.65` to `.env` (the measured value, [D-025](DECISIONS.md#d-025-relevance-threshold-065)). |
| Server stops with "... GEMINI_API_KEY is not set" | Add your key to `.env` (§2). The message never shows the key. |
| Server stops with "... CORS_ALLOWED_ORIGINS: each origin must look like https://host ..." | Each origin needs a scheme and host, optionally a port, and nothing else: `https://example.pages.dev`, not `example.pages.dev`, `https://example.pages.dev/`, or `*`. |
| Server stops with "... collection ... is empty" | Run ingestion first (§6): `uv run python -m app.ingest`. |
| Backend refuses to start with a "collection mismatch" error | The embedding model, dimension, or chunking version in your settings doesn't match the stored ChromaDB collection ([DESIGN §3](DESIGN.md#3-embedding)). Rebuild it: `uv run python -m app.ingest --rebuild`. |
| Wrong Python version | Run `uv run python --version`. It should print 3.12.x. If not, run `uv python install 3.12` and check the `.python-version` file. |
| `.env` appears in `git status` | Stop. Don't commit. `.gitignore` should exclude it; check that the file is named exactly `.env`. |

## 8. VS Code

- When you open the project, VS Code suggests the recommended extensions
  (`.vscode/extensions.json`): Python, Ruff, mypy, ESLint, Prettier, Tailwind CSS, and
  EditorConfig.
- `.vscode/settings.json` uses the backend's Python 3.12 environment
  (`backend/.venv`), formats Python with Ruff and frontend files with Prettier on save,
  and uses the project's TypeScript version (accept VS Code's prompt to allow it).
- Prettier only runs where a Prettier config exists (`frontend/`), so docs aren't
  reformatted. Other `.vscode/` files (for example `launch.json`) stay personal and
  git-ignored.

## 9. Working with Claude Code

- [CLAUDE.md](../CLAUDE.md) holds the session workflow and imports the project rules
  ([RULES.md](RULES.md)), so they load in every session.
- `.claude/settings.json` (shared) contains deny rules for reading `.env` files and for
  `git push` and `git config`. They are a safeguard, not a security boundary.
- The same file **allows** the check commands without a prompt: `uv run pytest`,
  `uv run pytest -m integration`, `uv run ruff check .`, `uv run ruff format --check .`,
  `uv run mypy .`, `npm test`, `npm run lint`, `npm run build`, and
  `npm run format:check`. Commands that change files, install packages, start servers,
  or call Gemini (`pytest -m live`) still ask first. Rules are exact (no wildcards), so
  `uv run pytest -m live` is never allowed by accident.
- `.claude/settings.local.json` and `CLAUDE.local.md` are personal and git-ignored.
- Workflow for every change: propose → approve → implement → verify → record → stop
  ([RULES §3](RULES.md#3-small-task-workflow)). The owner commits and pushes
  ([RULES §4](RULES.md#4-git)).
