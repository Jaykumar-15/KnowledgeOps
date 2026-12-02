// Answer card (T-051, DESIGN §10.1): answer text, Sources list, and the AI notice.
import type { ReactNode } from "react";

import type { ChatResponse } from "../api/chat";
import AnswerText from "./AnswerText";
import { safeHref } from "./safeUrl";

const LINK_CLASS =
  "text-blue-700 underline hover:text-blue-900 focus-visible:rounded-sm " +
  "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700";

interface AnswerCardProps {
  response: ChatResponse;
  /** Shown at the bottom right, on the notice line (T-054: message time). */
  meta?: ReactNode;
}

export default function AnswerCard({ response, meta }: AnswerCardProps) {
  return (
    <article className="space-y-4 rounded-lg border border-gray-200 bg-white p-4 text-gray-900 shadow-sm">
      <AnswerText text={response.answer} />
      {response.sources.length > 0 && (
        <section aria-label="Sources">
          <h3 className="text-sm font-semibold">Sources</h3>
          <ol className="mt-1 list-decimal space-y-1 pl-6 text-sm">
            {response.sources.map((source, index) => {
              const href = safeHref(source.url);
              return (
                <li key={index}>
                  {href === null ? (
                    source.title
                  ) : (
                    <a
                      className={LINK_CLASS}
                      href={href}
                      target="_blank"
                      rel="noopener noreferrer"
                    >
                      {source.title}
                    </a>
                  )}
                </li>
              );
            })}
          </ol>
        </section>
      )}
      <div className="flex flex-wrap items-end justify-between gap-x-4 gap-y-1">
        <p className="text-xs text-gray-600">
          AI-generated. Check important information with the official source.
        </p>
        {meta}
      </div>
    </article>
  );
}
