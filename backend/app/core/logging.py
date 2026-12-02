"""Logging set-up: metadata only (RULES R5, ARCHITECTURE §7.5, T-042).

- The ``app`` loggers write one line per event with a UTC timestamp.
- Uvicorn's access log is turned off: it records client IP addresses. The chat
  route writes its own metadata line instead (``app.chat``).
- Uvicorn's crash reports are cut down to the error type: an exception message
  or traceback can contain request content (for example, Pydantic errors include
  the input values).
"""

from __future__ import annotations

import logging
import sys
import time

APP_LOGGER = "app"
_FORMAT = "%(asctime)s %(levelname)s %(name)s %(message)s"


class _UTCFormatter(logging.Formatter):
    def formatTime(  # noqa: N802 (logging API name)
        self, record: logging.LogRecord, datefmt: str | None = None
    ) -> str:
        return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(record.created))


def error_type(error: BaseException | None) -> str:
    """An exception's type with its top-level package, never its message.

    For example ``httpx2.RemoteProtocolError``; built-in errors keep their plain
    name (``ValueError``). Two libraries can share a class name, so the package
    shows where an error came from (D-027).
    """
    if error is None:
        return "unknown"
    package = type(error).__module__.split(".")[0]
    name = type(error).__qualname__
    return name if package == "builtins" else f"{package}.{name}"


class CrashReportFilter(logging.Filter):
    """Replaces an exception's message and traceback with its type name."""

    def filter(self, record: logging.LogRecord) -> bool:
        if record.exc_info:
            error = record.exc_info[1]
            record.msg = "unhandled error type=%s"
            record.args = (error_type(error),)
            record.exc_info = None
            record.exc_text = None
            record.stack_info = None
        return True


def configure_logging(level: int = logging.INFO) -> None:
    """Call once at server start-up. Safe to call again."""
    app_logger = logging.getLogger(APP_LOGGER)
    app_logger.setLevel(level)
    if not any(getattr(h, "_knowledgeops", False) for h in app_logger.handlers):
        handler = logging.StreamHandler(sys.stderr)
        handler.setFormatter(_UTCFormatter(_FORMAT))
        handler._knowledgeops = True  # type: ignore[attr-defined]
        app_logger.addHandler(handler)

    logging.getLogger("uvicorn.access").disabled = True
    uvicorn_error = logging.getLogger("uvicorn.error")
    if not any(isinstance(f, CrashReportFilter) for f in uvicorn_error.filters):
        uvicorn_error.addFilter(CrashReportFilter())
