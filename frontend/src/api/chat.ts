// The single API client module (RULES §6, T-049). Types follow API_SPEC §6; every
// response is treated as `unknown` and checked before use. `sendChat` never throws:
// failures come back as a typed error result the UI can show safely.

export type Role = "user" | "assistant";

export interface HistoryTurn {
  role: Role;
  content: string;
}

export interface Source {
  title: string;
  url: string | null;
}

export interface ChatResponse {
  status: "answered" | "not_found";
  answer: string;
  sources: Source[];
  support_url: string | null;
  request_id: string;
}

/** Error codes from API_SPEC §4, plus failures that happen in the browser. */
export type ChatErrorCode =
  | "validation_error"
  | "request_too_large"
  | "unsupported_media_type"
  | "rate_limited"
  | "internal_error"
  | "upstream_error"
  | "service_busy"
  | "upstream_timeout"
  | "network_error"
  | "timeout"
  | "invalid_response"
  | "unexpected_error";

export interface ChatError {
  code: ChatErrorCode;
  /** Seconds to wait before sending again; only for `rate_limited` and `service_busy`. */
  retryAfterSeconds: number | null;
  requestId: string | null;
}

export type ChatResult =
  { kind: "answer"; response: ChatResponse } | { kind: "error"; error: ChatError };

// Limits matching the server defaults (API_SPEC §3.1). Change both together.
export const MAX_QUESTION_CHARS = 1000;
export const MAX_HISTORY_TURNS = 6;
export const MAX_HISTORY_CHARS = 6000;

export const DEFAULT_API_BASE_URL = "http://localhost:8000";
export const REQUEST_TIMEOUT_MS = 45_000; // server limit is 30 s (API_SPEC §4)
/**
 * Waits before each retry while the hosted API wakes up (T-084, D-051). All attempts
 * share REQUEST_TIMEOUT_MS.
 */
export const WAKE_RETRY_DELAYS_MS: readonly number[] = [1_000, 2_000, 4_000, 8_000];
const DEFAULT_RETRY_AFTER_SECONDS = 10;
const MAX_RETRY_AFTER_SECONDS = 300;

const API_ERROR_CODES: ReadonlySet<string> = new Set<ChatErrorCode>([
  "validation_error",
  "request_too_large",
  "unsupported_media_type",
  "rate_limited",
  "internal_error",
  "upstream_error",
  "service_busy",
  "upstream_timeout",
]);

/** Length in Unicode code points, as the server counts it (API_SPEC §3.1). */
export function countChars(text: string): number {
  return [...text].length;
}

/**
 * Keeps the most recent turns within the history limits. Drops the oldest turns
 * first, drops a turn that is too long on its own, and makes the result start with
 * a user turn.
 */
export function trimHistory(
  history: readonly HistoryTurn[],
  maxTurns: number = MAX_HISTORY_TURNS,
  maxChars: number = MAX_HISTORY_CHARS,
): HistoryTurn[] {
  const kept: HistoryTurn[] = [];
  let chars = 0;
  for (let i = history.length - 1; i >= 0 && kept.length < maxTurns; i--) {
    const turn = history[i];
    if (turn === undefined) continue;
    const length = countChars(turn.content);
    if (turn.content.trim() === "" || chars + length > maxChars) break;
    kept.unshift(turn);
    chars += length;
  }
  while (kept.length > 0 && kept[0]?.role !== "user") {
    kept.shift();
  }
  return kept;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function parseSource(value: unknown): Source | null {
  if (!isRecord(value) || typeof value.title !== "string") return null;
  if (value.url !== null && typeof value.url !== "string") return null;
  return { title: value.title, url: value.url };
}

/** Checks a `200` body against API_SPEC §3.2; anything else returns `null`. */
export function parseChatResponse(data: unknown): ChatResponse | null {
  if (!isRecord(data)) return null;
  const { status, answer, sources, support_url, request_id } = data;
  if (status !== "answered" && status !== "not_found") return null;
  if (typeof answer !== "string" || typeof request_id !== "string") return null;
  if (support_url !== null && typeof support_url !== "string") return null;
  if (!Array.isArray(sources)) return null;
  const parsed: Source[] = [];
  for (const item of sources) {
    const source = parseSource(item);
    if (source === null) return null;
    parsed.push(source);
  }
  return { status, answer, sources: parsed, support_url, request_id };
}

function parseRetryAfter(header: string | null): number {
  const seconds = header === null ? NaN : Number(header.trim());
  if (!Number.isFinite(seconds) || header?.trim() === "") {
    return DEFAULT_RETRY_AFTER_SECONDS;
  }
  return Math.min(Math.max(Math.ceil(seconds), 1), MAX_RETRY_AFTER_SECONDS);
}

function isApiErrorCode(code: unknown): code is ChatErrorCode {
  return typeof code === "string" && API_ERROR_CODES.has(code);
}

function errorFromBody(body: unknown): {
  code: ChatErrorCode;
  requestId: string | null;
} {
  if (isRecord(body) && isRecord(body.error)) {
    const { code, request_id } = body.error;
    const requestId = typeof request_id === "string" ? request_id : null;
    if (isApiErrorCode(code)) {
      return { code, requestId };
    }
    return { code: "unexpected_error", requestId };
  }
  return { code: "unexpected_error", requestId: null };
}

/**
 * True when the host answered instead of the API: a sleeping API gives a `502` (or
 * `503`) that is not in the API's error format. The API's own errors always are.
 */
function isHostError(status: number, body: unknown): boolean {
  return (
    (status === 502 || status === 503) && !(isRecord(body) && isRecord(body.error))
  );
}

/** Waits `ms`, or less if the signal aborts first. */
function pause(ms: number, signal: AbortSignal): Promise<void> {
  return new Promise((resolve) => {
    if (signal.aborted) {
      resolve();
      return;
    }
    const done = () => {
      clearTimeout(timer);
      signal.removeEventListener("abort", done);
      resolve();
    };
    const timer = setTimeout(done, ms);
    signal.addEventListener("abort", done);
  });
}

async function readJson(response: Response): Promise<unknown> {
  try {
    return (await response.json()) as unknown;
  } catch {
    return undefined;
  }
}

function failure(
  code: ChatErrorCode,
  retryAfterSeconds: number | null = null,
  requestId: string | null = null,
): ChatResult {
  return { kind: "error", error: { code, retryAfterSeconds, requestId } };
}

export interface SendChatOptions {
  baseUrl?: string;
  fetchFn?: typeof fetch;
  timeoutMs?: number;
  /** Called once, before the first retry: the API seems to be waking up. */
  onWaking?: () => void;
}

function configuredBaseUrl(): string {
  const value = import.meta.env.VITE_API_BASE_URL;
  return typeof value === "string" && value.trim() !== ""
    ? value.trim()
    : DEFAULT_API_BASE_URL;
}

function apiBaseUrl(baseUrl: string | undefined): string {
  return (baseUrl ?? configuredBaseUrl()).replace(/\/+$/, "");
}

/**
 * Wakes a sleeping API when the page opens, so the first question is faster (T-084).
 * The result doesn't matter: a question retries on its own.
 */
export async function wakeApi(
  options: Pick<SendChatOptions, "baseUrl" | "fetchFn"> = {},
): Promise<void> {
  const fetchFn = options.fetchFn ?? fetch;
  try {
    await fetchFn(`${apiBaseUrl(options.baseUrl)}/api/health`, { cache: "no-store" });
  } catch {
    // Still waking up, or offline.
  }
}

/**
 * Sends one question with the trimmed history to `POST /api/chat`. Retries only when
 * the API could not be reached (see WAKE_RETRY_DELAYS_MS), never on its own errors.
 */
export async function sendChat(
  question: string,
  history: readonly HistoryTurn[],
  options: SendChatOptions = {},
): Promise<ChatResult> {
  const url = `${apiBaseUrl(options.baseUrl)}/api/chat`;
  const fetchFn = options.fetchFn ?? fetch;
  const controller = new AbortController();
  const timer = setTimeout(() => {
    controller.abort();
  }, options.timeoutMs ?? REQUEST_TIMEOUT_MS);

  const body = {
    question: question.trim(),
    history: trimHistory(history).map(({ role, content }) => ({ role, content })),
  };

  // One time limit covers every attempt, the waits between them, and the bodies.
  let response: Response | null;
  let data: unknown;
  try {
    for (let attempt = 0; ; attempt++) {
      response = null;
      try {
        response = await fetchFn(url, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
          signal: controller.signal,
        });
        data = await readJson(response);
      } catch {
        // No answer. In a browser this includes a host's 502, which has no CORS headers.
      }
      const unreachable = response === null || isHostError(response.status, data);
      const delay = WAKE_RETRY_DELAYS_MS[attempt];
      if (!unreachable || delay === undefined || controller.signal.aborted) break;
      if (attempt === 0) options.onWaking?.();
      await pause(delay, controller.signal);
      if (controller.signal.aborted) break;
    }
  } finally {
    clearTimeout(timer);
  }
  if (controller.signal.aborted) return failure("timeout");
  if (response === null) return failure("network_error");

  if (response.ok) {
    const parsed = parseChatResponse(data);
    return parsed === null
      ? failure("invalid_response")
      : { kind: "answer", response: parsed };
  }

  const { code, requestId } = errorFromBody(data);
  const retryAfter =
    code === "rate_limited" || code === "service_busy"
      ? parseRetryAfter(response.headers.get("Retry-After"))
      : null;
  return failure(code, retryAfter, requestId);
}
