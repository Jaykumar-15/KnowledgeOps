import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
  within,
} from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import type {
  ChatErrorCode,
  ChatResponse,
  ChatResult,
  HistoryTurn,
  sendChat,
} from "./api/chat";
import App from "./App";

type SendFn = typeof sendChat;

interface Call {
  question: string;
  history: readonly HistoryTurn[];
  resolve: (result: ChatResult) => void;
  onWaking: (() => void) | undefined;
}

const NOT_FOUND_MESSAGE =
  "I couldn't find this in the approved university documentation. Please check " +
  "the official university resources or contact the relevant support team.";

let calls: Call[];
let send: ReturnType<typeof vi.fn<SendFn>>;

beforeEach(() => {
  calls = [];
  send = vi.fn<SendFn>(
    (question, history, options) =>
      new Promise<ChatResult>((resolve) => {
        calls.push({ question, history, resolve, onWaking: options?.onWaking });
      }),
  );
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.restoreAllMocks();
});

function answered(answer: string, overrides: Partial<ChatResponse> = {}): ChatResult {
  return {
    kind: "answer",
    response: {
      status: "answered",
      answer,
      sources: [{ title: "Reset your password", url: "https://example.invalid/reset" }],
      support_url: null,
      request_id: "req",
      ...overrides,
    },
  };
}

function notFound(): ChatResult {
  return answered(NOT_FOUND_MESSAGE, { status: "not_found", sources: [] });
}

function failed(
  code: ChatErrorCode,
  retryAfterSeconds: number | null = null,
): ChatResult {
  return { kind: "error", error: { code, retryAfterSeconds, requestId: "req" } };
}

function setup() {
  render(<App send={send} />);
  return {
    box: screen.getByLabelText("Your question"),
    sendButton: screen.getByRole("button", { name: "Send" }),
    log: screen.getByRole("log", { name: "Conversation" }),
  };
}

function ask(box: HTMLElement, question: string): void {
  fireEvent.change(box, { target: { value: question } });
  fireEvent.keyDown(box, { key: "Enter" });
}

async function reply(index: number, result: ChatResult): Promise<void> {
  await act(async () => {
    calls[index]?.resolve(result);
    await Promise.resolve();
  });
}

test("shows the heading, New conversation, and the welcome text when empty", () => {
  setup();
  expect(screen.getByRole("heading", { level: 1, name: "KnowledgeOps" })).toBeDefined();
  expect(screen.getByRole("button", { name: "New conversation" })).toBeDefined();
  expect(screen.getByText(/Ask a question about university services/)).toBeDefined();
  expect(document.body.textContent).not.toMatch(/westcliff/i);
});

test("the message list is a live region", () => {
  const { log } = setup();
  expect(log.getAttribute("aria-live")).toBe("polite");
});

test("loading: shows the question and the indicator, clears the box, disables Send", () => {
  const { box, sendButton, log } = setup();
  ask(box, "  How do I reset my password?  ");
  expect(send).toHaveBeenCalledWith(
    "How do I reset my password?",
    [],
    expect.anything(),
  );
  expect(within(log).getByText("How do I reset my password?")).toBeDefined();
  expect(within(log).getByText("Searching the documentation…")).toBeDefined();
  expect(box).toHaveProperty("value", "");
  fireEvent.change(box, { target: { value: "Next question" } });
  expect(sendButton).toHaveProperty("disabled", true);
  expect(screen.queryByText(/Ask a question about university services/)).toBeNull();
});

test("waking: says the assistant is starting, then shows the answer", async () => {
  const { box, log } = setup();
  ask(box, "First after a pause?");
  act(() => {
    calls[0]?.onWaking?.();
  });
  expect(within(log).getByText(/Starting the assistant/)).toBeDefined();
  expect(within(log).queryByText("Searching the documentation…")).toBeNull();
  await reply(0, answered("Ready [1]."));
  expect(within(log).queryByText(/Starting the assistant/)).toBeNull();
  expect(within(log).getByText(/Ready/)).toBeDefined();
});

test("waking: Retry still works when every attempt fails", async () => {
  const { box, log } = setup();
  ask(box, "Asleep?");
  act(() => {
    calls[0]?.onWaking?.();
  });
  await reply(0, failed("network_error"));
  fireEvent.click(within(log).getByRole("button", { name: "Retry" }));
  expect(calls[1]?.question).toBe("Asleep?");
  expect(within(log).getByText("Searching the documentation…")).toBeDefined();
});

test("answered: shows the answer card with sources", async () => {
  const { box, log } = setup();
  ask(box, "How do I reset my password?");
  await reply(0, answered("Use the **portal** [1]."));
  expect(within(log).queryByText("Searching the documentation…")).toBeNull();
  expect(within(log).getByText("portal").tagName).toBe("STRONG");
  expect(within(log).getByRole("link", { name: "Reset your password" })).toBeDefined();
});

test("not found: shows the not-found card", async () => {
  const { box, log } = setup();
  ask(box, "What's the weather?");
  await reply(0, notFound());
  expect(within(log).getByText(NOT_FOUND_MESSAGE)).toBeDefined();
  expect(within(log).queryByText("Sources")).toBeNull();
});

test("sends earlier answered and not-found exchanges as history", async () => {
  const { box } = setup();
  ask(box, "First?");
  await reply(0, answered("First answer [1]."));
  ask(box, "Second?");
  await reply(1, notFound());
  ask(box, "Third?");
  expect(calls[2]?.history).toEqual([
    { role: "user", content: "First?" },
    { role: "assistant", content: "First answer [1]." },
    { role: "user", content: "Second?" },
    { role: "assistant", content: NOT_FOUND_MESSAGE },
  ]);
});

test("error: shows a safe message with Retry, which resends the same request", async () => {
  const { box, log } = setup();
  ask(box, "First?");
  await reply(0, answered("First answer."));
  ask(box, "Second?");
  await reply(1, failed("upstream_error"));
  expect(
    within(log).getByText("Something went wrong. Please try again."),
  ).toBeDefined();
  expect(log.textContent).not.toContain("upstream_error");

  fireEvent.click(within(log).getByRole("button", { name: "Retry" }));
  expect(calls[2]?.question).toBe("Second?");
  expect(calls[2]?.history).toEqual(calls[1]?.history);
  expect(within(log).getByText("Searching the documentation…")).toBeDefined();
  await reply(2, answered("Second answer."));
  expect(within(log).getByText("Second answer.")).toBeDefined();
  expect(within(log).getAllByText("Second?")).toHaveLength(1);
});

test("failed questions are not sent as history, and Retry is only on the newest", async () => {
  const { box, log } = setup();
  ask(box, "Broken?");
  await reply(0, failed("network_error"));
  ask(box, "Next?");
  expect(calls[1]?.history).toEqual([]);
  await reply(1, answered("Next answer."));
  expect(within(log).queryByRole("button", { name: "Retry" })).toBeNull();
});

test.each<ChatErrorCode>(["rate_limited", "service_busy"])(
  "%s: shows the wait message, returns the question, and blocks Send for Retry-After",
  async (code) => {
    vi.useFakeTimers();
    const { box, sendButton, log } = setup();
    ask(box, "Too fast?");
    await reply(0, failed(code, 5));

    expect(screen.getByRole("status").textContent).toBe(
      "Too many requests. Please wait a moment.",
    );
    expect(within(log).queryByText("Too fast?")).toBeNull();
    expect(box).toHaveProperty("value", "Too fast?");
    expect(sendButton).toHaveProperty("disabled", true);

    act(() => {
      vi.advanceTimersByTime(4900);
    });
    expect(sendButton).toHaveProperty("disabled", true);
    act(() => {
      vi.advanceTimersByTime(100);
    });
    expect(sendButton).toHaveProperty("disabled", false);
    expect(screen.getByRole("status").textContent).toBe("");
  },
);

test("New conversation clears the list, the box, and the history", async () => {
  const { box, log } = setup();
  ask(box, "First?");
  await reply(0, answered("First answer."));
  fireEvent.change(box, { target: { value: "draft" } });
  fireEvent.click(screen.getByRole("button", { name: "New conversation" }));
  expect(within(log).queryByText("First?")).toBeNull();
  expect(box).toHaveProperty("value", "");
  expect(screen.getByText(/Ask a question about university services/)).toBeDefined();
  ask(box, "Fresh?");
  expect(calls[1]?.history).toEqual([]);
});

test("New conversation ignores a reply that arrives late", async () => {
  const { box, log } = setup();
  ask(box, "Slow?");
  fireEvent.click(screen.getByRole("button", { name: "New conversation" }));
  await reply(0, answered("Late answer."));
  expect(within(log).queryByText("Late answer.")).toBeNull();
  expect(within(log).queryByText("Slow?")).toBeNull();
});

test("New conversation ends a rate-limit wait", async () => {
  vi.useFakeTimers();
  const { box, sendButton } = setup();
  ask(box, "Too fast?");
  await reply(0, failed("rate_limited", 30));
  fireEvent.click(screen.getByRole("button", { name: "New conversation" }));
  expect(screen.getByRole("status").textContent).toBe("");
  fireEvent.change(box, { target: { value: "Again?" } });
  expect(sendButton).toHaveProperty("disabled", false);
});

test("writes nothing to localStorage, sessionStorage, or cookies", async () => {
  const setItem = vi.spyOn(Storage.prototype, "setItem");
  const cookieBefore = document.cookie;
  const { box } = setup();
  ask(box, "Private question?");
  await reply(0, answered("Private answer."));
  ask(box, "Follow-up?");
  await reply(1, failed("upstream_error"));
  fireEvent.click(screen.getByRole("button", { name: "New conversation" }));

  expect(setItem).not.toHaveBeenCalled();
  expect(localStorage.length).toBe(0);
  expect(sessionStorage.length).toBe(0);
  expect(document.cookie).toBe(cookieBefore);
});

test("times: inside the question box and the answer box, with the response time", async () => {
  vi.useFakeTimers();
  vi.setSystemTime(new Date(2026, 11, 1, 10, 42, 0));
  const { box, log } = setup();
  ask(box, "How do I reset my password?");

  const bubble = within(log).getByText("How do I reset my password?");
  // "You asked:" is read by screen readers but not copied with the text.
  expect(bubble.querySelector(".sr-only")?.className).toContain("select-none");
  const asked = bubble.querySelector("time");
  expect(asked?.getAttribute("dateTime")).toBe(
    new Date(2026, 11, 1, 10, 42, 0).toISOString(),
  );

  // While loading: a live seconds counter, no reply time yet.
  const loading = within(log).getByText("Searching the documentation…");
  act(() => {
    vi.advanceTimersByTime(3000);
  });
  expect(loading.textContent).toBe("Searching the documentation…3.0 s");
  expect(log.querySelectorAll("time")).toHaveLength(1);

  act(() => {
    vi.advanceTimersByTime(1200);
  });
  await reply(0, answered("Use the portal [1]."));
  const card = within(log).getByRole("article");
  const answeredAt = card.querySelector("time");
  expect(answeredAt?.getAttribute("dateTime")).toBe(
    new Date(2026, 11, 1, 10, 42, 4, 200).toISOString(),
  );
  expect(within(card).getByTitle("Response time").textContent).toContain("4.2 s");
});

test("times: the not-found and error boxes show a time; Retry gives a new one", async () => {
  vi.useFakeTimers();
  vi.setSystemTime(new Date(2026, 11, 1, 9, 0, 0));
  const { box, log } = setup();
  ask(box, "What's the weather?");
  await reply(0, notFound());
  expect(within(log).getByRole("article").querySelector("time")).not.toBeNull();

  ask(box, "Second?");
  await reply(1, failed("upstream_error"));
  const error = within(log).getByText(
    "Something went wrong. Please try again.",
  ).parentElement;
  expect(error?.querySelector("time")).not.toBeNull();

  vi.setSystemTime(new Date(2026, 11, 1, 9, 5, 0));
  fireEvent.click(within(log).getByRole("button", { name: "Retry" }));
  vi.setSystemTime(new Date(2026, 11, 1, 9, 5, 2));
  await reply(2, answered("Second answer."));
  const cards = within(log).getAllByRole("article");
  const last = cards.at(-1);
  expect(last?.querySelector("time")?.getAttribute("dateTime")).toBe(
    new Date(2026, 11, 1, 9, 5, 2).toISOString(),
  );
  expect(last && within(last).getByTitle("Response time").textContent).toContain(
    "2.0 s",
  );
  // The question keeps the time it was first sent.
  const question = within(log).getByText("Second?").querySelector("time");
  expect(question?.getAttribute("dateTime")).toBe(
    new Date(2026, 11, 1, 9, 0, 0).toISOString(),
  );
});
