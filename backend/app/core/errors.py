"""The one error format for every endpoint (API_SPEC §4).

Error bodies hold a fixed, user-safe message: never input values, exception text, or
stack traces (RULES R5, §5).
"""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.request_id import REQUEST_ID_HEADER, request_id_of


class ErrorDetail(BaseModel):
    field: str
    reason: str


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


async def _unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    # Runs outside the request-ID middleware, so error_response sets the header.
    return error_response(request, 500, *_INTERNAL)


def add_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(StarletteHTTPException, _http_error)
    app.add_exception_handler(Exception, _unexpected_error)
