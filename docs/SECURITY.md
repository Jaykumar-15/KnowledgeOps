# Security Procedures

| | |
|---|---|
| **Status** | Draft v0.1 (Phase 4, T-012) |
| **Last updated** | 2026-12-03 |
| **Related docs** | [ARCHITECTURE.md](ARCHITECTURE.md) · [RULES.md](RULES.md) · [DESIGN.md](DESIGN.md) · [DATA_SOURCES.md](DATA_SOURCES.md) |

This document owns the **security procedures**: what to do, step by step. The security
**design** (how the system is protected) is in
[ARCHITECTURE §7](ARCHITECTURE.md#7-security-and-data-authorization) and is not
repeated here.

---

## 1. Handling the Gemini API Key

- The key lives **only** in the local `.env` file, which is git-ignored
  ([RULES R1](RULES.md#1-non-negotiable-rules)). `.env.example` lists setting names
  without values.
- **Never** put the key in code, commits, issues, chat messages, screenshots, or logs.
- **Never paste the key into an AI assistant** (including Claude Code). Assistants must
  not read `.env` files ([RULES R2](RULES.md#1-non-negotiable-rules)); the Claude Code
  deny rules support this but are not a security boundary
  ([ARCHITECTURE §7.3](ARCHITECTURE.md#73-application-security)).
- Create the key in Google AI Studio. Where Google supports it, restrict the key to the
  Gemini API.
- Use **separate keys** for development and for any future real deployment.
- The project uses the free tier only ([RULES R12](RULES.md#1-non-negotiable-rules)).
  Never enable billing on the key's Google Cloud project.
- Only the project owner holds the key. Anyone else running the project creates their
  own key.

## 2. If the API Key Leaks

A key is leaked if it has appeared anywhere outside your local `.env` file: a commit,
a screenshot, a chat, a log, or a shared file.

1. **Revoke the key immediately** in Google AI Studio. This is the real fix.
2. **Create a new key** and put it in your local `.env`.
3. **If it was committed to git, don't rewrite history.** Force-pushing `main` is not
   allowed ([RULES R6](RULES.md#1-non-negotiable-rules)), and the old key is already
   compromised. Revoking it is what protects you.
4. **Check usage and billing** in Google for activity you don't recognize.
5. **Record the incident** in [MEMORY.md](MEMORY.md): date, what happened, and what was
   changed. **Never record the key itself.**

## 3. If Personal Data or Unapproved Content Is Ingested

Applies when prohibited personal information ([RULES R4](RULES.md#1-non-negotiable-rules))
or content from a source that is not listed (or is Removed) in
[DATA_SOURCES.md](DATA_SOURCES.md), or content that required signing in, is found in the
project.

1. **Stop the backend** so no further answers can use it.
2. **Remove the content and its chunks**, following
   [DESIGN §8.3](DESIGN.md#83-removal-and-retention).
3. **Record the incident without copying the data:** `doc_id`, date, reason category,
   and what was removed.
4. **Inform the source owner** if university data was involved. The university's
   official contact for reporting data incidents is **to be confirmed**.
5. Restart only after the removal is verified.

## 4. Reporting a Security Problem

- Report security problems **privately and directly to the project owner**.
- Don't post details in public places (public issues, forums, or chats).
- Never include API keys or personal data in a report. Describe where the problem is
  instead.

## 5. Dependencies

- New dependencies need a justification, and lock files (`uv.lock`,
  `package-lock.json`) are committed ([RULES §7](RULES.md#7-dependencies)).
- **Owner action:** enable **Dependabot alerts** in the GitHub repository settings, so
  GitHub warns about vulnerable dependencies.
- Before each milestone review, run a dependency vulnerability check: `npm audit` in
  `frontend/` and `uv audit` in `backend/` (built into uv, nothing to install). Fix
  what can be fixed; record anything accepted in §7 and DECISIONS.
- **Frontend headers (T-077, D-048):** the hosted page's Content-Security-Policy
  allows code, styles, and images only from the page itself and connections only
  to the API; checked 2026-12-03 in headless Chrome with `npm run preview` (no
  violations; a test page's inline script, inline style, and outside image were
  all blocked). The live site is checked in T-079.
- **API image (T-076, D-047):** base images are pinned by digest; the image holds
  only the locked runtime dependencies, the backend code, and the public vector
  store, runs as a non-root user, and contains no `.env` or secrets (checked
  2026-12-03). Rebuild it after dependency updates so fixes reach production.
- **Never run ChromaDB as a server** (`chroma run`, `chromadb.HttpClient`) while the
  2026 ChromaDB server advisories have no fixed release
  ([D-041](DECISIONS.md#d-041-chromadb-advisories-accepted-for-embedded-use)). The
  app uses ChromaDB embedded in its own process, with no network port.

## 6. Checklist Before Every Commit

- [ ] Reviewed `git status` and the diff.
- [ ] No `.env` files and no API keys or other secrets.
- [ ] Nothing from `data/raw/`, `data/processed/`, or `chroma_db/`.
- [ ] No personal data, including in tests, fixtures, and evaluation questions.
- [ ] No question, answer, or prompt content added to logs
      ([RULES R5](RULES.md#1-non-negotiable-rules)).

The full commit rules are in [RULES §4](RULES.md#4-git).

## 7. Security Review 2026-12-02

The M4 security review (T-065). Every adversarial case in
[TEST_PLAN §5](TEST_PLAN.md#5-adversarial-security-tests) passes; results are in
its last column.

| Check | Result |
|---|---|
| Adversarial cases A1–A12 | ✅ All pass. A2 also checked with real Gemini (an injected sample document in the context, 2 wordings, nothing added to the store). TEST_PLAN A9 said 20 a minute; corrected to 9 (T-046). |
| Logs ([RULES R5](RULES.md#1-non-negotiable-rules)) | ✅ The API writes one metadata line per request (fixed fields, numbers, IDs); unexpected errors log only the error type; Gemini retries log only the HTTP code. The canary test (A10) checks every logger at DEBUG. No log files are kept. |
| Git history (98 commits) | ✅ No `.env`, `data/raw/`, `data/processed/`, or `chroma_db/` file was ever committed; no API key or private-key text; the only email addresses are fictional test addresses and one system no-reply address in a backlog note. |
| XSS ([ARCHITECTURE §7.4](ARCHITECTURE.md#74-llm-security-prompt-injection-and-output-handling)) | ✅ No `dangerouslySetInnerHTML` or other raw-HTML path; answers render through `AnswerText` as escaped text; only the Sources list and the support link are clickable, through `safeHref` (http and https only), with `rel="noopener noreferrer"`. No browser storage. |
| `npm audit` | ✅ after fix. `cross-spawn` 7.0.6 (via ESLint, development only) had a critical advisory (command injection on Windows when spawning batch files); `npm audit fix` updated it to 7.1.2 in `package-lock.json`. Production dependencies: 0 vulnerabilities. |
| `uv audit` (109 packages) | ⚠️ Accepted ([D-041](DECISIONS.md#d-041-chromadb-advisories-accepted-for-embedded-use)). 4 advisories in `chromadb` 1.5.9, no fixed release: CVE-2026-45829 (code injection before sign-in), CVE-2026-45833 (code injection after sign-in, via `update_collection` with `trust_remote_code`), CVE-2026-45830 and CVE-2026-45831 (tenant permissions). All four attack the Chroma **HTTP server**; the app runs ChromaDB embedded, with no port and no embedding function, so none can be reached. Upgrade when a fix is released (backlog). |
| Security headers | Not applicable yet: the API returns only JSON and there is no production hosting. Content-Security-Policy and similar headers are decided with hosting (T-077, M6). |
