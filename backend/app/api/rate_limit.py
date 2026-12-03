"""In-memory rate limit for ``POST /api/chat`` (API_SPEC §5, T-041).

A sliding one-minute window per client: the times of a client's recent accepted
requests are kept, and a request is refused when ``limit`` of them fall in the
last 60 seconds. Refused requests are not recorded, so a client that waits
recovers.

Privacy (RULES R5, ARCHITECTURE §7.5): client keys (IP addresses) and counts live
only in this process's memory. They are never logged or written to disk, and they
reset when the server restarts. Idle clients are swept away regularly, so memory
stays bounded by the clients seen in the last minute.

Limits are per server process: several workers would each count separately.

``SharedQuota`` (T-075, D-046) is a second limit shared by every client: it keeps
the whole server within the Gemini free-tier chat budget (D-029), a minute window
and a rolling day window. It stores only request times, never client keys.
"""

from __future__ import annotations

import math
import time
from collections import deque
from collections.abc import Callable

WINDOW_SECONDS = 60.0
DAY_SECONDS = 86400.0
SWEEP_EVERY = 256  # checks between sweeps of idle clients


class RateLimiter:
    def __init__(self, limit: int, clock: Callable[[], float] = time.monotonic) -> None:
        if limit < 1:
            raise ValueError("limit must be at least 1")
        self.limit = limit
        self._clock = clock
        self._requests: dict[str, deque[float]] = {}
        self._checks = 0

    def check(self, client: str) -> int | None:
        """Record a request and return ``None``, or return seconds to wait."""
        now = self._clock()
        self._checks += 1
        if self._checks % SWEEP_EVERY == 0:
            self._sweep(now)

        times = self._requests.setdefault(client, deque())
        while times and now - times[0] >= WINDOW_SECONDS:
            times.popleft()
        if len(times) >= self.limit:
            return max(1, math.ceil(times[0] + WINDOW_SECONDS - now))
        times.append(now)
        return None

    def tracked_clients(self) -> int:
        return len(self._requests)

    def _sweep(self, now: float) -> None:
        idle = [
            client
            for client, times in self._requests.items()
            if not times or now - times[-1] >= WINDOW_SECONDS
        ]
        for client in idle:
            del self._requests[client]


class SharedQuota:
    """One budget for all clients: ``per_minute`` in any 60 s and ``per_day`` in
    any 24 h. A request is refused when either window is full; only accepted
    requests are recorded, in both windows."""

    def __init__(
        self,
        per_minute: int,
        per_day: int,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if per_minute < 1 or per_day < 1:
            raise ValueError("limits must be at least 1")
        self.per_minute = per_minute
        self.per_day = per_day
        self._clock = clock
        self._minute: deque[float] = deque()
        self._day: deque[float] = deque()

    def check(self) -> int | None:
        """Record a request and return ``None``, or return seconds to wait."""
        now = self._clock()
        waits = [
            wait
            for wait in (
                _window_wait(self._minute, self.per_minute, WINDOW_SECONDS, now),
                _window_wait(self._day, self.per_day, DAY_SECONDS, now),
            )
            if wait is not None
        ]
        if waits:
            return max(waits)
        self._minute.append(now)
        self._day.append(now)
        return None


def _window_wait(
    times: deque[float], limit: int, window: float, now: float
) -> int | None:
    """Drop expired times; return seconds until a slot frees, or ``None``."""
    while times and now - times[0] >= window:
        times.popleft()
    if len(times) >= limit:
        return max(1, math.ceil(times[0] + window - now))
    return None
