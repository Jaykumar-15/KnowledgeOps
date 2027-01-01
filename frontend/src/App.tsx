// Chat page (T-052, DESIGN §10). Conversation state lives in this component only:
// nothing is written to localStorage, sessionStorage, or cookies (D-008, RULES §6).
import { useEffect, useRef, useState } from "react";

import { sendChat } from "./api/chat";
import type { ChatResponse, HistoryTurn } from "./api/chat";
import ChatInput from "./components/ChatInput";
import MessageList from "./components/MessageList";
import type { Entry } from "./components/MessageList";

interface AppProps {
  /** Replaced by a fake in tests; the real API client otherwise. */
  send?: typeof sendChat;
}

/** Earlier question-and-response pairs, oldest first; failed questions are left out. */
function historyFrom(entries: readonly Entry[]): HistoryTurn[] {
  return entries.flatMap((entry) =>
    entry.outcome.kind === "response"
      ? [
          { role: "user" as const, content: entry.question },
          { role: "assistant" as const, content: entry.outcome.response.answer },
        ]
      : [],
  );
}

export default function App({ send = sendChat }: AppProps) {
  const [entries, setEntries] = useState<Entry[]>([]);
  const [input, setInput] = useState("");
  const [rateLimited, setRateLimited] = useState(false);
  // Increased by New conversation, so replies to an earlier conversation are ignored.
  const conversation = useRef(0);
  const nextId = useRef(1);
  const rateLimitTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(
    () => () => {
      if (rateLimitTimer.current !== null) clearTimeout(rateLimitTimer.current);
    },
    [],
  );

  const loading = entries.some((entry) => entry.outcome.kind === "loading");
  const sendingBlocked = loading || rateLimited;

  function updateEntry(id: number, update: (entry: Entry) => Entry): void {
    setEntries((current) =>
      current.map((entry) => (entry.id === id ? update(entry) : entry)),
    );
  }

  function startRateLimitWait(seconds: number): void {
    if (rateLimitTimer.current !== null) clearTimeout(rateLimitTimer.current);
    setRateLimited(true);
    rateLimitTimer.current = setTimeout(() => {
      rateLimitTimer.current = null;
      setRateLimited(false);
    }, seconds * 1000);
  }

  async function ask(
    id: number,
    question: string,
    history: HistoryTurn[],
    startedAt: number,
  ) {
    const started = conversation.current;
    const result = await send(question, history, {
      onWaking: () => {
        if (started !== conversation.current) return;
        updateEntry(id, (entry) =>
          entry.outcome.kind === "loading"
            ? { ...entry, outcome: { ...entry.outcome, waking: true } }
            : entry,
        );
      },
    });
    if (started !== conversation.current) return;
    const at = Date.now();

    if (result.kind === "answer") {
      const response: ChatResponse = result.response;
      updateEntry(id, (entry) => ({
        ...entry,
        outcome: { kind: "response", response, at, durationMs: at - startedAt },
      }));
      return;
    }
    const { code, retryAfterSeconds } = result.error;
    if (code === "rate_limited" || code === "service_busy") {
      // Take the question off the list and give it back, to send after the wait.
      setEntries((current) => current.filter((entry) => entry.id !== id));
      setInput((current) => (current.trim() === "" ? question : current));
      startRateLimitWait(retryAfterSeconds ?? 10);
      return;
    }
    updateEntry(id, (entry) => ({ ...entry, outcome: { kind: "error", at } }));
  }

  function handleSubmit(): void {
    if (sendingBlocked) return;
    const question = input.trim();
    const history = historyFrom(entries);
    const id = nextId.current++;
    const now = Date.now();
    setEntries((current) => [
      ...current,
      {
        id,
        question,
        askedAt: now,
        history,
        outcome: { kind: "loading", startedAt: now },
      },
    ]);
    setInput("");
    void ask(id, question, history, now);
  }

  function handleRetry(id: number): void {
    const entry = entries.find((item) => item.id === id);
    if (entry === undefined || sendingBlocked) return;
    const now = Date.now();
    updateEntry(id, (item) => ({
      ...item,
      outcome: { kind: "loading", startedAt: now },
    }));
    void ask(id, entry.question, entry.history, now);
  }

  function handleNewConversation(): void {
    conversation.current += 1;
    if (rateLimitTimer.current !== null) clearTimeout(rateLimitTimer.current);
    rateLimitTimer.current = null;
    setRateLimited(false);
    setEntries([]);
    setInput("");
  }

  return (
    <div className="mx-auto flex min-h-screen max-w-3xl flex-col p-4 sm:p-6">
      <header className="flex items-center justify-between gap-4 border-b border-gray-200 pb-4">
        <h1 className="text-2xl font-semibold text-gray-900">KnowledgeOps</h1>
        <button
          type="button"
          className="rounded-md border border-gray-500 bg-white px-3 py-2 text-sm font-medium text-gray-900 hover:bg-gray-100 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700"
          onClick={handleNewConversation}
        >
          New conversation
        </button>
      </header>

      <main className="flex-1 py-6">
        {entries.length === 0 && (
          <p className="text-gray-700">
            Ask a question about university services. Answers come only from approved
            university documentation.
          </p>
        )}
        <MessageList
          entries={entries}
          onRetry={handleRetry}
          retryDisabled={sendingBlocked}
        />
      </main>

      <footer className="sticky bottom-0 space-y-2 border-t border-gray-200 bg-white py-4">
        <p role="status" className="text-sm text-amber-900 empty:hidden">
          {rateLimited && "Too many requests. Please wait a moment."}
        </p>
        <ChatInput
          value={input}
          onChange={setInput}
          onSubmit={handleSubmit}
          disabled={sendingBlocked}
        />
      </footer>
    </div>
  );
}
