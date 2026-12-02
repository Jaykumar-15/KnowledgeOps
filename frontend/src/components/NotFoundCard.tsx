// "Not found" card (T-051, DESIGN §9 and §10.2): the server's message as plain text,
// styled differently from an answer, with a support link only when one is set.
import type { ChatResponse } from "../api/chat";
import { safeHref } from "./safeUrl";

export default function NotFoundCard({ response }: { response: ChatResponse }) {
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
    </article>
  );
}
