"""Request IDs (API_SPEC §1): trace a request without logging its content.

A new ID is made for every request. An ``X-Request-ID`` sent by the client is
ignored: it is untrusted input.
"""

from __future__ import annotations

import uuid
from typing import Any

from starlette.requests import Request
from starlette.types import ASGIApp, Message, Receive, Scope, Send

REQUEST_ID_HEADER = "X-Request-ID"


def request_id_of(request: Request) -> str:
    """The current request's ID, or a new one if the middleware did not run."""
    request_id = getattr(request.state, "request_id", None)
    if isinstance(request_id, str):
        return request_id
    request_id = str(uuid.uuid4())
    request.state.request_id = request_id
    return request_id


class RequestIdMiddleware:
    """Pure ASGI middleware: stores the ID in the request state and adds the header."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = str(uuid.uuid4())
        state: dict[str, Any] = scope.setdefault("state", {})
        state["request_id"] = request_id
        header = (REQUEST_ID_HEADER.lower().encode(), request_id.encode())

        async def send_with_id(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = [
                    (k, v)
                    for k, v in message.get("headers", [])
                    if k.lower() != header[0]
                ]
                message["headers"] = [*headers, header]
            await send(message)

        await self.app(scope, receive, send_with_id)
