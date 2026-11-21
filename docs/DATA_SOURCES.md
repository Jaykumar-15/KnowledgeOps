# Data Sources (Source Register)

| | |
|---|---|
| **Status** | Living document (created in Phase 4, T-010) |
| **Last updated** | 2026-11-20 |
| **Related docs** | [PRD.md](PRD.md) · [RULES.md](RULES.md) · [DECISIONS.md](DECISIONS.md) · [ARCHITECTURE.md](ARCHITECTURE.md) |

The source register is the **gate for ingestion**. A source is ingested only when its
entry below is complete and its status is **Approved**
([RULES R3](RULES.md#1-non-negotiable-rules),
[DECISIONS D-011](DECISIONS.md#d-011-source-approval-and-usage-permissions-before-ingestion),
[PRD §5](PRD.md#5-knowledge-sources)). Being publicly accessible is **not** permission
to collect, store, embed, or reuse university content.

> **Current state (2026-11-20):** No source is approved. All sources are
> **Candidates**. Approval is tracked in TASKS.md as T-021 (blocks M1 with real data).

---

## 1. How to Use This Register

**Statuses:**

| Status | Meaning | May be ingested? |
|---|---|---|
| Candidate | Named as a possible source; no approval requested yet | No |
| Requested | Approval has been asked for; waiting for an answer | No |
| Approved | Approved by an authorized person, with usage permissions recorded below | **Yes**, within the recorded permissions |
| Rejected | Approval was refused | No |
| Withdrawn | Approval was removed after being given | No; its chunks are removed on the next ingestion run ([ARCHITECTURE §3](ARCHITECTURE.md#3-document-ingestion-workflow)) |

**Rules:**
- Only the project owner changes a status, and only based on a real answer from the
  university. Never mark a source Approved without recorded approval
  ([RULES R10](RULES.md#1-non-negotiable-rules)).
- Every field in the entry template must be filled in before a source becomes
  Approved. Write "Unknown" rather than guessing.
- Keep approval evidence (for example, the approval email) **outside the repository**.
  Record only where it is kept.
- Record the approver by role (for example, "IT Services knowledge base owner"). A name
  may be added only if it is an officially published professional contact
  ([RULES R4](RULES.md#1-non-negotiable-rules)) and the person agrees.
- Permissions apply only to what is recorded. Anything not listed is not permitted.
- Re-check each Approved source by its review date.

## 2. Register Summary

Candidate sources come from [PRD §5](PRD.md#5-knowledge-sources). Locations will be
recorded as provided by the university; they are not guessed.

| ID | Source | Category | Status |
|---|---|---|---|
| S-001 | Westcliff Services Portal Knowledge Base | Several (see S-002 to S-006) | Candidate |
| S-002 | Information Technology articles | `it` | Candidate |
| S-003 | Accounts and Access documentation | `accounts-access` | Candidate |
| S-004 | Google Workspace documentation | `google-workspace` | Candidate |
| S-005 | Microsoft 365 documentation | `microsoft-365` | Candidate |
| S-006 | My.Westcliff instructions | `my-westcliff` | Candidate |

Categories match the `category` chunk metadata in
[ARCHITECTURE §3](ARCHITECTURE.md#chunk-metadata-schema-proposed). How S-001 relates to
S-002 to S-006 (one portal or separate sources) is confirmed when approval is requested.

## 3. Entry Template

Copy this block for each source into [§4](#4-source-entries).

```markdown
### S-00X: <source name>

**Status:** Candidate | Requested | Approved | Rejected | Withdrawn
**Last reviewed:** YYYY-MM-DD

**Source**
- Location: <URL or path, as provided by the university>
- Owning department: <for example, IT Services>
- Category: <it | accounts-access | google-workspace | microsoft-365 | my-westcliff>
- Access level: public  (only `public` in the MVP)

**Approval**
- Approved by (role): <role>
- Date approved: YYYY-MM-DD
- Evidence kept at: <where the approval record is stored, outside the repo>

**Usage permissions** (Yes / No / Unknown)
- Collect: <Yes/No>, method: <provided export | API | manual download | crawling>
- Store locally (data/raw/, data/processed/): <Yes/No>
- Create embeddings and store them in ChromaDB: <Yes/No>
- Show excerpts in AI-generated answers: <Yes/No>
- Link to the original document: <Yes/No>
- Conditions or restrictions: <for example, attribution, scope limits>
- Review or expiry date: YYYY-MM-DD

**Content check** (RULES R4)
- No private student records or PII: <confirmed by / date>
- Only R4-permitted professional contact details, if any: <Yes/No/Not applicable>
- Not restricted or internal-only: <confirmed by / date>

**Refresh**
- How often the content changes: <unknown | weekly | monthly | …>
- Re-ingestion plan: <for example, monthly manual export>

**Notes**
- <open questions, history of status changes>
```

## 4. Source Entries

### S-001: Westcliff Services Portal Knowledge Base

**Status:** Candidate · **Last reviewed:** 2026-11-20

- **Location:** To be provided by the university.
- **Approval:** Not requested yet (T-021,
  [PRD Open Questions 1–2](PRD.md#12-open-questions)).
- **Usage permissions:** None recorded. **Not permitted** until approved.
- **Notes:** Collection method (export, API, manual download, or crawling) is undecided
  and must be part of the approval. Data collection is parked until Phases 4–5 are
  complete (owner, 2026-11-20).

### S-002 to S-006

**Status:** Candidate · **Last reviewed:** 2026-11-20

No details recorded yet. A full entry is created from the template when approval is
requested.

## 5. Sample Documents for Development

Until a source is approved, development and testing use **hand-written sample
articles** (for example, a fictional "How to reset your password" article).

- They are not university content, so they need no register entry.
- They **must not copy Westcliff text**, and must not contain real names, emails, or
  any personal information.
- They are labelled as samples so they can never be mistaken for official content.
- Where they are stored is decided later (`DESIGN.md` or Phase 5).
