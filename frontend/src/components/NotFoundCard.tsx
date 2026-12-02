// "Not found" card (T-051, DESIGN §9 and §10.2): the server's message as plain text,
// styled differently from an answer, with a support link only when one is set.
import type { ReactNode } from "react";

import type { ChatResponse } from "../api/chat";
import { safeHref } from "./safeUrl";

interface NotFoundCardProps {
  response: ChatResponse;
  /** Shown at the bottom right (T-054: message time). */
  meta?: ReactNode;
}

export default function NotFoundCard({ response, meta }: NotFoundCardProps) {
  const supportHref = safeHref(response.support_url);
  return (
    <article className="space-y-2 rounded-lg border border-dashed border-gray-400 bg-gray-50 p-4 text-gray-800">
      <p>{response.answer}</p>
      {supportHref !== null && (
        <p>
          <a
            className="text-blue-700 underline hover:text-blue-900 focus-visible:rounded-sm focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700"
            href={supportHref}
            target="_blank"
            rel="noopener noreferrer"
          >
            Contact support
          </a>
        </p>
      )}
      {meta !== undefined && <div className="text-right">{meta}</div>}
    </article>
  );
}
