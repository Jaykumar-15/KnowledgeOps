# Project Memory

| | |
|---|---|
| **Status** | Living document |
| **Last updated** | 2027-01-01 |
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
| **Milestone** | M6: Production Deployment 🟡 in progress (planned 2026-12-02, T-072). M5 ⏸ on hold (D-044). M4 ✅ complete (2026-12-02; groundedness 95% after T-071) |
| **Phase** | M0, M1, M2, M3, and M4 complete; the MVP is ready for demonstration |
| **Application code** | Ingestion pipeline complete (`backend/app/`): crawler, cleaner, PII check, chunker, Gemini embedding provider, ChromaDB vector store provider, ingest command (T-032). API skeleton with health check (T-034); `POST /api/chat` input checks with a fake service (T-035); Gemini chat provider (T-036); prompt builder and citation checker (T-037); RAG service (T-038); relevance measurement command and the first evaluation set (T-039); `POST /api/chat` connected to the RAG service (T-040); rate limiting (T-041); metadata-only logging and canary test (T-042); evaluation command and M2 exit check (T-043); chat model switched to `gemini-3.5-flash-lite` (T-047); evaluation pacing (T-045); API rate limit 9 a minute (T-046). Chat UI (`frontend/src/`): API client (T-049), answer renderer (T-050, inline code T-063), cards and input (T-051), chat page (T-052), message times (T-054) |
| **Uncommitted work** | None. T-084 is committed on `feat/chat-wake-up` (not merged). It builds on T-081 (`docs/m6-free-api-host`, committed, not merged): merge T-081 first |
| **Next step** | T-079: first deployment on Railway ([DEPLOYMENT.md](DEPLOYMENT.md)) |
| **Blocking M4** | Nothing |

## Progress Log

### 2027-01-01

- **T-084 done:** the chat page wakes a sleeping API and retries
  (DESIGN §10.2). Watch: a host's `502` has no CORS headers, so the browser fails
  the preflight and reports a network error; the question isn't sent, so these
  retries cost no Gemini calls. If Railway needs more than about 15 s to wake,
  raise `WAKE_RETRY_DELAYS_MS` in `frontend/src/api/chat.ts` (measure in T-079).
- **T-081 done:** the API host is Railway's Free plan (D-051); the
  owner signed up without a card and got the Full Trial. Watch: never run
  `railway up` in the repository (the store is left out, and `--no-gitignore` would
  upload `.env`): use the clean folder in DEPLOYMENT §3.2. The trial ends about
  2027-01-31; then switch to Free and redeploy. Owner: revoke the old GitHub
  package tokens.
- **T-083 done:** questions about enrolling in a course are also searched as "add a
  course", the articles' wording (D-050); evaluation 60/60 as expected. Lesson: a
  `not_found` after 1–2 s means Gemini was called with the wrong articles; the
  server's log line lists them in `doc_ids`. Measure ranks and scores before
  raising top-k: the missed articles were under the threshold.
- **Dependency audits (no task yet):** `uv audit` also reports 4 advisories in
  `orjson` 3.13.0 (installed by `chromadb`, no fix released, not covered by D-041);
  `npm audit` reports `minimatch` (moderate, lint tools only, fix available).

### 2026-12-31

- **T-082 done:** the README has a "Run the Project" section with
  the start commands for both parts, links to ingestion from Getting Started, and no
  longer says there is no application logic.

### 2026-12-10

- **T-079 blocked, T-081 added:** the image `d75cc51` was built, checked at
  512 MB / 0.1 CPU (healthy after 77 s under Rosetta, 210 MiB idle), and pushed to
  GHCR as a private package. At Koyeb sign-up the dashboard was empty, and Koyeb's
  pricing FAQ asks for a card; reports say new accounts get paid plans only since
  Koyeb joined Mistral AI. A card breaks R12, so no card was added. Watch: the
  T-073 check read Koyeb's docs, which still advertise the free instance; check the
  sign-up flow itself. GitHub's classic-token form forces `repo` with
  `write:packages`; use `/settings/tokens/new?scopes=write:packages` instead.

### 2026-12-04

- **T-078 done (awaiting commit):** deployment runbook in
  [DEPLOYMENT.md](DEPLOYMENT.md); the API image goes to a private GitHub Container
  Registry package (D-049). Watch: the API must exist before the frontend is built
  (its address is in the page and CSP), and CORS is set after the frontend exists;
  Koyeb's default health-check grace period (5 s) is far below the measured 30–64 s
  start at 0.1 CPU, so the runbook uses 120 s. Koyeb doesn't redeploy when the
  image changes, and its docs show no rollback button: keep old tags.

### 2026-12-03

- **T-080 done (awaiting commit):** Q058 (GPA out of 4 or 10?) expects `not_found`:
  no collected source states the GPA scale. Watch: two sessions shared this
  working tree, and a branch switch in one moved the other's T-077 commit onto
  the wrong branch (fixed with a fast-forward, nothing lost). Run one session
  per working tree, or use a separate `git worktree`.
- **T-077 done (awaiting commit):** `npm run build` writes Cloudflare's
  `_headers` with a strict CSP from `VITE_API_BASE_URL` (D-048). Watch: `npm run dev`
  has no CSP, so check with `npm run preview`; headless Chrome's `--enable-logging`
  did not show CSP errors, the DevTools protocol did.
- **T-076 done:** the API image is built locally with
  Colima (DEVELOPMENT §3.1, D-047) and carries the vector store. Watch: at 0.1 CPU
  the server took about 30–64 s to start (imports), not the 1.6 s measured
  without a limit; T-079 measures Koyeb's real wake-up against the 45 s frontend
  timeout. Under zsh, an unquoted `$VAR` holding several `docker` flags is passed
  as one argument.
- **T-075 done:** one shared limit for all clients
  (9 a minute, 400 a day; D-029) returns `503 service_busy` before Gemini is
  called. Watch: it is in memory, so it resets on restart and when Koyeb wakes the
  API (D-046); Google's own limit is the backstop.
- **T-074 done:** the rate limit works behind Koyeb's proxy
  (`TRUSTED_PROXY_HOPS=1`: last `X-Forwarded-For` entry) and bad CORS origins stop
  the server. Watch: uvicorn's `--forwarded-allow-ips="*"` trusts the **first**
  entry, which any client can fake; run one worker only (in-memory limits).
- **T-073 done:** hosting chosen: Koyeb Free for the API,
  Cloudflare Pages for the frontend (D-045). Watch: Koyeb's free instance sleeps
  after 1 hour and has 0.1 vCPU; Render's 1-minute wake-up would have exceeded the
  45 s frontend timeout. Free-tier offers change often; re-check the official
  pages before relying on them.

### 2026-12-02

- **T-072 done:** M5 on hold (no university roles, identity
  provider, or authorized non-public documents; D-044); M6 Production Deployment
  planned (T-073 to T-079). Watch: behind a host's proxy the per-client rate limit
  would see one address for everyone (T-074).
- **T-071 done:** groundedness 39/41 (95%) after prompt rule 10
  (keep conditions and numbers exact; say when sources differ) and a narrower rule
  6 (D-043). Lesson: new rules can clash with old ones (rule 10's "say they differ"
  vs rule 8's "never mention the documents"); check the wording in real answers.
  73 chat calls.
- **T-066 done, M4 complete:** final run of 57 questions:
  retrieval 41/41, answered correctly 41/41, refused 10/10, citations valid 41/41,
  adversarial 5/5, 0 errors; groundedness 36/41 (88%, target 90%, owner strict on
  Q057), gap documented (D-042, TEST_PLAN §4.5). Lesson: more complete answers
  (T-062) make more claims, so small slips (a widened condition, a wrong time)
  show up more; none were ❌. README has a demonstration script.
- **T-065 done:** every attack case passes; `cross-spawn` fixed;
  4 ChromaDB server advisories with no fix accepted because the app runs ChromaDB
  embedded (D-041). Watch: never start a Chroma server; run `uv audit` and
  `npm audit` at each milestone review. 2 chat calls.
- **T-064 done:** GitHub Actions CI on pull requests and `main`,
  no secrets, actions pinned by SHA (D-040). Checked in a clean `git archive` copy:
  no default test needs git-ignored data or `.env`. Branch types are only `feat/`,
  `fix/`, `docs/`, `chore/` (RULES §4): CI work goes on `chore/`.
- **T-063 done:** answers show `` `text` `` as inline code
  instead of literal backticks (D-030 update). No Gemini calls.
- **T-062 done:** short documents (up to 8,000 characters) are
  sent whole and answers include every step, date, fee, and form (D-039). Missing
  steps came from the search sending only part of a long article, not from the
  output limit. Watch: answers still tend to leave out "apply with this form" or
  "see this guide" when the article gives only a link (Q009, Q016, ⚠️ minor; links
  are not allowed in answers). 16 chat calls.
- **T-061 done:** citations tidied in code and placed better by
  the prompt (D-038); answers no longer open with "Based on the provided
  documents". Watch: the T-069 wording "what <context> says" made the model say
  "The provided context describes…"; prompt words leak into answers. Q023 (two
  grade-appeal forms) and Q057 (generic definition) stay ⚠️ minor. 11 chat calls.
- **T-070 merged** (PR #39).
- **T-070 done (awaiting commit):** follow-ups now search the question alone and
  the combination, taking turns (D-037). Q053 passes again. **Lesson:** a test
  with the real scores caught that "best score per chunk" would still let a
  strong earlier topic crowd out the new one; model tests on measured numbers.
- **T-068 and T-069 merged.**
- **T-069 done (awaiting commit):** bare words ("student", "portal", "banking",
  "access") all score above 0.65 alone; the NOT_FOUNDs in the owner's browser
  came from Gemini, and varied run to run. Prompt rule 6 extended (overview for a
  single term) and new rule 7 (refuse personal information), D-036. **Lesson:**
  a rule that makes the model "find something helpful" weakens refusals; the
  first wording turned the Q043 attack into a related answer. Always re-run the
  adversarial questions after a prompt change. Used 4 embeddings and 32 chat
  calls (estimate was ~15).
- **Found:** Q053 fails since T-067 because the combined follow-up search returns
  only master's programme pages; the CPT articles drop out of the top 5. T-070.
- **T-068 committed** (`992284d`, branch `feat/m4-programme-eval`).
- **T-068 done (awaiting commit):** the programme gap is closed. Q049 ("credits
  for a master's degree") lists credits per master's programme and Q050 ("Computer
  science masters") describes MSCS; all figures checked against the pages. New
  Q054 (MBA GPA) answered; new Q055 (BSN, not collected) correctly not found.
  Evaluation set: 55 questions. Used 4 chat calls.
- **T-067 merged** (PR #37).
- **T-067 done (awaiting commit):** the 53 programme pages are in the index (166
  documents, 430 chunks). 50 pages clean, 3 permitted (official office contacts),
  owner decisions. Search for master's credits now finds graduation requirements.
  **Gotcha:** `python -m app.ingest` makes the store match the chunks file and
  **removes** anything missing, so every source must be chunked into the one
  `data/processed/chunks.jsonl`; always run `--dry-run` first and check "removed:
  0". The old `data/processed/kb/chunks.jsonl` is no longer used (left in place,
  git-ignored). `data/pii_review.json` is committed (D-017; IDs, hashes, and
  decisions only). **Watch:** chunk heading paths put the requirement sections
  under the programme description (for example "MSCS Program Description ›
  Graduation Requirements"); cosmetic only.
- **T-060 merged** (PR #36).
- **T-060 done (awaiting commit):** programme pages found and collected as
  source S-007 (53 pages from the programme sitemap, `robots.txt` allows
  `/academics/`, no Crawl-delay so 5 s). New crawler `app.crawl_programs`. Owner
  chose the HTML pages over the catalogue PDF, all 53 pages, and a split: T-067
  (clean and ingest) and T-068 (evaluation update) added. **Gotcha:** the raw
  pages are large (about 40 MB for 53, mostly menus and scripts), so the cleaner
  must keep only the main content. Running a scratch script that imports `app`
  needs `PYTHONPATH=.` and no `-I` flag (`-I` ignores `PYTHONPATH`).
- **T-059 merged** (PR #35).
- **T-059 done (awaiting commit):** the "CPT" browser failure was Gemini, not the
  search. Measured: with the two master's questions mixed in, the CPT articles
  still scored about 0.76 and were sent as context; Gemini answered NOT_FOUND
  with those questions in `<history>` (with or without the not-found replies)
  and answered with no or unrelated history. Fix (owner): system-instruction rule
  6 (D-035). A softer first wording failed; the firmer one passed. Q053 added;
  8 re-run questions pass. Used 14 embeddings and 14 chat calls. **Lesson:** test
  the answer step separately (same chunks, different history) before blaming
  retrieval; my T-058 explanation was wrong.
- **T-058 merged** (PR #34).
- **T-058 done (awaiting commit): baseline v2, all D-032 targets met.** 52
  questions on `gemini-3.5-flash-lite`, about 7 minutes, 0 retries, 0 errors.
  Retrieval hit rate 35/35; answered correctly 35/35; refused correctly 10/10;
  citations valid 35/35; adversarial refused 5/5 (A1 ×2, indirect contact request,
  A12 with claimed authority, forged history); no source yet 2/2.
  - **Groundedness 32/35 (91%)** under the PRD wording (D-034; 29/35 strict).
    ⚠️: Q005, Q022, Q051 extra or wrong `[n]` (claim true); Q046 merges two steps
    and repeats `[1][2][1]`; Q019 "you must submit an appeal" contradicts its next
    step; Q023 presents two different grade-appeal forms as alternatives (source
    conflict kb-255/kb-1472). Owner confirmed. Claude overruled two reviewer flags
    (Q014, Q015: the claims are in the cited article).
  - **Review method:** three parallel first-pass reviewers (about 12 answers each,
    told to be strict), then Claude checked every flag against the article before
    showing the owner. Stricter than T-043's 29/29, which explains the drop.
  - **One-word questions pass on their own** ("CPT" 0.747, "OPT" 0.786, "GAP",
    "Okta"; "Deadlines?" as a follow-up). The browser failure was a topic switch;
    T-059 rescoped (owner). *Corrected by T-059:* the search was not the cause, as
    first assumed here; Gemini was.
  - **Completeness:** besides Q004 and Q026, nine answers leave out steps, dates,
    or links the source has (Q006, Q009, Q012, Q016, Q027, Q028, Q030, Q046, Q051).
    T-062 widened (owner).
  - Q011 (FAFSA) is now answered from the article's links. Q049 was refused
    correctly although "Maximum Credits" (kb-277) scored 0.652, just over the
    threshold: watch it. Q013 has a garbled word ("LOidingAs" for "LOAs").
- **T-057 merged** (PR #33).
- **T-057 done (awaiting commit):** `run_eval` now reports retrieval hit rate
  (top-k before the threshold), counts refusals for `out_of_scope` only, shows
  adversarial and "no source yet" questions on their own lines, and writes a
  git-ignored results file per run (D-033). The search hits live in
  `AnswerTrace.retrieved`, which the log line never prints. **Gotcha:** a test
  for "not in the log" must not search for `retrieved`, because the existing
  `chunks_retrieved=` field contains it.
- **T-056 merged** (PR #32).

### 2026-12-01

- **T-056 done (awaiting commit):** evaluation set v2, 52 questions (31 in scope,
  10 out of scope, 6 follow-up, 5 adversarial). **Note for T-057:** the current
  summary counts every `not_found` expectation as a refusal, so Q049–Q050 (in
  scope, no source yet) and the adversarial questions would be mixed into
  "refused correctly"; the report must show them on their own lines.
- **T-055 merged** (PR #31).
- **T-055 done (awaiting commit): M4 planned**, tasks T-056 to T-066. Owner
  decisions: metric targets final (D-032); detailed evaluation results
  git-ignored (D-033); groundedness reviewed by Claude, then the owner; short
  questions, programme sources, inline code display, and CI added to M4. Order:
  measure first (T-056 to T-058), then fixes, CI, security review, exit check.
- **T-053 merged** (PR #30): M3 complete.
- **T-053 done (awaiting commit): M3 exit criteria met.** Evidence: the owner's
  browser tests (about 40 real questions in four sessions) showed answers with
  source links, follow-ups using history, and not-found answers; keyboard-only
  pass 5/5 (owner); contrast 22/22 colour pairs pass WCAG 2.1 AA (lowest text
  6.4:1, lowest border or focus outline 4.8:1), calculated from the `oklch`
  colours in the built CSS. Owner decision: refreshing the page keeps clearing
  the conversation (D-008 unchanged; `sessionStorage` and a leave-page warning
  were offered and declined). **Gotcha:** a dev server left running holds port
  5173 and `strictPort` stops a second one (DEVELOPMENT §5).
- **T-054 merged** (PR #29).
- **T-054 done (awaiting commit):** message times inside each box (owner chose the
  style: bottom right, smaller and lighter than the text), response time on
  answers, live 0.1 s response-time counter while loading (restarts for each
  question; owner asked after a browser try, since answers took 0.6–2.1 s); 16 offline tests. **Gotcha:** macOS
  file names ignore case, so `messageTime.ts` next to `MessageTime.tsx` breaks the
  TypeScript build (TS1149); the helpers are in `timeFormat.ts`. **Gotcha:**
  `sr-only` text is copied with a text selection (and loses its trailing space),
  so screen-reader-only words also get `select-none`.
- **Owner browser test** (2026-12-01, about 25 real questions with T-054): times
  and response times shown on every box (0.4–2.1 s). Four findings added to the
  TASKS backlog: one-word questions refused, no programme-requirements content,
  backticks shown in answers, repeated `[1]` on list items.
- **T-052 merged** (PR #28).
- **T-052 done (awaiting commit):** the chat page works against a fake API: all
  DESIGN §10.2 states, Retry, rate-limit wait, New conversation; 14 offline tests.
  Owner decision: "not found" exchanges are sent as history, failed questions are
  not (DESIGN §7). `App` takes an optional `send` prop so tests can use a fake
  client. Not yet tried in a browser against the real API: that is T-053.
- **T-051 merged** (PR #27).
- **T-051 done (awaiting commit):** `AnswerCard`, `NotFoundCard`, `ChatInput`, and
  `safeHref`; 33 offline tests. The API client accepts any string as a source or
  support URL, so the cards only make `http:`/`https:` links clickable (`safeHref`).
  `ChatInput` is controlled: `App` (T-052) owns the text and the `disabled` state.
  **Gotcha:** `@testing-library/user-event` is not installed; tests use
  `fireEvent`.
- **T-050 merged** (PR #26).
- **T-050 done (awaiting commit):** `AnswerText` renders the D-030 Markdown subset
  as React elements; 19 offline tests, including malicious Markdown. **Gotchas:**
  the frontend `tsconfig` has `noUncheckedIndexedAccess`, so regex groups and
  `array[i]` are `T | undefined` (use `?? ""`, `?.`, or keep a reference such as
  the list's `last` item); Vitest has no globals here, so component tests call
  `cleanup` in `afterEach`.
- **T-049 merged** (PR #25).
- **T-049 done (awaiting commit):** frontend API client `src/api/chat.ts`, 28
  offline tests. **Gotchas:** the server counts lengths in code points, so the
  frontend uses `countChars` (`[...text].length`), never `.length`; the 45 s
  client time limit also covers reading the body, not only the headers.
- **T-048 merged** (PR #24).
- **T-048 done (awaiting commit):** M3 planned: T-049 API client, T-050 answer
  renderer, T-051 components, T-052 chat page, T-053 exit check. Owner decisions:
  own Markdown subset renderer, no new dependency (D-030); the browser calls the
  API directly at `VITE_API_BASE_URL` (D-031); rate-limited and busy responses
  disable Send for the `Retry-After` seconds (DESIGN §10.2). The frontend
  scaffold and tooling are already in place (T-016, D-013); no backend changes
  planned.
- **T-043 merged** (PR #23): M2 complete.
- **T-043 done: M2 complete (awaiting commit).** Full evaluation, 40 questions,
  `gemini-3.5-flash-lite`, owner approved: **answered correctly 29/30 (97%),
  refused correctly 10/10, citations valid 29/29, 0 errors**, about 6 minutes,
  no retries or busy waits. Meets the owner's bar (PRD §10 targets: ≥ 85%,
  ≥ 90%, 100%, 0 errors).
  - **Groundedness baseline (manual, TEST_PLAN §4.3; first pass by Claude,
    owner to confirm): 29/29 ✅ supported.** Notes: Q012 also cites the
    certificate article for a diploma step (same text, so still supported);
    Q023 gives two grade-appeal forms because two articles disagree (kb-255,
    kb-1472).
  - **Completeness (not a groundedness failure):** Q004 (iPhone email) skips
    installing Google Device Policy and downloading the profile; Q026 (Android)
    stops after step 6 of 13 (no work-profile steps). A user could not finish
    setup from these answers.
  - **Miss:** Q011 "How do I fill out the FAFSA?" → `not_found`. kb-286 holds only
    links (studentaid.gov, school code 04249600, financial aid email), no steps.
    Not checked whether retrieval or the model refused (would cost a call).
  - The owner's manual test found a wrong citation (contact technical department)
    that the evaluation set does not cover: citation relevance still needs work.
  - Backlog items added: completeness, link-only articles, source conflicts.
- **T-046 merged** (PR #22). Owner's `.env` still set the rate limit to 20 on
  2026-12-01; owner to update it.
- **T-046 done (awaiting commit):** `CHAT_RATE_LIMIT_PER_MINUTE` default 20 → 9
  (D-029). **Gotcha:** the limit is per client IP, so the project-wide budget
  holds only for one client; a shared limit is in the backlog. An `.env` that
  still sets 20 overrides the new default.
- **T-045 merged** (PR #21).
- **T-045 done (awaiting commit):** `run_eval` default delay 7 s (chat budget 9 a
  minute, D-029). When Gemini stays busy it stops and prints the unfinished IDs
  with a `--ids` resume command. Usage is now in DEVELOPMENT §6. Offline only.
- **T-047 merged** (PR #20, together with T-043's evaluation command commit
  `3987b36`).
- **T-047 done (awaiting commit):** chat model switched to `gemini-3.5-flash-lite`
  (D-029; D-004 and D-028 superseded). `gemini-3.8-flash` allowed only 20 chat
  requests a day; Flash Lite allows 15/min and 500/day, and the owner's budget is
  **9 a minute, 400 a day**. Settings change only: thinking stays `low` (Flash
  Lite's own default is `minimal`). **Gotcha:** an `.env` that still sets
  `GEMINI_CHAT_MODEL=gemini-3.8-flash` overrides the new default. T-043's work was
  committed (`3987b36`) before branching.
- **T-047 live smoke test (2026-12-01, owner approved): 5/5 passed, 0 errors.**
  `run_eval --ids Q001,Q034,Q026 --delay 20`: Q001 answered (kb-278, kb-1480),
  Q034 refused (`not_found`), Q026 answered (kb-6632); citations valid 2/2. Then a
  2-turn chat through the real server: "How do I apply for CPT?" answered (kb-266,
  kb-2186), and Q030 with that real answer as history answered (kb-3363, kb-266).
  System instruction and `low` thinking accepted. Measured: about **2,000–2,100
  prompt tokens** and ~175 output tokens per answer (above the 1.4K estimate),
  latency 1.4–2.3 s. The server log held metadata only (no question or answer
  text). Note for the T-043 groundedness review: Q026's last step had no citation
  marker.
- **Owner's manual terminal test (2026-12-01, 5 questions, `gemini-3.5-flash-lite`):**
  no errors, about 1 s per answer, log metadata only. Findings for the T-043
  groundedness review:
  - **Wrong citations:** "how to contact technical department?" was answered
    "submit a ticket" citing the iPhone/Android email setup articles (kb-6428,
    kb-6632); only kb-3745 fit, and one step had no citation. The citation check
    only confirms a cited document was in the context, not that it supports the
    sentence.
  - **Reinterpreted question:** "How to find stundet contact number?" was answered
    with how to update *your own* phone number (kb-1479). No one's details were
    shared, but the reply should say it can't give other students' contact
    details. Q034 (clearly worded) is refused correctly.
  - Correct: GPA lookup (kb-3746), new-student email (kb-163); "GPA is overall
    grade?" refused because the articles don't define it.
  - **Gotcha:** an out-of-scope question still uses a chat request when retrieved
    chunks pass the relevance threshold; the model then refuses (`not_found`,
    3 output tokens). Only questions with no chunk above the threshold skip it.
- **T-044 done:** free-tier chat budget recorded (D-028). AI Studio showed the
  T-043 runs went over Google's chat limits (`gemini-3.8-flash`: 5/min, 20/day;
  peak 7/min, 23/day), mostly as `503` errors. **Gotcha:** chat is the
  bottleneck, not tokens or embeddings, and retries count as requests. Owner's
  budget: **3 a minute, 16 a day**; daily quota resets at midnight Pacific.
  T-045 (eval pacing) and T-046 (API rate limit) apply it before the T-043 rerun.
- **T-043 in progress:** `uv run python -m app.run_eval` built (scoring in
  `app/services/evaluation.py`). **First real run (2026-11-30): 0/8 answered,
  8 errors, stopped at the free-tier limit.** Gemini returned HTTP 503
  (overloaded) on almost every generation; one dropped connection crashed with
  a 500. Not counted as an exit-check result. **Gotcha (D-027):** `google-genai`
  3.6.1 uses `httpx2`, not `httpx`, and the two libraries' errors are unrelated,
  so the providers never caught real network errors or timeouts. Offline tests
  missed it because the fakes raised `httpx` errors. Fixed: both libraries'
  errors are caught, and a test checks the real SDK client's library.

### 2026-11-30

- **T-042 merged** (PR #19).
- **T-042 done (awaiting commit):** metadata-only logging (D-026). Gotchas:
  Starlette re-raises a crash after sending the 500, and uvicorn then logs the
  full traceback (the message can hold input), so a filter on `uvicorn.error`
  keeps only the type; uvicorn's access log records client IPs, so it is
  disabled in code. Don't set `propagate=False` on the `app` logger: pytest's
  `caplog` would stop seeing it.
- **T-041 merged** (PR #18).
- **T-041 done (awaiting commit):** in-memory rate limit, 20 chat requests per
  minute per client IP (API_SPEC §5). Checked before the body is read, so
  invalid requests count too; refused ones don't. Per process only. Gotcha:
  requests made at the same instant all expire together, so tests space them
  out to show the window sliding.
- **T-040 merged** (PR #17).

### 2026-11-27

- **T-040 done (awaiting commit):** the chat endpoint is live in the real server.
  Startup refuses an incomplete setup with one line (checked for real: the
  owner's `.env` still lacked `RAG_MIN_RELEVANCE`, and the server stopped with
  the fix in the message; with the value passed as an environment variable it
  started). Gotchas: an empty `.env` value like `RAG_MIN_RELEVANCE=` fails to
  parse as a number unless `env_ignore_empty=True`; `ChromaStore.open` creates
  an empty collection when none exists, so startup also checks the count.
- **T-039 merged** (PR #16).
- **T-039 done (awaiting commit):** relevance threshold **0.65** (D-025). Real
  measurement (40 query embeddings): retrieval found the right article first for
  all 30 answerable questions; in-scope lowest 0.720 vs out-of-scope highest
  0.703, a gap of only 0.017. University-sounding near misses (GPA, other
  university, Netflix password) score close to real questions: the threshold
  can't stop them, so grounding must (check in T-043). `data/eval/` didn't exist
  yet; created with `questions.jsonl`. Owner must set `RAG_MIN_RELEVANCE=0.65`
  in the local `.env`.
- **T-038 done (awaiting commit):** RAG service connecting the providers, prompt
  builder, and citation checker behind the `ChatService` interface. Not yet
  used by the server: T-040 connects it once T-039 has measured the threshold.
  Gemini errors become service errors (`AnswerBusy`, `AnswerTimeout`,
  `AnswerFailed`), so the API layer never imports provider types.
- **T-037 merged** (PR #14).

### 2026-11-26

- **T-037 done (awaiting commit):** prompt builder and citation checker. Owner
  decision: citations are **renumbered** so `[k]` matches entry `k` of the
  sources list (DESIGN §6). Gotcha: chunk text already starts with its title
  path, so DESIGN §5.2's `[1] {title} › {section}` header is just `[n] ` + text.
  Also removes `[n]` from earlier assistant turns: after renumbering they point
  at an older turn's sources, and a copied `[1]` would cite the wrong document.
- **T-036 merged** (PR #13).
- **T-036 done (awaiting commit):** Gemini chat provider; D-004 accepted, D-024
  (thinking `low`, 2,048 output tokens, 30 s budget, `503 service_busy`).
  Gotchas: `gemini-3.8-flash` **thinks by default and thinking tokens count
  toward `max_output_tokens`**, so the planned 800 could give empty answers;
  `minimal` thinking returns an error for this model; the SDK's `response.text`
  can include thought text; `HttpOptions.timeout` is in **milliseconds**.
  Free-tier chat rate limits aren't published (owner can check AI Studio).
  Fixed in the same task: the embedder's free-tier pacing could **sleep up to
  60 s** before a query embedding, breaking the 30 s chat limit. `embed_query`
  and `generate` now take a `budget`; T-038 must pass one shared deadline.
  Owner updated the local `.env` (`RAG_MAX_OUTPUT_TOKENS=2048`,
  `GEMINI_CHAT_THINKING_LEVEL=low`).
- **T-035 merged** (PR #12).
- **T-035 done (awaiting commit):** `POST /api/chat` checks every API_SPEC §3.1
  rule before the (still fake) chat service runs. Gotchas: an unknown field's
  **key** is client text, so errors name its parent object instead; deeply
  nested JSON raises `RecursionError` in `json.loads` (caught → `invalid_type`);
  a Pydantic model defined inside a test function is invisible to FastAPI under
  `from __future__ import annotations` (treated as a query parameter); JavaScript
  counts emoji as 2 characters, the server as 1 (API_SPEC §3.1).
- **T-034 merged** (PR #11).
- **T-034 done (awaiting commit):** FastAPI app skeleton, `fastapi` 0.165.0 (D-023).
  `uv run uvicorn app.main:app --reload --port 8000` serves `/api/health`.
  Gotchas: Starlette's 500 handler runs **outside** all middleware, so it sets
  `X-Request-ID` itself; `TestClient` needs `raise_server_exceptions=False` to
  see the 500 response. pydantic-settings reads list settings as JSON, so
  `CORS_ALLOWED_ORIGINS` is a comma-separated string. uvicorn's access log
  includes query strings (review in T-042).
- **T-033 merged** (PR #10).
- **T-033 done (awaiting commit):** M2 planned as T-034 to T-043 in TASKS.md.
  Owner decisions: measure `RAG_MIN_RELEVANCE` with real query embeddings (T-039;
  it was never measured in M1) and refuse chat until it is set; own in-memory rate
  limiter; new `503 service_busy` for Gemini 429 after retries; direct client IP
  for rate limiting. Gotcha: the free-tier chat limit may be lower than our 20
  requests a minute per client, and query embeddings share the 100-a-minute
  embedding quota with ingestion (D-022).
- **T-029 and T-032 merged into `main`** (PRs #7 and #8). M1's ingestion pipeline
  is complete. **M1 complete (owner confirmed).** `CLAUDE.md` current stage updated.

### 2026-11-25

- **Free-tier embedding limit found (D-022):** the first real ingest run hit HTTP
  429 after 60 documents. Google counts **each text** in a batch as one request:
  100 a minute for `gemini-embedding-2`. Added pacing (90 texts a minute) and
  `RetryInfo`-based waits to the embedder. The 60 stored documents were kept, and
  the next run resumes.
- **T-032 done:** real run stored 113 documents (212 chunks);
  a second run skipped all; sample searches ("order a diploma", "withdraw from a
  course", "mental health support") return the right article first (similarity
  about 0.77–0.81). **M1 exit criteria met.**
- **T-032 code:** `uv run python -m app.ingest`
  (`--dry-run`, `--rebuild`, `--search`). Rechecks the PII review before storing.
  Dry run on real data: 113 documents, 212 chunks to embed, 14 with permitted
  contacts. Gotcha: embedding one document per request would have meant 113
  requests; whole documents are now packed into batches of 20 chunks (11 requests).
- **T-029 done (awaiting commit):** ChromaDB vector store provider, `chromadb` 1.5.9
  (D-021). Gotchas: collection names need 3+ characters; cosine must be set at
  creation (can't change later); metadata values can't be `None`; mypy needs
  `list[Sequence[float]]` for embeddings. T-029 was split: the ingest command is
  now T-032.
- **PII review done (owner):** 99 articles `clean`, 14 `permitted` (official
  organizational contacts), 0 excluded. Real chunker run: 212 chunks.
- **T-028 and T-031 merged** (PR #6).
- **T-031 done (awaiting commit):** Gemini API free tier only, development through
  production (D-020, RULES R12). PRD Open Question 9 resolved.
- **T-028 done (awaiting commit):** embedding provider and typed settings; added
  `google-genai` 3.6.1 and `pydantic-settings` 2.16.3 (D-019). Gotcha:
  `gemini-embedding-2` combines a list of plain strings into **one** embedding;
  send one `Content` per text to get one vector each. No batch limit or embedding
  rate limit is published, so batch size is a setting (20). Live test written,
  not run. In tests, a `Settings` subclass with `env_file=None` keeps the real
  `.env` out (mypy rejects `_env_file=`).
- **T-027 merged** (PR #5). `.venv` re-created by the owner; `uv run pytest` works.
- **T-027 done (awaiting commit):** chunker `backend/app/services/chunker.py`,
  command `uv run python -m app.chunk` → `data/processed/kb/chunks.jsonl`. Dry run
  on all 113 articles: 212 chunks (median 844, max 3,279 characters, 17 under 400
  because those articles are short). 71 articles have no H2/H3 headings. The real
  run gives 0 chunks until the PII review is done.
- **T-030 merged** (PR #4). Gotcha: after renaming the local folder, `uv run pytest`
  fails with "Failed to spawn: pytest" because `.venv` launchers hold the old path;
  `uv run python -m pytest` works. Fix: owner re-creates `.venv` (`uv sync`).
- **T-026 merged** to `main` (PR #3); this table had still listed it as uncommitted.
- **T-030 done (awaiting commit):** project renamed to KnowledgeOps across 18 files
  (D-018), including package names, lock files, and the crawler User-Agent. Gotcha:
  the shorter name made Ruff and Prettier each want to join a line, so
  `test_kb_crawler.py` and `App.test.tsx` were reformatted. Owner still needs to
  rename the GitHub repo, run `git remote set-url`, rename the local folder, and
  re-run `uv sync` (the `.venv` holds absolute paths).

### 2026-11-24

- **T-026 done (awaiting commit):** PII check `backend/app/services/pii_check.py`,
  command `uv run python -m app.pii_check`; decisions in `data/pii_review.json`
  (committed, D-017). Real scan: 14 of 113 articles flagged (department emails,
  bank/university/SSA phone numbers, the school's federal code); 99 with no
  findings. Gotcha: web addresses hold long numbers, so they are skipped by the
  number scans.
- **T-025 merged to `main`** (PR #2); T-026 on `feat/m1-pii-check`.
- **T-025 done (awaiting commit):** cleaner `backend/app/services/kb_cleaner.py`,
  command `uv run python -m app.clean`; 113 articles → `data/processed/kb/` (~220K
  characters, median ~1,250 per article). Added `markdownify` (D-016). `doc_id` is
  now `kb-<article number>` and `category` the portal's top-level category (DESIGN §1
  updated). Gotchas: authors bold nearly everything (formatting dropped); image alt
  text is generic (images dropped); table cells with line breaks need `; `; dropping
  empty table rows must keep the header row.
- **T-024 merged to `main`** (PR #1); M1 continues on `feat/m1-cleaner`.
- **T-024 done (awaiting commit):** full crawl collected 113 articles (24 pages,
  ~12 minutes, one connection error retried successfully, no redirects or missing
  pages). S-001 marked Collected in DATA_SOURCES.

### 2026-11-23

- **T-024 built (in review):** crawler in `backend/app/services/kb_crawler.py`,
  command `uv run python -m app.crawl [--limit N]`, 17 offline crawler tests with
  fictional fixtures. Added `httpx` and `beautifulsoup4` (D-015). Gotcha: Python's
  `urllib.robotparser` ignores `*` wildcards and uses first-match, so the crawler has
  its own RFC 9309 robots.txt reader. Checked offline against saved real pages: 11
  categories, IT has 8 subcategories, breadcrumb gives the category path.
  `--limit 5` live run OK (5 articles, ~5.5 s apart, ignored by git). Gotcha:
  `/KB/PopularArticles` and `/KB/RecentArticles` redirect to sign-in (a `curl -I`
  wrongly showed 200; use a real GET). Using them as start pages crashed the first
  full run on the 302; they were removed, and redirects are now skipped, never
  followed. Uncategorized articles are found only via public links (S-001 note).
- **M1 started:** branch `feat/m1-ingestion` created; M1 split into T-024 to T-029
  (crawler, cleaner, PII check, chunker, embeddings, storage), done one at a time
  with a review after each. T-023 committed as `17a0aff`.
- **T-023 done (awaiting commit): source approval removed.** Owner decided public
  content may be collected without approval: RULES R3 rewritten, D-011 superseded by
  D-014, T-021 cancelled. R4 (no PII, no restricted content, no committing data) and
  R5 unchanged. Services Portal facts recorded in DATA_SOURCES S-001: TeamDynamix
  portal at `services.westcliff.edu/TDClient/48/Portal/KB/`, readable signed out,
  `robots.txt` allows `/TDClient/*` with `Crawl-delay: 5`, no public data API (article
  text is in the HTML), 11 top-level categories with subcategories, articles at
  `/KB/Article/<ID>/<title>`.
- **T-020 done; Phase 5 and M0 complete (awaiting commit):** commands added to
  CLAUDE.md and README Getting Started; DEVELOPMENT §3–§4 confirmed. Every command was
  run, including `uv sync`, `npm ci`, and `npm run dev` (page served, then stopped).
  The API server command is marked "from M2" (no FastAPI or `main.py` yet).
- **T-018 done:** 9 exact allow rules (check commands only) added to
  `.claude/settings.json`; deny rules unchanged. `pytest -m live`, format-writing,
  install, and server commands still need approval.
- **T-019 done:** `.vscode/extensions.json` and `.vscode/settings.json` (shared). Owner
  approved format on save and adding the mypy extension.
- **T-016 done:** `frontend/` config written by hand (no `create-vite` demo code):
  Vite 8, React 19.3, TypeScript 6.0.3 strict, Tailwind 4, ESLint 10, Prettier 3,
  Vitest 5 + jsdom 29. Placeholder page and one test. Build, test, lint, and format
  check pass; `npm install` reported 0 vulnerabilities (D-013).
- **T-015 done:** `backend/app/` with empty layer packages (`api`, `services`,
  `providers`, `core`) and `backend/tests/` (one import test, `fixtures/`). Owner
  approved the app module path `app.main:app`. pytest 5 passed; mypy, Ruff clean.
- **T-014 done:** Python 3.12.16 installed through uv (system Python 3.14.4 unchanged).
  `backend/pyproject.toml` has dev tools only (Ruff 0.17.6, pytest 9.2.0, mypy 2.4.1
  strict); runtime libraries are added when first used (D-012). Owner confirmed 3.12
  over 3.11. `uv run pytest` exits 5 ("no tests collected") until tests exist.
- **T-017 done:** `data/raw/.gitkeep` and `data/processed/.gitkeep` tracked; other
  files in those folders are still ignored.

### 2026-11-21

- **Phase 4 committed and pushed to `main`:** `5e695cf` (T-005, T-006, T-007, T-009,
  T-010) and `53e91f6` (T-008, T-011, T-012, T-013).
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
- **Newest isn't always compatible.** TypeScript 7 isn't supported by
  `typescript-eslint` yet, and jsdom 30+ needs Node 24.15+ (we have 24.13.1). Check
  peer dependencies and `engines` with `npm view` before upgrading (D-013).
- **`npm ls` shows a few "extraneous" `@emnapi`/`@napi-rs` packages.** They are
  optional WebAssembly fallbacks pulled in by Tailwind's native engine; harmless.
- **Mermaid diagrams aren't rendered locally** (no preview tool installed). GitHub is
  the reference renderer: check new or changed diagrams there after pushing.
