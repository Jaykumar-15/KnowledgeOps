"""The Gemini providers catch the errors of the HTTP library the SDK uses (D-027).

google-genai picks its HTTP library itself (httpx2 by default, httpx as a
fallback). If an SDK upgrade switches to a library whose errors the providers
don't catch, network failures become 500 crashes (found in T-043). Offline: the
client is only built, never used.
"""

from __future__ import annotations

from google import genai

from app.providers.gemini_retry import TIMEOUT_ERRORS, TRANSPORT_ERRORS


def test_sdk_http_library_errors_are_caught() -> None:
    client = genai.Client(api_key="offline-test-key")
    http_client = client._api_client._httpx_client  # noqa: SLF001 (no public API)
    library = __import__(type(http_client).__mro__[1].__module__.split(".")[0])
    assert issubclass(library.RemoteProtocolError, TRANSPORT_ERRORS)
    assert issubclass(library.ConnectError, TRANSPORT_ERRORS)
    assert issubclass(library.ReadTimeout, TIMEOUT_ERRORS)
