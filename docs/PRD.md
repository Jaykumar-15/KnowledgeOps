# Product Requirements Document (PRD)

| | |
|---|---|
| **Product** | KnowledgeOps: AI-powered university knowledge assistant |
| **Status** | Draft v0.2 (Phase 2: Core Documentation) |
| **Last updated** | 2027-01-01 |
| **Related docs** | [ARCHITECTURE.md](ARCHITECTURE.md) · [ROADMAP.md](ROADMAP.md) |

---

## 1. Overview

KnowledgeOps is a question-answering assistant for the Westcliff University community.
It uses Retrieval-Augmented Generation (RAG): it finds the relevant passages in approved
university documentation, and Google Gemini writes an answer from them. Every answer
cites its sources.

The MVP covers self-service technical and account support content, such as IT articles,
accounts and access, Google Workspace, Microsoft 365, and My.Westcliff instructions.

## 2. Problem Statement

University help content is spread across several knowledge-base sections and systems.
Users often:

- don't know which article or portal answers their question,
- search with different words than the articles use,
- open support tickets for questions the documentation already answers.

A conversational assistant that answers in plain language and links to the official
article can shorten the time to an answer and reduce repeat support questions.

> **Note:** No baseline metrics (ticket volumes, search success rates) have been provided
> for this project. Any impact claims need real data, which is tracked in
> [Open Questions](#12-open-questions).

## 3. Goals and Non-Goals

### Goals (MVP)

1. Answer natural-language questions using **only** approved university documentation.
2. **Cite sources** (document title and link) for every answer, so users can check them.
3. **Say "I don't know"** when the documentation doesn't contain the answer, instead of
   guessing.
4. Provide a simple, accessible web chat interface.
5. Provide a repeatable, auditable **ingestion pipeline** for approved documents.
6. Lay the groundwork (document metadata) for **role-based access** later, without
   building it yet.

### Non-Goals (MVP)

- Replacing human support staff or the official support ticket process.
- Taking actions on behalf of users (for example, resetting passwords or changing
  account settings).
- Accessing private student records, grades, financial data, or any personal information.
- Answering from general internet knowledge outside the approved corpus.

## 4. Target Users and Roles

The system is designed for four user groups. **In the MVP, every group sees the same
public corpus.** Role-based access is a planned later feature (see
[ROADMAP.md](ROADMAP.md), Milestone M5).

| User group | Typical needs | MVP access | Future access (planned) |
|---|---|---|---|
| **Students** | Logging in to My.Westcliff, email (Google Workspace / Microsoft 365), account and password help, IT troubleshooting | Public documents | Public + student-audience documents |
| **Faculty** | Teaching tools, account access, Microsoft 365 / Google Workspace usage | Public documents | Public + faculty-audience documents |
| **University Staff / Admin** | Internal procedures, plus managing the knowledge base | Public documents; run ingestion via CLI (developer-operated) | Public + staff documents; admin UI for managing sources and ingestion |
| **Guests** | General, publicly available information | Public documents | Public documents only |

> **Note:** The actual permission levels for each group, and which documents each group
> may see, are **not defined yet**. They need to come from Westcliff University and are
> not assumed here.

## 5. Knowledge Sources

### In scope (MVP)

Only **publicly accessible** Westcliff University documentation (readable without
signing in). Candidate sources:

- Westcliff Services Portal Knowledge Base
- Information Technology articles
- Accounts and Access documentation
- Google Workspace documentation
- Microsoft 365 documentation
- My.Westcliff instructions
- Other public university documentation (each new source is listed in the source
  register before ingestion)

### Source collection

Public sources may be collected without approval
([RULES R3](RULES.md#1-non-negotiable-rules),
[DECISIONS D-014](DECISIONS.md#d-014-public-sources-may-be-collected-without-approval)).
Before a source is ingested:

1. Its content is readable without signing in.
2. The site's `robots.txt` allows the paths collected, and the crawler follows its
   `Crawl-delay`.
3. The source is listed in the source register (`docs/DATA_SOURCES.md`) with its
   location, collection method, and date collected.

This project rule does not grant rights from the university; the site's terms of use
still apply.

### Prohibited

- Private student records and personally identifiable information (PII). This
  prohibition is permanent. [RULES.md R4](RULES.md#1-non-negotiable-rules) is the
  authoritative rule, including its narrow exception for officially published
  professional contact details.
- Restricted or internal-only university documents, unless authorization **and**
  access controls are in place
- Any content whose use the university has not authorized

> **Note:** How documents are collected (manual export, provided files, or automated
> retrieval) and the terms that apply to each source have **not been decided yet**. No
> automated collection will run until this is approved. See
> [Open Questions](#12-open-questions).

## 6. User Stories (MVP)

| ID | As a… | I want to… | So that… |
|---|---|---|---|
| US-1 | Student | ask "How do I reset my My.Westcliff password?" in plain language | I get step-by-step guidance without searching several pages |
| US-2 | Faculty member | ask how to access a Microsoft 365 or Google Workspace feature | I can solve it myself without opening a ticket |
| US-3 | Any user | see which official article each answer came from | I can check the answer and read more |
| US-4 | Any user | be told clearly when the assistant doesn't know | I'm not misled and know to contact support |
| US-5 | Guest | ask general questions without signing in | I can find public information easily |
| US-6 | Staff / developer | add or refresh approved documents through a repeatable process | the assistant stays current and auditable |

## 7. MVP Scope

### Included

| Area | Capability |
|---|---|
| **Ingestion** | CLI pipeline: load approved documents → clean → chunk → embed (Gemini embeddings) → store in ChromaDB with metadata |
| **Metadata** | Every chunk stores its source title, source URL/path, category, ingestion date, and an `access_level` (always `public` in the MVP) |
| **Question answering** | API endpoint that retrieves relevant chunks and generates a grounded answer with Gemini |
| **Citations** | Each answer lists the source documents it used |
| **Fallback** | A clear "I couldn't find this in the approved documentation" response when retrieval finds nothing relevant |
| **Chat UI** | React + TypeScript + Tailwind single-page chat with source links |
| **Session context** | Follow-up questions within one open browser tab. History is held in browser memory only, sent with each request (recent turns only), and never stored on the server. It clears on refresh, tab close, or "New conversation". See [ARCHITECTURE.md §4.1](ARCHITECTURE.md#41-session-only-conversation-context-mvp). |
| **Health** | API health-check endpoint |
| **Evaluation** | A small, hand-written question/answer set to measure retrieval and answer quality |

### Out of Scope (MVP)

| Feature | Reason / planned milestone |
|---|---|
| User authentication / SSO | Needs university identity integration (M5) |
| Role-based document access | Needs auth and approved permission rules (M5) |
| Persistent chat history or user accounts | Privacy review required (future) |
| Admin web UI for ingestion | CLI is enough for MVP (future) |
| Automated scheduled re-ingestion | Manual re-ingestion for MVP (future) |
| Ingesting restricted or internal-only documents | Prohibited until authorization and access controls exist (M5). Private student records and PII remain permanently prohibited, subject only to the narrow exception in [RULES R4](RULES.md#1-non-negotiable-rules) |
| Actions in university systems (tickets, password resets) | Not a goal; no integrations approved |
| Integrations with university systems (LMS, SIS, ticketing) | None approved |
| Multilingual support | Future consideration |
| Mobile apps | Web only |
| Production deployment / hosting | Hosting target not decided (see Open Questions) |

## 8. Functional Requirements

| ID | Requirement |
|---|---|
| FR-1 | The system shall ingest documents only from sources with a complete approval entry (approval and usage permissions) in the source register. |
| FR-2 | The system shall split documents into chunks and store their embeddings with metadata in ChromaDB. |
| FR-3 | Re-ingesting the same document shall update it, not create duplicates (idempotent ingestion). |
| FR-4 | The API shall accept a user question and return an answer, its sources, and a status (answered / not found). |
| FR-5 | Answers shall be generated only from retrieved document content. |
| FR-6 | If no retrieved content is relevant enough, the system shall return a "not found" response with a suggestion to contact support. |
| FR-7 | Retrieval shall filter by `access_level`, even though only `public` exists in the MVP. |
| FR-8 | The UI shall show answers with clickable source links and a visible "AI-generated, verify with the official source" notice. |
| FR-9 | The API shall validate input (for example, a maximum question length) and return structured errors. |

## 9. Non-Functional Requirements

| Category | Requirement |
|---|---|
| **Accuracy** | Prefer "not found" over an unsupported answer. Answers must match their cited sources. |
| **Performance** | Target a first response in under ~5 seconds for typical questions in local development (to be measured, not guaranteed). |
| **Security** | API keys only in environment variables, never in code or git. Treat document content as untrusted input to the LLM (prompt-injection awareness). |
| **Privacy** | No private student records or PII in the corpus, except the narrow exception for officially published professional contact details in [RULES R4](RULES.md#1-non-negotiable-rules). **The MVP does not log or store the content of user questions or answers.** Operational logs contain metadata only (see [ARCHITECTURE.md §7.5](ARCHITECTURE.md#75-logging-and-privacy-mvp-default)). Logging content needs privacy approval first. Questions are sent to the Gemini API, so Google's applicable API terms are part of that review. |
| **Accessibility** | The UI should aim for WCAG 2.1 AA (keyboard navigation, contrast, screen-reader labels). |
| **Maintainability** | Documentation-first: changes to behaviour or architecture update the docs or add an entry to `docs/DECISIONS.md`. Typed Python and strict TypeScript. |
| **Cost** | Gemini API usage must be bounded (limits on context size and request rate). |
| **Portability** | Runs locally with Python 3.12 (uv) and Node.js. No cloud services required except the Gemini API. |

## 10. Success Metrics (MVP)

Measured on the hand-written evaluation set (see [ROADMAP.md](ROADMAP.md), Milestone M4).
Target values were confirmed as **final** on 2026-12-01, after the first baseline met
them ([D-032](DECISIONS.md#d-032-prd-metric-targets-confirmed-as-final)).

| Metric | Definition | Target |
|---|---|---|
| Retrieval hit rate | % of questions where a correct source is in the top-k results | ≥ 85% |
| Groundedness | % of answers fully supported by the cited sources (manual review) | ≥ 90% |
| Correct refusal | % of out-of-scope questions answered with "not found" | ≥ 90% |
| Citation validity | % of cited sources that exist and are relevant | 100% |

## 11. Risks and Constraints

| Risk | Mitigation |
|---|---|
| Hallucinated or wrong answers | Grounded prompting, relevance threshold, citations, "not found" fallback, evaluation set |
| Outdated documentation | Ingestion date on each chunk, documented re-ingestion process |
| Unauthorized content ingested | Public (no sign-in) content only, source register, review before ingestion, no PII rule |
| Prompt injection (user input, documents, or chat history) | Layered controls in [ARCHITECTURE.md §7.4](ARCHITECTURE.md#74-llm-security-prompt-injection-and-output-handling): no tools or actions, nothing secret in prompts, delimited untrusted context, server-checked citations, safe rendering |
| API key exposure | `.env` git-ignored, `.env.example` only, key restricted and rotated if exposed. Claude Code deny rules are an extra safeguard only, not a security boundary ([ARCHITECTURE.md §7.3](ARCHITECTURE.md#73-application-security)) |
| Gemini API cost or quota | Context limits, rate limiting, configurable models |
| Unclear source usage rights | Public content only, `robots.txt` and `Crawl-delay` followed, sources listed in the register; collected data deleted if the university objects (D-014) |
| Privacy of user questions | Question content not logged in the MVP. Gemini API data terms reviewed (Open Question 9) |

## 12. Open Questions

1. **Authorization:** Who at Westcliff University approves knowledge sources and grants
   usage permissions (collection, storage, embedding, reuse in AI-generated answers),
   and is written approval required? *Resolved for public content by
   [D-014](DECISIONS.md#d-014-public-sources-may-be-collected-without-approval) (no
   approval needed); still open for non-public content (M5).*
2. **Collection method:** Will documents be provided as files or exported manually, or
   is automated retrieval from the Services Portal allowed? Which terms of use apply?
   *Resolved by D-014: crawling public pages per `robots.txt` (2026-11-23).*
3. **Roles:** Which document categories should each user group (Students, Faculty,
   Staff/Admin, Guests) be able to access in the future?
4. **Identity:** Which identity provider would be used for future sign-in (for example,
   Google Workspace or Microsoft 365 SSO)?
5. **Hosting:** Where will the MVP be demonstrated or deployed (local only, or a
   university or cloud environment)? **Resolved 2026-12-03:** the frontend on
   Cloudflare Pages
   ([D-045](DECISIONS.md#d-045-hosting-koyeb-free-for-the-api-cloudflare-pages-for-the-frontend));
   **2027-01-01:** the API on Railway's Free plan instead of Koyeb
   ([D-051](DECISIONS.md#d-051-api-host-railway-free-uploaded-from-a-clean-folder)).
6. **Logging:** The MVP does not log question content. Is logging it ever permitted
   (for example, for quality evaluation), and under what conditions and retention?
7. **Branding:** May the UI use Westcliff University's name or branding?
8. **Support handoff:** What official support contact or link should the "not found"
   response point users to?
9. **Third-party processing:** Which Gemini API terms or tier are acceptable for sending
   user questions and university content to Google (data use and retention can differ
   between tiers)? **Resolved 2026-11-25:** free tier only
   ([D-020](DECISIONS.md#d-020-gemini-api-free-tier-only)).
10. **Minimum age:** The Gemini API Additional Terms (checked 2026-11-20) require that
    API clients are not directed at, or likely to be accessed by, people under 18.
    Could anyone under 18 (for example, dual-enrollment students) use the assistant,
    and if so, what is required?
