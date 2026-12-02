// Link check for the Sources list and support link (T-051, ARCHITECTURE §7.4).
// URLs come from server metadata, never from model text; this is a second check so
// only http(s) addresses ever become clickable.

/** Returns the URL if it is a valid absolute http(s) address, otherwise `null`. */
export function safeHref(url: string | null): string | null {
  if (url === null) return null;
  try {
    const parsed = new URL(url);
    return parsed.protocol === "http:" || parsed.protocol === "https:" ? url : null;
  } catch {
    return null;
  }
}
