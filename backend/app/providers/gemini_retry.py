"""Retry helpers shared by the Gemini providers (D-022, D-024, D-027)."""

from __future__ import annotations

import httpx
import httpx2
from google.genai import errors

# google-genai sends requests with httpx2 by default, or with httpx when httpx2 is
# missing or GOOGLE_GENAI_HTTP_CLIENT=httpx. The two libraries' error classes are
# unrelated, so the providers catch both (D-027). Timeouts are transport errors
# too: catch TIMEOUT_ERRORS first.
TIMEOUT_ERRORS: tuple[type[Exception], ...] = (
    httpx.TimeoutException,
    httpx2.TimeoutException,
)
TRANSPORT_ERRORS: tuple[type[Exception], ...] = (
    httpx.TransportError,
    httpx2.TransportError,
)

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
