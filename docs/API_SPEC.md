# API Specification

| | |
|---|---|
| **Status** | Draft v0.2 (v0.1 Phase 4, T-009; validation details T-035) |
| **Last updated** | 2027-01-01 |
| **Related docs** | [ARCHITECTURE.md](ARCHITECTURE.md) · [DESIGN.md](DESIGN.md) · [RULES.md](RULES.md) |

The contract between the frontend (React) and the backend (FastAPI). The backend's
Pydantic models and the frontend's TypeScript types must match this document
([RULES §5](RULES.md#5-python-backend), [RULES §6](RULES.md#6-typescript--react-frontend)).
A change to the API updates this document in the same change
([RULES §2.3](RULES.md#2-documentation-first)).

---

## 1. General Rules

| Topic | Rule |
|---|---|
| Base path | `/api`. No version number in the MVP: frontend and backend are in the same repository and change together. |
| Format | JSON in and out (`Content-Type: application/json`). Text is UTF-8. |
| Request ID | Every response has an `X-Request-ID` header, and JSON bodies include `request_id`. It lets a problem be traced **without logging content** ([ARCHITECTURE §7.5](ARCHITECTURE.md#75-logging-and-privacy-mvp-default)). |
| Authentication | None in the MVP: all content is public. Sign-in comes in M5 ([ROADMAP](ROADMAP.md#m5-roles-and-access-control-post-mvp)). |
| CORS | Only the origins in `CORS_ALLOWED_ORIGINS`; only `GET` and `POST`; no credentials (no cookies). |
| Streaming | **None in the MVP.** The answer is returned in one response, so citations are checked before the user sees anything ([DESIGN §6](DESIGN.md#6-citations-and-response-status)). |
| Privacy | Responses, including errors, never echo the question or history back. Request and response bodies are never logged ([RULES R5](RULES.md#1-non-negotiable-rules)). |

## 2. `GET /api/health`

Checks that the server is running. It does **not** call Gemini (no cost) and reveals no
configuration. The chat page calls it once when it opens, to wake a sleeping host
([DESIGN §10.2](DESIGN.md#102-states), T-084).

**Response `200`:**

```json
{ "status": "ok" }
```

## 3. `POST /api/chat`

Answers one question, using optional conversation history from the current browser
session ([ARCHITECTURE §4.1](ARCHITECTURE.md#41-session-only-conversation-context-mvp)).

### 3.1 Request

```json
{
  "question": "How do I reset my password?",
  "history": [
    { "role": "user", "content": "How do I sign in to Microsoft 365?" },
    { "role": "assistant", "content": "1. Go to the sign-in page ... [1]" }
  ]
}
```

| Field | Type | Rules |
|---|---|---|
| `question` | string | Required. 1 to 1,000 characters after trimming leading and trailing spaces (`CHAT_MAX_QUESTION_CHARS`). |
| `history` | array of turns | Optional; defaults to `[]`. At most 6 turns (`CHAT_MAX_HISTORY_TURNS`) and 6,000 characters in total across all `content` values (`CHAT_MAX_HISTORY_CHARS`). Oldest first. |
| `history[].role` | string | `"user"` or `"assistant"` only. Any other value (including `"system"`) is rejected. |
| `history[].content` | string | Required, not empty or only whitespace. |

- Unknown fields anywhere in the body are rejected.
- Values are not converted: a number or `null` where a string or array is expected
  is `invalid_type`.
- **Lengths are counted in Unicode code points** (Python `len`). JavaScript's
  `string.length` counts UTF-16 units, so an emoji counts 2 there and 1 here; the
  frontend must count code points (for example `[...text].length`) to match.
- History is untrusted input: it gives conversational context only, is never cited, and
  never affects authorization ([DESIGN §5](DESIGN.md#5-prompt)).
- The request body may be at most **32 KB**.

### 3.2 Response `200`

**Answered:**

```json
{
  "status": "answered",
  "answer": "1. Open the password reset page.\n2. Follow the steps to verify your account. [1]",
  "sources": [
    { "title": "Reset your password", "url": "https://example.invalid/reset-password" }
  ],
  "support_url": null,
  "request_id": "6f1c2a9e-4b7d-4c1a-9a53-2d8e0f6b1c47"
}
```

**Not found:**

```json
{
  "status": "not_found",
  "answer": "I couldn't find this in the approved university documentation. Please check the official university resources or contact the relevant support team.",
  "sources": [],
  "support_url": null,
  "request_id": "0b9d4e1f-2c3a-4f6b-8e7d-5a1c9b2e3f40"
}
```

(The URLs and IDs above are placeholders.)

| Field | Type | Meaning |
|---|---|---|
| `status` | `"answered"` \| `"not_found"` | Outcome ([DESIGN §6](DESIGN.md#6-citations-and-response-status)). |
| `answer` | string | For `answered`: the answer as simple Markdown with `[n]` citations. For `not_found`: the fixed message ([DESIGN §9](DESIGN.md#9-not-found-response)). The frontend renders it safely ([DESIGN §10.3](DESIGN.md#103-rendering-and-accessibility)). |
| `sources` | array | Cited documents, in order of first citation. Empty for `not_found`. |
| `sources[].title` | string | Document title from chunk metadata. |
| `sources[].url` | string \| null | Source link from chunk metadata (never from model text). `null` if the source has no public link; the frontend then shows the title without a link. |
| `support_url` | string \| null | Official support link (`SUPPORT_URL`), included only for `not_found`; `null` until the university provides one. |
| `request_id` | string | Same value as the `X-Request-ID` header. |

## 4. Errors

All errors, on every endpoint, use one format:

```json
{
  "error": {
    "code": "validation_error",
    "message": "The question is too long.",
    "details": [{ "field": "question", "reason": "too_long" }],
    "request_id": "3e7a1d2c-9b4f-4e6a-8c1d-7f2b5a9e0d13"
  }
}
```

| Field | Meaning |
|---|---|
| `code` | Machine-readable error code (table below). |
| `message` | Short, user-safe text. No technical details, stack traces, or input values. |
| `details` | Optional; only for `validation_error`. Names the field and the reason, **never the value**. |
| `request_id` | For tracing. |

| HTTP | `code` | When |
|---|---|---|
| 404 | `endpoint_not_found` | Unknown path |
| 405 | `method_not_allowed` | Wrong HTTP method |
| 413 | `request_too_large` | Body larger than 32 KB |
| 415 | `unsupported_media_type` | Body is not `application/json` |
| 422 | `validation_error` | Input breaks a rule in §3.1 |
| 429 | `rate_limited` | Rate limit exceeded (§5); includes a `Retry-After` header in seconds |
| 500 | `internal_error` | Unexpected server error |
| 502 | `upstream_error` | Gemini returned an error, a blocked response, or an answer cut off at the output limit |
| 503 | `service_busy` | The shared limit for all clients is reached (§5, T-075), or Gemini's free-tier quota is used up for now (HTTP 429 after retries, [D-024](DECISIONS.md#d-024-chat-generation-thinking-level-low-2048-output-tokens-30-s-budget)); includes a `Retry-After` header in seconds |
| 504 | `upstream_timeout` | Gemini did not respond within 30 seconds |

A `502` or `503` **without** this error format comes from the host, not the API (for
example while it wakes up), and usually has no CORS headers, so a browser reports a
network error. Clients may retry it; the chat page does ([DESIGN §10.2](DESIGN.md#102-states)).

**Validation reasons** (`details[].reason`): `missing`, `empty`, `too_long`,
`invalid_type`, `invalid_role`, `too_many_turns`, `history_too_long`,
`unexpected_field`.

- **`field`** is a path such as `question`, `history`, or `history[2].role`; `body`
  means the whole request body.
- A body that is not valid JSON (including invalid UTF-8 or nesting too deep) is
  `422` with `{"field": "body", "reason": "invalid_type"}`.
- For `unexpected_field`, `field` names the **object that holds** the unknown
  field (`body` or `history[0]`), not the unknown key itself: the key is
  client-written text and could carry question content.
- All problems found are listed together. Shape problems (types, roles, unknown
  fields) are checked first; the length limits are checked only once the shape is
  valid.

> **Implementation note:** FastAPI's default validation errors include the submitted
> input values. They must be replaced with this format, so a rejected question is never
> echoed back or logged.

## 5. Rate Limiting

| Topic | Rule |
|---|---|
| Limit | **9 requests per minute per client** on `POST /api/chat` (`CHAT_RATE_LIMIT_PER_MINUTE`), matching the chat budget ([D-029](DECISIONS.md#d-029-chat-model-gemini-35-flash-lite-budget-9-per-minute-400-per-day)). `GET /api/health` is not limited. |
| Client | Identified by IP address, used only in memory for counting and never logged. Locally (`TRUSTED_PROXY_HOPS=0`) it is the direct connection's address. Behind proxies that append to `X-Forwarded-For` (for example `TRUSTED_PROXY_HOPS=1` when one proxy appends the address it saw as the last entry; `0` on Railway until T-079 measures its header, D-051), it is that many entries from the **end** of the header (all copies combined); earlier entries come from the client and are never used. If the header is missing or too short, or the entry isn't an IP address, the direct connection's address is used, so such requests share one limit (T-074). |
| Storage | In memory only. Counts are never written to disk or logged, and reset when the server restarts. |
| When exceeded | `429 rate_limited` with `Retry-After`. The frontend shows "Too many requests. Please wait a moment." |
| What counts | Every `POST /api/chat` request that is accepted by the limiter, **including invalid ones** (`413`, `415`, `422`): the limit is checked before the body is read. Requests refused with `429` don't count, so a client that waits recovers. CORS preflight (`OPTIONS`) requests don't count. |
| Window | Sliding: a request is refused when 9 accepted requests fall in the last 60 seconds. `Retry-After` is the seconds until the oldest of them leaves the window (at least 1). |
| Shared limit | On top of the per-client limit, one limit for **all clients together** keeps the server within the chat budget ([D-029](DECISIONS.md#d-029-chat-model-gemini-35-flash-lite-budget-9-per-minute-400-per-day)): **9 a minute** (`CHAT_SHARED_LIMIT_PER_MINUTE`) and **400 in any 24 hours** (`CHAT_SHARED_LIMIT_PER_DAY`), both sliding windows. It is checked after the per-client limit **and after the body is validated**, just before the chat service, so only requests that would call Gemini count; requests refused by either limit don't count. When either window is full: `503 service_busy` with `Retry-After` (the seconds until the fuller window frees a slot, at least 1), and the frontend shows its busy message. It keeps request times only, no client addresses (T-075, [D-046](DECISIONS.md#d-046-shared-chat-limit-in-memory)). |
| Scope | Per server process, so production runs **one** worker (DEVELOPMENT §3); several workers would each count separately. Implemented in `backend/app/api/rate_limit.py` (T-041, T-075). Both limits reset when the server restarts or wakes from sleep, and calls made with the same Gemini key outside this server aren't counted, so Google's own limit still applies (D-046). |

Rate limiting protects the Gemini quota and budget
([PRD §9](PRD.md#9-non-functional-requirements), Cost).

## 6. Frontend Types

The single API client module ([RULES §6](RULES.md#6-typescript--react-frontend)) uses
these types:

```typescript
type Role = "user" | "assistant";

interface HistoryTurn {
  role: Role;
  content: string;
}

interface ChatRequest {
  question: string;
  history?: HistoryTurn[];
}

interface Source {
  title: string;
  url: string | null;
}

interface ChatResponse {
  status: "answered" | "not_found";
  answer: string;
  sources: Source[];
  support_url: string | null;
  request_id: string;
}

interface ApiError {
  error: {
    code: string;
    message: string;
    details?: { field: string; reason: string }[];
    request_id: string;
  };
}
```

Responses are treated as `unknown` and checked before use, as required by TypeScript
strict mode with no `any`.
