"""The one error format for every endpoint (API_SPEC §4).

Error bodies hold a fixed, user-safe message: never input values, exception text, or
stack traces (RULES R5, §5).
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.logging import error_type
from app.core.request_id import REQUEST_ID_HEADER, request_id_of

logger = logging.getLogger(__name__)


class ErrorDetail(BaseModel):
    field: str
    reason: str


# Pydantic error types mapped to API_SPEC §4 validation reasons. Anything else is
# reported as invalid_type.
_PYDANTIC_REASONS: dict[str, str] = {
    "missing": "missing",
    "extra_forbidden": "unexpected_field",
    "literal_error": "invalid_role",  # the only Literal in a request is the role
}
VALIDATION_MESSAGE = "The request is not valid."


class RequestRejected(Exception):
    """Raised by routes to answer with an API_SPEC §4 error.

    Carries only a code, a fixed message, and field/reason pairs: never input.
    """

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        details: list[ErrorDetail] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(code)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details
        self.headers = headers


def field_path(loc: Sequence[int | str]) -> str:
    """``("history", 2, "role")`` -> ``"history[2].role"``; empty -> ``"body"``."""
    path = ""
    for part in loc:
        if isinstance(part, int):
            path += f"[{part}]"
        else:
            path += f".{part}" if path else part
    return path or "body"


def details_from_pydantic(errors: Sequence[Any]) -> list[ErrorDetail]:
    """Field and reason only: Pydantic's ``input`` and ``msg`` are dropped."""
    details: list[ErrorDetail] = []
    for error in errors:
        loc = [p for p in error.get("loc", ()) if isinstance(p, int | str)]
        if loc and loc[0] == "body":  # FastAPI's own locations start with "body"
            loc = loc[1:]
        reason = _PYDANTIC_REASONS.get(str(error.get("type")), "invalid_type")
        if reason == "unexpected_field":
            # The unknown key is client-written text: name the object holding it.
            loc = loc[:-1]
        details.append(ErrorDetail(field=field_path(loc), reason=reason))
    return details


class ErrorBody(BaseModel):
    code: str
    message: str
    details: list[ErrorDetail] | None = None
    request_id: str


class ErrorResponse(BaseModel):
    error: ErrorBody


# Starlette HTTP errors we expect, as (code, message). Any other status is a bug in
# our code, so it is answered as an internal error.
_HTTP_ERRORS: dict[int, tuple[str, str]] = {
    404: ("endpoint_not_found", "This endpoint does not exist."),
    405: ("method_not_allowed", "This method is not allowed for this endpoint."),
}
_INTERNAL = ("internal_error", "Something went wrong. Please try again later.")


def error_response(
    request: Request,
    status_code: int,
    code: str,
    message: str,
    details: list[ErrorDetail] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    request_id = request_id_of(request)
    body = ErrorResponse(
        error=ErrorBody(
            code=code, message=message, details=details, request_id=request_id
        )
    )
    return JSONResponse(
        status_code=status_code,
        content=body.model_dump(exclude_none=True),
        headers={**(headers or {}), REQUEST_ID_HEADER: request_id},
    )


async def _http_error(request: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, StarletteHTTPException) or exc.status_code not in (
        _HTTP_ERRORS
    ):
        return error_response(request, 500, *_INTERNAL)
    code, message = _HTTP_ERRORS[exc.status_code]
    headers = {"Allow": exc.headers["Allow"]} if exc.headers else None
    return error_response(request, exc.status_code, code, message, headers=headers)


async def _rejected(request: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, RequestRejected):
        return error_response(request, 500, *_INTERNAL)
    return error_response(
        request,
        exc.status_code,
        exc.code,
        exc.message,
        details=exc.details,
        headers=exc.headers,
    )


async def _fastapi_validation_error(request: Request, exc: Exception) -> JSONResponse:
    # Safety net: routes parse their own bodies, but FastAPI's default 422 would
    # echo the input (API_SPEC §4, implementation note).
    errors = exc.errors() if isinstance(exc, RequestValidationError) else []
    return error_response(
        request,
        422,
        "validation_error",
        VALIDATION_MESSAGE,
        details=details_from_pydantic(errors),
    )


async def _unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    # Runs outside the request-ID middleware, so error_response sets the header.
    # Only the error type is logged: its message could contain request content.
    logger.error(
        "unhandled error type=%s request_id=%s",
        error_type(exc),
        request_id_of(request),
    )
    return error_response(request, 500, *_INTERNAL)


def add_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(StarletteHTTPException, _http_error)
    app.add_exception_handler(RequestRejected, _rejected)
    app.add_exception_handler(RequestValidationError, _fastapi_validation_error)
    app.add_exception_handler(Exception, _unexpected_error)
