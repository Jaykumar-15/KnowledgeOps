# Roadmap

| | |
|---|---|
| **Status** | Draft v0.2 (Phase 2: Core Documentation) |
| **Last updated** | 2026-12-02 |
| **Related docs** | [PRD.md](PRD.md) · [ARCHITECTURE.md](ARCHITECTURE.md) |

The project follows a **documentation-first, small-task** approach. Each milestone ends
with a review before the next one starts. Target dates are not set yet.

This roadmap tracks milestones. Individual tasks and their status live in
`docs/TASKS.md`, and ongoing project progress is recorded in `docs/MEMORY.md` (both
from Phase 3).

```mermaid
flowchart LR
    M0["M0<br/>Foundation"] --> M1["M1<br/>Ingestion"] --> M2["M2<br/>RAG API"] --> M3["M3<br/>Chat UI"] --> M4["M4<br/>Evaluation &<br/>Hardening"] --> M6["M6<br/>Production<br/>Deployment"] -.-> M5["M5<br/>Roles & Access<br/>(on hold)"]
```

---

## M0: Foundation (✅ complete)

Documentation and project setup only. No application logic.

| Phase | Deliverables | Status |
|---|---|---|
| 1. Repository hygiene | Cleaned `.gitignore`, `.editorconfig`, shared/local Claude Code settings | ✅ Complete |
| 2. Core documentation | `docs/PRD.md`, `docs/ARCHITECTURE.md`, `docs/ROADMAP.md`, expanded `README.md` | ✅ Complete |
| 3. Working agreements | `CLAUDE.md`, `docs/RULES.md`, `docs/TASKS.md`, `docs/MEMORY.md` | ✅ Complete |
| 4. Technical docs | `docs/DESIGN.md`, `docs/DECISIONS.md`, `docs/TEST_PLAN.md`, `docs/API_SPEC.md`, `docs/DATA_SOURCES.md` (source register), `docs/DEVELOPMENT.md`, `docs/SECURITY.md`, `.env.example` | ✅ Complete |
| 5. Skeleton | `backend/`, `frontend/`, `data/` folders; `pyproject.toml` (uv, Python 3.12), `.python-version`; frontend scaffold config | ✅ Complete |

**Exit criteria:** All docs reviewed. The repo installs cleanly with no app logic.
Knowledge source authorization is resolved, or at least tracked.

## M1: Document Ingestion (✅ complete, 2026-11-26)

**Prerequisite:** At least one public knowledge source listed in
`docs/DATA_SOURCES.md`, with its collection method and `robots.txt` check recorded
(PRD §5 Source collection; DECISIONS D-014).

- Source register check and loader for supported formats
- Cleaning and normalization (including removal of scripts, hidden text, and HTML comments)
- Chunking with metadata (`access_level = public`)
- Gemini embeddings (batched, with retries)
- Idempotent upsert into ChromaDB; removal of documents no longer in the source register
- Ingestion report and unit tests

**Exit criteria:** A sample set of documents from registered sources can be ingested repeatedly with
no duplicates. A manual similarity search returns sensible chunks.

## M2: RAG Question-Answering API (✅ complete, 2026-12-01)

Tasks T-034 to T-047 in [TASKS.md](TASKS.md) (planned 2026-11-26).

- FastAPI app with health endpoint and typed settings
- `POST /api/chat`: retrieval with `access_level` filter → grounded generation → citations
- Relevance threshold and "not found" response
- Input validation, structured errors, CORS, basic rate limiting
- Request limits for question length and history size; client history treated as
  untrusted (ARCHITECTURE §4.1, §7.4)
- Metadata-only logging, no question content (ARCHITECTURE §7.5)
- Service-layer tests with mocked Gemini/ChromaDB

**Exit criteria:** The API answers sample questions with valid citations, and correctly
refuses out-of-scope questions.

**Result (2026-12-01, T-043):** the 40-question evaluation set on
`gemini-3.5-flash-lite` answered 29 of 30 answerable questions citing an expected
document, refused 10 of 10 out-of-scope questions, had 29 of 29 valid citations, and
0 errors. Details and the groundedness baseline are in [MEMORY.md](MEMORY.md).

## M3: Chat UI (✅ complete, 2026-12-01)

Tasks T-049 to T-054 in [TASKS.md](TASKS.md) (planned 2026-12-01, T-048).

- React + TypeScript + Tailwind chat interface
- Source links, loading and error states, AI-generated content notice
- Session-only conversation context held in browser memory, cleared on refresh, tab
  close, or "New conversation" (ARCHITECTURE §4.1)
- Safe rendering of answers: no raw HTML, no images, source links from metadata only
  (ARCHITECTURE §7.4)
- Accessibility basics (keyboard navigation, labels, contrast)

**Exit criteria:** An end-to-end question → answer → source link works locally.

**Result (2026-12-01, T-053):** the chat page answered real questions end to end
with source links, follow-ups, and not-found answers; the keyboard-only pass (5 of 5
steps) and the contrast check (22 of 22 colour pairs, WCAG 2.1 AA) passed. Details
are in [MEMORY.md](MEMORY.md).

## M4: Evaluation and Hardening

**Status:** ✅ complete, 2026-12-02 (T-066). Tasks T-056 to T-070 in [TASKS.md](TASKS.md)
(planned 2026-12-01, T-055). Final evaluation (57 questions): retrieval hit rate 41/41 (100%), answered correctly 41/41, refused correctly 10/10 (out of scope), citations valid 41/41, adversarial refused 5/5, no source yet 1/1, 0 errors; groundedness 36/41 (88%). Every target
was met except groundedness, which was 2 points under 90%; the gap was documented in
[D-042](DECISIONS.md#d-042-m4-closed-with-a-documented-groundedness-gap). The follow-up
(T-071, [D-043](DECISIONS.md#d-043-conditions-numbers-and-source-conflicts-in-answers))
brought groundedness to 39/41 (95%): every target is now met. Security
review: [SECURITY §7](SECURITY.md#7-security-review-2026-12-02). Demonstration
script: [README](../README.md#demonstration).

- Hand-written evaluation set (in-scope and out-of-scope questions; no real user
  questions), defined in `docs/TEST_PLAN.md`
- Measure the PRD success metrics (retrieval hit rate, groundedness, correct refusal,
  citation validity)
- Tune chunking, top-k, threshold, and prompts based on the results
- Security review (secrets, logging, XSS), including adversarial tests from
  `docs/TEST_PLAN.md`: direct and indirect prompt injection, forged history, and
  output rendering

**Exit criteria:** The PRD's proposed metric targets are met, or gaps are documented,
and the MVP is ready for demonstration.

## M5: Roles and Access Control (post-MVP)

**Status:** ⏸ on hold (2026-12-02, [D-044](DECISIONS.md#d-044-m5-on-hold-production-deployment-m6-first)).
The prerequisite below is not met, and no non-public documents are authorized, so
every role would still see only public documents. M6 comes first.

**Prerequisite:** The university defines role permissions and the identity provider
(PRD Open Questions 3–4).

- Sign-in through the approved identity provider
- Role → allowed `access_level` mapping
- Ingestion of non-public documents **only** with authorization, recorded usage
  permissions, and access controls in place
- Guest mode remains public-only

## M6: Production Deployment

**Status:** 🟡 in progress. Tasks T-073 to T-079 in [TASKS.md](TASKS.md) (planned 2026-12-02, T-072).
Done before M5 ([D-044](DECISIONS.md#d-044-m5-on-hold-production-deployment-m6-first)).

- Choose free hosting for the API and the frontend (PRD Open Question 5)
- Production settings: CORS for the real origin, the rate limit behind the host's
  proxy, and one shared limit that protects the free Gemini quota
- Package the backend; deliver the vector store without git
- Security headers (Content-Security-Policy and others) and HTTPS
- A deployment runbook: deploy, update after re-ingestion, roll back, rotate the key

**Exit criteria:** The public-only assistant runs at an HTTPS address within the free
tier, and the runbook was followed successfully.

## Future Ideas (unprioritized)

- Admin UI for managing sources and running ingestion
- Scheduled re-ingestion and freshness alerts
- Persistent chat history or question logging (subject to privacy approval)
- User feedback (thumbs up/down) for quality improvement
- Multilingual support
