# Data Sources (Source Register)

| | |
|---|---|
| **Status** | Living document (created in Phase 4, T-010; revised for D-014, T-023) |
| **Last updated** | 2026-12-02 |
| **Related docs** | [PRD.md](PRD.md) · [RULES.md](RULES.md) · [DECISIONS.md](DECISIONS.md) · [ARCHITECTURE.md](ARCHITECTURE.md) |

The source register is the **list of sources collected** for the knowledge base, so
it is always known what is in the index. It is a record, not an approval gate:
publicly accessible content (readable without signing in) may be collected without
approval ([RULES R3](RULES.md#1-non-negotiable-rules),
[DECISIONS D-014](DECISIONS.md#d-014-public-sources-may-be-collected-without-approval),
[PRD §5](PRD.md#5-knowledge-sources)). The site's `robots.txt` and `Crawl-delay` are
always followed, and [RULES R4](RULES.md#1-non-negotiable-rules) (no PII, no
restricted content) still applies.

> **Current state (2026-11-23):** S-001 is ready to collect (public, `robots.txt`
> checked). S-002 to S-006 are Candidates; S-002 to S-006 may be categories inside
> S-001 (to be confirmed when S-001 is collected).

---

## 1. How to Use This Register

**Statuses:**

| Status | Meaning | May be ingested? |
|---|---|---|
| Candidate | Named as a possible source; not checked or collected yet | Yes, once the entry is filled in and the checks below pass |
| Collected | Collected; entry records location, method, and date | **Yes** |
| Removed | Taken out (for example, the university objected, or the content is no longer public); its chunks are removed on the next ingestion run ([ARCHITECTURE §3](ARCHITECTURE.md#3-document-ingestion-workflow)) | No |

**Before collecting a source:**
- Its content is readable **without signing in**. Pages behind a login are not
  collected.
- `robots.txt` allows the paths to be collected; record the date it was checked.
- The crawler waits at least the `Crawl-delay` between requests and sends an honest
  User-Agent.
- Write "Unknown" rather than guessing ([RULES R10](RULES.md#1-non-negotiable-rules)).

## 2. Register Summary

| ID | Source | Category | Status |
|---|---|---|---|
| S-001 | Westcliff Services Portal Knowledge Base | Several (see S-002 to S-006) | Collected |
| S-002 | Information Technology articles | n/a (see note) | Candidate |
| S-003 | Accounts and Access documentation | n/a (see note) | Candidate |
| S-004 | Google Workspace documentation | n/a (see note) | Candidate |
| S-005 | Microsoft 365 documentation | n/a (see note) | Candidate |
| S-006 | My.Westcliff instructions | n/a (see note) | Candidate |
| S-007 | Westcliff programme pages | Programmes (business, education, technology and engineering) | Collected |

The `category` chunk metadata
([ARCHITECTURE §3](ARCHITECTURE.md#chunk-metadata-schema-proposed)) is the slug of the
portal's top-level category, for example `information-technology` or `uncategorized`
([DESIGN §1](DESIGN.md#1-document-preparation), D-016). The per-source categories first
proposed for S-002 to S-006 (`it`, `accounts-access`, …) no longer apply. How S-001 relates to
S-002 to S-006 (one portal or separate sources) is confirmed when S-001 is collected.

## 3. Entry Template

Copy this block for each source into [§4](#4-source-entries).

```markdown
### S-00X: <source name>

**Status:** Candidate | Collected | Removed
**Last reviewed:** YYYY-MM-DD

**Source**
- Location: <URL>
- Owning department: <for example, IT Services, or Unknown>
- Category: <top-level category slug, for example information-technology>
- Access level: public  (only `public` in the MVP; no sign-in required)

**Collection**
- Method: <crawling | manual download | provided export | API>
- robots.txt: <allowed paths, Crawl-delay; date checked>
- Date collected: YYYY-MM-DD
- Number of documents: <n>

**Content check** (RULES R4)
- No private student records or PII: <checked by / date>
- Only R4-permitted professional contact details, if any: <Yes/No/Not applicable>
- Not restricted or internal-only: <checked by / date>

**Refresh**
- How often the content changes: <unknown | weekly | monthly | …>
- Re-collection plan: <for example, monthly re-crawl>

**Notes**
- <open questions, history of status changes>
```

## 4. Source Entries

### S-001: Westcliff Services Portal Knowledge Base

**Status:** Collected · **Last reviewed:** 2026-11-24

**Source**
- Location: `https://services.westcliff.edu/TDClient/48/Portal/KB/`
- Owning department: Unknown
- Category: several (11 top-level KB categories, with subcategories)
- Access level: public (articles readable without signing in, checked 2026-11-23)

**Collection**
- Method: crawling the article HTML pages (the portal has no public data API)
- robots.txt (checked 2026-11-23): `Allow: /TDClient/*`, `Disallow: /` for
  everything else, `Crawl-delay: 5`
- URL patterns: categories `/KB/Category/<ID>/<name>`, articles
  `/KB/Article/<ID>/<title>`
- Known limitation: `/KB/PopularArticles` and `/KB/RecentArticles` redirect to the
  sign-in page, so they are not used. Articles outside every category (for example
  article 747) are found only if a public page, such as the KB home sidebar, links
  to them. Any page that redirects (usually to sign-in) is skipped.
- Date collected: 2026-11-24 · Number of documents: 113 articles (24 pages visited,
  about 12 minutes; command `uv run python -m app.crawl`, T-024)

**Content check** (RULES R4)
- Not done yet; runs during ingestion.

**Notes**
- 2026-11-20: Candidate; collection parked until Phases 4–5 were complete.
- 2026-11-23: Approval requirement removed (D-014); URL patterns and `robots.txt`
  recorded.
- 2026-11-24: Collected (T-024). Articles per top-level category: Information
  Technology 24, International Affairs 23, Registrar 17, Alumni Affairs and Career
  Services 13, Student Services 12, Military / Veterans 7, Student Accounts 6,
  Student Life 5, Financial Aid 3, Learning Technologies 2, no category 1. The
  Learning Experience Design (LXD) Team category had no public articles.

### S-002 to S-006

**Status:** Candidate · **Last reviewed:** 2026-11-23

No details recorded yet. These may be categories inside S-001; confirmed when S-001
is collected.

### S-007: Westcliff programme pages

**Status:** Collected · **Last reviewed:** 2026-12-02

**Source**
- Location: the pages listed in `https://www.westcliff.edu/programs-sitemap.xml`,
  all under `https://www.westcliff.edu/academics/<college>/<programme>/`
- Owning department: Unknown
- Category: the college slug from the URL (`college-of-business`,
  `college-of-education`, `college-of-technology-engineering`)
- Access level: public (pages readable without signing in, checked 2026-12-02)

**Collection**
- Method: crawling the HTML pages listed in the programme sitemap; links inside the
  pages are not followed (command `uv run python -m app.crawl_programs`, T-060)
- robots.txt (checked 2026-12-02): `/academics/` allowed except
  `/academics/college-of-nursing/bsn/` (not in the sitemap); `/wp-` disallowed
  except `/wp-content/uploads/`; no `Crawl-delay`, so the crawler's 5-second minimum
  applies. User-Agent `KnowledgeOps-programs-crawler/0.1 (student project)`
- Date collected: 2026-12-02 · Number of documents: 53 pages (college of business
  20, education 17, technology and engineering 16), about 6 minutes, no errors or
  skipped pages
- Content: programme overview, admission requirements, graduation requirements
  (credit hours, GPA), duration, practical learning. Pages also carry site menus
  and footers, removed when cleaned (T-067)
- Ingested 2026-12-02 (T-067): 53 documents, 218 chunks, `doc_id` `prog-<slug>`

**Content check** (RULES R4)
- No private student records or PII: PII check run 2026-12-02 (T-067); 50 pages
  without findings marked clean, owner decision.
- Only R4-permitted professional contact details: Yes, 3 pages, marked permitted
  by the owner ("official office contact"): a university WhatsApp line, the Career
  Services email, and the REAL programme's phone and email. No personal contacts.
- Not restricted or internal-only: public pages, no sign-in (checked 2026-12-02).

**Refresh**
- How often the content changes: unknown; requirements can change by catalogue
  year
- Re-collection plan: re-crawl before a demonstration or when the catalogue year
  changes (the crawler skips pages already saved, so remove the folder first)

**Notes**
- 2026-12-02: Found and collected for M4 (T-060) because the index had no
  programme requirements (evaluation Q049, Q050). The university catalogue PDF
  (for example the 2024–25 edition under `/wp-content/uploads/`) was considered
  and left for the backlog: one large yearly file needing a PDF reader dependency.

## 5. Sample Documents for Development

Unit tests and early development use **hand-written sample
articles** (for example, a fictional "How to reset your password" article).

- They are not university content, so they need no register entry.
- They **must not copy Westcliff text**, and must not contain real names, emails, or
  any personal information.
- They are labelled as samples so they can never be mistaken for official content.
- Where they are stored is decided later (`DESIGN.md` or Phase 5).
