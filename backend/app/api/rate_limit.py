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
"""

from __future__ import annotations

import math
import time
from collections import deque
from collections.abc import Callable

WINDOW_SECONDS = 60.0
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
