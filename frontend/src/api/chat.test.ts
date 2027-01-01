// Tests for the API client (T-049, TEST_PLAN §3.4). A fake fetch: no network.
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";

import {
  countChars,
  type HistoryTurn,
  MAX_HISTORY_CHARS,
  parseChatResponse,
  sendChat,
  trimHistory,
  WAKE_RETRY_DELAYS_MS,
  wakeApi,
} from "./chat";

const ANSWER = {
  status: "answered",
  answer: "Visit the Registrar's page [1].",
  sources: [{ title: "Order Transcripts", url: "https://example.invalid/278" }],
  support_url: null,
  request_id: "req-1",
};

interface Call {
  url: string;
  body: unknown;
}

function fakeFetch(
  status: number,
  body: unknown,
  headers: Record<string, string> = {},
): { fetchFn: typeof fetch; calls: Call[] } {
  const calls: Call[] = [];
  const fetchFn = (async (input: RequestInfo | URL, init?: RequestInit) => {
    calls.push({ url: String(input), body: JSON.parse(String(init?.body)) as unknown });
    const text = typeof body === "string" ? body : JSON.stringify(body);
    return new Response(text, { status, headers });
  }) as typeof fetch;
  return { fetchFn, calls };
}

function apiError(code: string): unknown {
  return { error: { code, message: "Safe message.", request_id: "req-9" } };
}

const user = (content: string): HistoryTurn => ({ role: "user", content });
const assistant = (content: string): HistoryTurn => ({ role: "assistant", content });

describe("sendChat", () => {
  test("returns a checked answer", async () => {
    const { fetchFn } = fakeFetch(200, ANSWER);
    const result = await sendChat("How?", [], { fetchFn });
    expect(result).toEqual({ kind: "answer", response: ANSWER });
  });

  test("returns not_found as an answer result", async () => {
    const body = { ...ANSWER, status: "not_found", sources: [], support_url: null };
    const { fetchFn } = fakeFetch(200, body);
    const result = await sendChat("Weather?", [], { fetchFn });
    expect(result.kind === "answer" && result.response.status).toBe("not_found");
  });

  test("sends the trimmed question and history to the configured address", async () => {
    const { fetchFn, calls } = fakeFetch(200, ANSWER);
    const history = [user("Q1"), assistant("A1")];
    await sendChat("  How?  ", history, { fetchFn, baseUrl: "http://api.test/" });
    expect(calls).toHaveLength(1);
    expect(calls[0]?.url).toBe("http://api.test/api/chat");
    expect(calls[0]?.body).toEqual({ question: "How?", history });
  });

  test.each([
    ["missing field", { ...ANSWER, request_id: undefined }],
    ["unknown status", { ...ANSWER, status: "maybe" }],
    ["bad source", { ...ANSWER, sources: [{ title: 1, url: null }] }],
    ["not JSON", "<html>oops</html>"],
  ])("an unexpected 200 body (%s) becomes invalid_response", async (_, body) => {
    const { fetchFn } = fakeFetch(200, body);
    const result = await sendChat("How?", [], { fetchFn });
    expect(result).toEqual({
      kind: "error",
      error: { code: "invalid_response", retryAfterSeconds: null, requestId: null },
    });
  });

  test.each([
    [422, "validation_error"],
    [413, "request_too_large"],
    [500, "internal_error"],
    [502, "upstream_error"],
    [504, "upstream_timeout"],
  ])("HTTP %i maps to %s without a wait", async (status, code) => {
    const { fetchFn } = fakeFetch(status, apiError(code));
    const result = await sendChat("How?", [], { fetchFn });
    expect(result).toEqual({
      kind: "error",
      error: { code, retryAfterSeconds: null, requestId: "req-9" },
    });
  });

  test.each([
    ["rate_limited", 429, "42", 42],
    ["service_busy", 503, "7", 7],
    ["rate_limited", 429, undefined, 10], // missing header: default
    ["rate_limited", 429, "soon", 10], // invalid header: default
    ["service_busy", 503, "0", 1], // at least 1 second
    ["service_busy", 503, "9999", 300], // at most 300 seconds
  ])(
    "%s reads Retry-After %s as %i seconds",
    async (code, status, header, expected) => {
      const headers: Record<string, string> =
        header === undefined ? {} : { "Retry-After": header };
      const { fetchFn } = fakeFetch(status, apiError(code), headers);
      const result = await sendChat("How?", [], { fetchFn });
      expect(result.kind === "error" && result.error).toEqual({
        code,
        retryAfterSeconds: expected,
        requestId: "req-9",
      });
    },
  );

  test("an unknown or missing error code becomes unexpected_error", async () => {
    for (const body of [apiError("something_new"), "not json", { detail: "x" }]) {
      const { fetchFn } = fakeFetch(418, body);
      const result = await sendChat("How?", [], { fetchFn });
      expect(result.kind === "error" && result.error.code).toBe("unexpected_error");
    }
  });

  test("no response within the time limit becomes timeout", async () => {
    const fetchFn = ((_: RequestInfo | URL, init?: RequestInit) =>
      new Promise<Response>((_resolve, reject) => {
        init?.signal?.addEventListener("abort", () => {
          reject(new DOMException("Aborted", "AbortError"));
        });
      })) as typeof fetch;
    const result = await sendChat("How?", [], { fetchFn, timeoutMs: 10 });
    expect(result.kind === "error" && result.error.code).toBe("timeout");
  });
});

describe("sendChat while the API wakes up (T-084)", () => {
  const ALL_WAITS = WAKE_RETRY_DELAYS_MS.reduce((total, ms) => total + ms, 0);
  const refused = () => Promise.reject(new TypeError("Failed to fetch"));
  const answer = () => Promise.resolve(new Response(JSON.stringify(ANSWER)));
  const page = (status: number) => () =>
    Promise.resolve(new Response("<html>Bad gateway</html>", { status }));

  /** Each call uses the next step; the last step repeats. */
  function sequence(...steps: (() => Promise<Response>)[]) {
    let next = 0;
    return vi.fn<typeof fetch>(() => {
      const step = steps[Math.min(next++, steps.length - 1)];
      return step === undefined ? refused() : step();
    });
  }

  beforeEach(() => {
    vi.useFakeTimers();
  });
  afterEach(() => {
    vi.useRealTimers();
  });

  test.each([
    ["a network failure", refused],
    ["a 502 page from the host", page(502)],
    ["a 503 page from the host", page(503)],
  ])("retries after %s and sends the same request", async (_, failure) => {
    const fetchFn = sequence(failure, failure, answer);
    const onWaking = vi.fn();
    const pending = sendChat("How?", [user("Q1"), assistant("A1")], {
      fetchFn,
      onWaking,
    });
    await vi.advanceTimersByTimeAsync(ALL_WAITS);
    expect(await pending).toEqual({ kind: "answer", response: ANSWER });
    expect(fetchFn).toHaveBeenCalledTimes(3);
    expect(fetchFn.mock.calls[2]?.[1]?.body).toBe(fetchFn.mock.calls[0]?.[1]?.body);
    expect(onWaking).toHaveBeenCalledTimes(1);
  });

  test.each([
    ["network_error", refused],
    ["unexpected_error", page(502)],
  ])("gives up with %s after a fixed number of retries", async (code, failure) => {
    const fetchFn = sequence(failure);
    const pending = sendChat("How?", [], { fetchFn });
    await vi.advanceTimersByTimeAsync(ALL_WAITS);
    const result = await pending;
    expect(result.kind === "error" && result.error.code).toBe(code);
    expect(fetchFn).toHaveBeenCalledTimes(WAKE_RETRY_DELAYS_MS.length + 1);
  });

  test.each([
    [422, "validation_error"],
    [429, "rate_limited"],
    [500, "internal_error"],
    [502, "upstream_error"],
    [503, "service_busy"],
    [504, "upstream_timeout"],
  ])("never retries the API's own error (%i %s)", async (status, code) => {
    const { fetchFn, calls } = fakeFetch(status, apiError(code));
    const onWaking = vi.fn();
    const pending = sendChat("How?", [], { fetchFn, onWaking });
    await vi.advanceTimersByTimeAsync(ALL_WAITS);
    const result = await pending;
    expect(result.kind === "error" && result.error.code).toBe(code);
    expect(calls).toHaveLength(1);
    expect(onWaking).not.toHaveBeenCalled();
  });

  test("the time limit covers the waits between attempts", async () => {
    const fetchFn = sequence(refused);
    const pending = sendChat("How?", [], { fetchFn, timeoutMs: 1_500 });
    await vi.advanceTimersByTimeAsync(1_500);
    const result = await pending;
    expect(result.kind === "error" && result.error.code).toBe("timeout");
    await vi.advanceTimersByTimeAsync(ALL_WAITS);
    expect(fetchFn).toHaveBeenCalledTimes(2);
  });
});

describe("wakeApi", () => {
  test("asks for the health check, without any question text", async () => {
    const fetchFn = vi.fn<typeof fetch>(() => Promise.resolve(new Response("{}")));
    await wakeApi({ fetchFn, baseUrl: "http://api.test/" });
    expect(fetchFn.mock.calls).toEqual([
      ["http://api.test/api/health", { cache: "no-store" }],
    ]);
  });

  test("ignores a failure", async () => {
    const fetchFn = vi.fn<typeof fetch>(() => Promise.reject(new TypeError("down")));
    await expect(wakeApi({ fetchFn })).resolves.toBeUndefined();
  });
});

describe("parseChatResponse", () => {
  test("accepts a source without a URL and drops extra fields", () => {
    const body = {
      ...ANSWER,
      sources: [{ title: "T", url: null, extra: 1 }],
      extra: 2,
    };
    expect(parseChatResponse(body)?.sources).toEqual([{ title: "T", url: null }]);
    expect(parseChatResponse(body)).not.toHaveProperty("extra");
  });
});

describe("trimHistory", () => {
  test("keeps the most recent 6 turns, starting with a question", () => {
    const history = [1, 2, 3, 4].flatMap((n) => [user(`Q${n}`), assistant(`A${n}`)]);
    const trimmed = trimHistory(history);
    expect(trimmed.map((t) => t.content)).toEqual(["Q2", "A2", "Q3", "A3", "Q4", "A4"]);
  });

  test("drops the oldest turns to stay within the character limit", () => {
    const long = "x".repeat(2500);
    const history = [user(long), assistant(long), user("Q2"), assistant(long)];
    const trimmed = trimHistory(history);
    expect(trimmed.map((t) => t.content)).toEqual(["Q2", long]);
    const total = trimmed.reduce((n, t) => n + countChars(t.content), 0);
    expect(total).toBeLessThanOrEqual(MAX_HISTORY_CHARS);
  });

  test("never starts with an assistant turn", () => {
    const trimmed = trimHistory(
      [user("Q1"), assistant("A1"), user("Q2"), assistant("A2")],
      3,
    );
    expect(trimmed.map((t) => t.content)).toEqual(["Q2", "A2"]);
  });

  test("drops a single turn that is too long on its own", () => {
    const tooLong = "x".repeat(MAX_HISTORY_CHARS + 1);
    expect(trimHistory([user("Q1"), assistant(tooLong)])).toEqual([]);
  });

  test("returns an empty history unchanged", () => {
    expect(trimHistory([])).toEqual([]);
  });
});

describe("countChars", () => {
  test("counts code points like the server, not UTF-16 units", () => {
    expect("😀".length).toBe(2);
    expect(countChars("😀")).toBe(1);
    expect(countChars("café")).toBe(4);
  });
});
