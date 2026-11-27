"""Retry helpers shared by the Gemini providers (D-022, D-024)."""

from __future__ import annotations

from google.genai import errors

# HTTP statuses worth retrying: timeouts, quota (429), and server errors.
RETRY_STATUS_CODES = frozenset({408, 429, 500, 502, 503, 504})


def retry_delay(error: errors.APIError) -> float | None:
    """Seconds from Google's ``RetryInfo`` in the error details (e.g. "13s")."""
    details = error.details if isinstance(error.details, dict) else {}
    body = details.get("error")
    items = body.get("details") if isinstance(body, dict) else None
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict):
            continue
        if not str(item.get("@type", "")).endswith("google.rpc.RetryInfo"):
            continue
        value = str(item.get("retryDelay", ""))
        try:
            return float(value.removesuffix("s"))
        except ValueError:
            return None
    return None
