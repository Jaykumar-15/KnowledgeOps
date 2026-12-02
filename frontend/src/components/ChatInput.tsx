// Question input (T-051, DESIGN §10.1–§10.3): labelled multi-line box, character
// counter, over-limit message, Enter sends and Shift+Enter adds a line. The page owns
// the text (`value`) and decides when sending is allowed (`disabled`).
import { useId } from "react";
import type { FormEvent, KeyboardEvent } from "react";

import { MAX_QUESTION_CHARS, countChars } from "../api/chat";

interface ChatInputProps {
  value: string;
  onChange: (value: string) => void;
  onSubmit: () => void;
  /** Blocks sending (for example while loading or rate limited); typing still works. */
  disabled: boolean;
}

const FOCUS_RING =
  "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700";

export default function ChatInput({
  value,
  onChange,
  onSubmit,
  disabled,
}: ChatInputProps) {
  const inputId = useId();
  const counterId = useId();
  const errorId = useId();

  const length = countChars(value);
  const tooLong = length > MAX_QUESTION_CHARS;
  const canSend = !disabled && !tooLong && value.trim() !== "";

  function send(): void {
    if (canSend) onSubmit();
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>): void {
    event.preventDefault();
    send();
  }

  function handleKeyDown(event: KeyboardEvent<HTMLTextAreaElement>): void {
    // Ignore Enter while an input method (IME) is still composing text.
    if (event.key !== "Enter" || event.shiftKey || event.nativeEvent.isComposing)
      return;
    event.preventDefault();
    send();
  }

  return (
    <form className="space-y-2" onSubmit={handleSubmit}>
      <label htmlFor={inputId} className="block text-sm font-medium text-gray-900">
        Your question
      </label>
      <textarea
        id={inputId}
        className={`block w-full resize-y rounded-md border p-2 text-gray-900 ${
          tooLong ? "border-red-700" : "border-gray-500"
        } ${FOCUS_RING}`}
        rows={3}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        onKeyDown={handleKeyDown}
        aria-invalid={tooLong}
        aria-describedby={tooLong ? `${counterId} ${errorId}` : counterId}
      />
      <div className="flex items-start justify-between gap-4">
        <div className="text-sm">
          <p id={counterId} className={tooLong ? "text-red-700" : "text-gray-600"}>
            {length.toLocaleString("en-US")} /{" "}
            {MAX_QUESTION_CHARS.toLocaleString("en-US")}
          </p>
          {tooLong && (
            <p id={errorId} className="text-red-700" role="alert">
              Your question is too long. Please shorten it to 1,000 characters or fewer.
            </p>
          )}
        </div>
        <button
          type="submit"
          className={`rounded-md bg-blue-700 px-4 py-2 font-medium text-white hover:bg-blue-800 disabled:cursor-not-allowed disabled:bg-gray-400 ${FOCUS_RING}`}
          disabled={!canSend}
        >
          Send
        </button>
      </div>
    </form>
  );
}
