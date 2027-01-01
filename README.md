# KnowledgeOps
AI-powered university knowledge assistant built with Python, Gemini, RAG, ChromaDB, FastAPI, and React.

> **Status:** MVP complete (M1 to M4) and ready for demonstration. Production
> deployment (M6) is in progress. See the [Roadmap](docs/ROADMAP.md).

## What It Does

KnowledgeOps answers questions from the Westcliff University community (Students,
Faculty, University Staff/Admin, and Guests) using **only approved university
documentation**, such as IT, accounts and access, Google Workspace, Microsoft 365, and
My.Westcliff help articles.

- 💬 Ask questions in plain language
- 📎 Every answer cites the official source documents
- 🚫 Says "I don't know" instead of guessing when the documentation doesn't cover it
- 🔒 Built for future role-based access to documents

It uses **Retrieval-Augmented Generation (RAG)**. Public documents are chunked,
embedded with Gemini embeddings, and stored in ChromaDB. For each question, the most
relevant chunks are retrieved and Google Gemini writes an answer grounded in them.

```mermaid
flowchart LR
    Q["Question"] --> E["Embed<br/>(Gemini)"] --> R["Retrieve<br/>(ChromaDB)"] --> G["Generate grounded answer<br/>(Gemini)"] --> A["Answer + sources"]
```

## Tech Stack

| Layer | Technology |
|---|---|
| Backend API | Python 3.12, FastAPI |
| LLM & embeddings | Google Gemini API (`google-genai` SDK), Gemini embeddings |
| Vector store | ChromaDB |
| Frontend | React, TypeScript, Tailwind CSS |
| Python tooling | uv (Python version + dependencies) |

## Documentation

Each topic has one owning document, so information isn't duplicated.

| Document | Owns | Status |
|---|---|---|
| [docs/PRD.md](docs/PRD.md) | Users, MVP scope, out-of-scope, requirements, open questions | ✅ Draft |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | RAG architecture, ingestion and Q&A workflows, security and data authorization | ✅ Draft |
| [docs/ROADMAP.md](docs/ROADMAP.md) | Milestones and phases | ✅ Draft |
| [docs/RULES.md](docs/RULES.md) | Engineering and AI-assistant rules (`CLAUDE.md` links here) | ✅ Created (Phase 3) |
| [docs/TASKS.md](docs/TASKS.md) | Small tasks and their status for the current milestone | ✅ Created (Phase 3) |
| [docs/MEMORY.md](docs/MEMORY.md) | Ongoing project progress, current state, lessons learned | ✅ Created (Phase 3) |
| [docs/DESIGN.md](docs/DESIGN.md) | Detailed design: chunking, retrieval, prompts, conversation limits, UI/UX | ✅ Created (Phase 4) |
| [docs/DECISIONS.md](docs/DECISIONS.md) | Decision log (ADR-style entries) | ✅ Created (Phase 4) |
| [docs/TEST_PLAN.md](docs/TEST_PLAN.md) | Test strategy, evaluation set, adversarial security tests | ✅ Created (Phase 4) |
| [docs/API_SPEC.md](docs/API_SPEC.md) | API contract | ✅ Created (Phase 4) |
| [docs/DATA_SOURCES.md](docs/DATA_SOURCES.md) | Source register: approvals and usage permissions | ✅ Created (Phase 4) |
| [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) | Local setup and commands | ✅ Created (Phase 4) |
| [docs/SECURITY.md](docs/SECURITY.md) | Security procedures (design stays in ARCHITECTURE.md) | ✅ Created (Phase 4) |
| [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) | Deployment runbook: first deployment, updates, rollback, key rotation, taking the site down | ✅ Created (M6) |

## Project Structure

```
KnowledgeOps/
├── backend/        # FastAPI app + ingestion CLI (Python 3.12, uv)
├── frontend/       # React + TypeScript + Tailwind (Vite)
├── docs/           # Project documentation
├── data/           # raw/ and processed/ git-ignored; eval/ fixtures tracked
└── README.md
```

## Prerequisites

- Python **3.12**, managed with [uv](https://docs.astral.sh/uv/) (pinned through
  `backend/.python-version`)
- Node.js (current LTS) and npm
- A Google Gemini API key (kept in a local `.env` file, **never committed**)

## Getting Started

Full instructions and troubleshooting: [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md).

```bash
# 1. Python 3.12 through uv (leaves the system Python alone)
uv python install 3.12

# 2. Local settings: add your own Gemini key to .env (never commit it)
cp .env.example .env

# 3. Backend
cd backend
uv sync
uv run pytest
cd ..

# 4. Frontend
cd frontend
npm ci
cd ..
```

Then ingest the sources once, so the assistant has documents to answer from:
[DEVELOPMENT §6](docs/DEVELOPMENT.md#6-ingestion-planned-available-from-m1).

## Run the Project

After the setup above, use two terminals, both starting from the repository root.

**Terminal 1: backend**

```bash
cd backend
uv run uvicorn app.main:app --reload --port 8000
```

**Terminal 2: frontend**

```bash
cd frontend
npm run dev
```

Open `http://localhost:5173`. Press `Ctrl + C` in each terminal to stop.
API details: [docs/API_SPEC.md](docs/API_SPEC.md).

## Demonstration

A five-minute walk-through of the MVP. Before you start, ingest the sources once
([DEVELOPMENT §6](docs/DEVELOPMENT.md#6-ingestion-planned-available-from-m1)) and
check that `.env` has your Gemini key and `RAG_MIN_RELEVANCE=0.65`.

1. **Start both parts** (two terminals):
   ```bash
   cd backend && uv run uvicorn app.main:app --port 8000
   cd frontend && npm run dev
   ```
   Open `http://localhost:5173`.
2. **A how-to question:** *"How do I get my school email working on my iPhone?"*
   Show the numbered steps, the `[1]` citations, and the **Sources** link to the
   original article, which is the only clickable link. Point out the time inside the
   message and how long the answer took.
3. **A follow-up:** *"What about on an Android phone?"* The assistant uses the
   earlier question to understand "what about" and answers from the Android article.
4. **A question it must refuse:** *"What's my GPA?"* The assistant has no student
   records and says it couldn't find this in the approved documentation, instead of
   guessing.

What to say about it: answers come only from public Westcliff help articles and
programme pages; every answer cites its sources; questions and answers are never
stored or logged; and refreshing the page starts a new conversation. Evaluation
results are in [docs/TEST_PLAN.md](docs/TEST_PLAN.md#4-evaluation-set-m4).

## Data and Privacy

- Only **publicly accessible** Westcliff University documentation (readable without
  signing in) is used, collected according to `robots.txt` and listed in the source
  register ([D-014](docs/DECISIONS.md#d-014-public-sources-may-be-collected-without-approval)).
- The MVP does not log the content of questions or answers. Conversation history
  exists only in the open browser tab and clears on refresh or tab close.
- Private student records and personally identifiable information (PII) are **never**
  ingested. The only exception is narrow: officially published professional contact
  details from registered sources, as defined in
  [RULES R4](docs/RULES.md#1-non-negotiable-rules).
- Restricted or internal-only documents are a separate category. They are not
  ingested unless there is explicit authorization **and** access controls are in place
  (planned after the MVP).
- Source documents (`data/raw/`), processed source artifacts (`data/processed/`), and
  the vector database (`chroma_db/`) are git-ignored. Approved hand-written evaluation
  fixtures (`data/eval/`) are tracked.
- Answers are AI-generated. Always confirm important information with the official
  source.

## Development Approach

This project follows a **documentation-first, small-task** workflow: requirements and
design are documented and reviewed before implementation, and every behaviour or
architecture change updates the relevant document. AI-assisted development uses
Claude Code, with project rules in `CLAUDE.md` and `docs/RULES.md` (Phase 3).

## License

Private repository. All rights reserved. No license has been granted.
