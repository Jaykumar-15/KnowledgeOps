// Message time (T-054, DESIGN §10.1): a small, muted line inside each message box so
// the message text stays the focus.
import {
  formatDuration,
  formatFullTime,
  formatMessageTime,
  META_CLASS,
} from "./timeFormat";

interface MessageTimeProps {
  /** When the message was sent or the reply arrived (ms since epoch). */
  at: number;
  /** How long the reply took, shown after the time. */
  durationMs?: number;
  className?: string;
}

export default function MessageTime({
  at,
  durationMs,
  className = META_CLASS,
}: MessageTimeProps) {
  const date = new Date(at);
  return (
    <span className={className}>
      <time dateTime={date.toISOString()} title={formatFullTime(date)}>
        {formatMessageTime(date, new Date())}
      </time>
      {durationMs !== undefined && (
        <span title="Response time">
          <span aria-hidden="true"> · </span>
          <span className="sr-only select-none">, answered in </span>
          {formatDuration(durationMs)}
        </span>
      )}
    </span>
  );
}
