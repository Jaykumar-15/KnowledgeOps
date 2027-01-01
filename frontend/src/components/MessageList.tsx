// Message list (T-052, DESIGN §10.1–§10.3): each question with its answer, "not
// found" card, loading line, or error. It is a live region so new answers are
// announced by screen readers. Each message box shows its time at the bottom right
// (T-054).
import { useEffect, useRef } from "react";

import type { ChatResponse, HistoryTurn } from "../api/chat";
import AnswerCard from "./AnswerCard";
import ElapsedSeconds from "./ElapsedSeconds";
import MessageTime from "./MessageTime";
import NotFoundCard from "./NotFoundCard";

/** Times are milliseconds since the epoch (`Date.now()`). */
export type Outcome =
  /** `waking`: the API could not be reached yet and the question is being retried. */
  | { kind: "loading"; startedAt: number; waking?: boolean }
  | { kind: "response"; response: ChatResponse; at: number; durationMs: number }
  | { kind: "error"; at: number };

export interface Entry {
  id: number;
  question: string;
  /** When the question was first sent. */
  askedAt: number;
  /** History sent with this question, kept so Retry sends the same request. */
  history: HistoryTurn[];
  outcome: Outcome;
}

interface MessageListProps {
  entries: Entry[];
  onRetry: (id: number) => void;
  /** Retry is offered only on the newest entry, and only when sending is allowed. */
  retryDisabled: boolean;
}

const BUTTON_CLASS =
  "rounded-md border border-gray-500 bg-white px-3 py-1 text-sm font-medium " +
  "text-gray-900 hover:bg-gray-100 disabled:cursor-not-allowed disabled:text-gray-500 " +
  "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700";

function OutcomeView({
  outcome,
  onRetry,
  showRetry,
  retryDisabled,
}: {
  outcome: Outcome;
  onRetry: () => void;
  showRetry: boolean;
  retryDisabled: boolean;
}) {
  switch (outcome.kind) {
    case "loading":
      return (
        <p className="text-gray-700 italic">
          {outcome.waking
            ? "Starting the assistant. This can take a few seconds…"
            : "Searching the documentation…"}
          <ElapsedSeconds since={outcome.startedAt} />
        </p>
      );
    case "response": {
      const meta = <MessageTime at={outcome.at} durationMs={outcome.durationMs} />;
      return outcome.response.status === "answered" ? (
        <AnswerCard response={outcome.response} meta={meta} />
      ) : (
        <NotFoundCard response={outcome.response} meta={meta} />
      );
    }
    case "error":
      return (
        <div className="flex flex-wrap items-center gap-3 rounded-lg border border-red-700 bg-red-50 p-4 text-red-900">
          <p>Something went wrong. Please try again.</p>
          {showRetry && (
            <button
              type="button"
              className={BUTTON_CLASS}
              onClick={onRetry}
              disabled={retryDisabled}
            >
              Retry
            </button>
          )}
          <MessageTime at={outcome.at} className="ml-auto text-xs text-red-800" />
        </div>
      );
  }
}

export default function MessageList({
  entries,
  onRetry,
  retryDisabled,
}: MessageListProps) {
  const endRef = useRef<HTMLDivElement>(null);
  const last = entries.at(-1);

  // Keep the newest entry in view (scrollIntoView is missing in some test DOMs).
  useEffect(() => {
    const end = endRef.current;
    if (end && typeof end.scrollIntoView === "function") {
      end.scrollIntoView({ block: "end" });
    }
  }, [entries]);

  return (
    <div role="log" aria-live="polite" aria-label="Conversation" className="space-y-6">
      {entries.map((entry) => (
        <div key={entry.id} className="space-y-3">
          <div className="ml-auto max-w-[85%] rounded-lg bg-blue-50 p-3 whitespace-pre-wrap break-words text-gray-900">
            <span className="sr-only select-none">You asked: </span>
            {entry.question}
            <div className="mt-1 text-right">
              <MessageTime at={entry.askedAt} />
            </div>
          </div>
          <OutcomeView
            outcome={entry.outcome}
            onRetry={() => onRetry(entry.id)}
            showRetry={entry === last}
            retryDisabled={retryDisabled}
          />
        </div>
      ))}
      <div ref={endRef} />
    </div>
  );
}
