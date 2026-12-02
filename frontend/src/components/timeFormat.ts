// Time formatting for message boxes (T-054, DESIGN §10.1). Uses the browser's locale
// and time zone.

/** "10:42 AM" today; "Nov 30, 10:42 AM" on an earlier day; with the year if not this year. */
export function formatMessageTime(at: Date, now: Date, locale?: string): string {
  const sameDay = at.toDateString() === now.toDateString();
  if (sameDay) {
    return new Intl.DateTimeFormat(locale, { timeStyle: "short" }).format(at);
  }
  return new Intl.DateTimeFormat(locale, {
    year: at.getFullYear() === now.getFullYear() ? undefined : "numeric",
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  }).format(at);
}

/** Full date and time, for the hover title. */
export function formatFullTime(at: Date, locale?: string): string {
  return new Intl.DateTimeFormat(locale, {
    dateStyle: "full",
    timeStyle: "medium",
  }).format(at);
}

/** "0.8 s", "4.2 s", "12 s", "1 min 5 s". */
export function formatDuration(ms: number): string {
  const seconds = Math.max(0, ms) / 1000;
  if (seconds < 10) return `${seconds.toFixed(1)} s`;
  const whole = Math.round(seconds);
  if (whole < 60) return `${whole} s`;
  return `${Math.floor(whole / 60)} min ${whole % 60} s`;
}

/** Muted text: smaller and lighter than message text, still WCAG AA on white. */
export const META_CLASS = "text-xs text-gray-600 tabular-nums";
