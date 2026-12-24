"""In-memory limits that keep one client from using up the public server."""

import threading
import time
from collections import Counter, deque
from typing import Dict


def client_ip(connection) -> str:
    """Address of the caller. Behind Railway's proxy the socket address is the proxy itself."""
    real_ip = connection.headers.get("x-real-ip", "").strip()
    if real_ip:
        return real_ip
    # The last entry is the one our own proxy added; earlier ones can be forged by the caller
    forwarded = connection.headers.get("x-forwarded-for", "").split(",")[-1].strip()
    return forwarded or (connection.client.host if connection.client else "unknown")


class RateLimiter:
    """At most `limit` calls per client in any `window_seconds`."""

    def __init__(self, limit: int, window_seconds: float) -> None:
        self.limit = limit
        self.window = window_seconds
        self._calls: Dict[str, deque] = {}
        self._lock = threading.Lock()

    def allow(self, client: str) -> bool:
        now = time.monotonic()
        with self._lock:
            # Forget idle clients so the table cannot grow without bound
            if len(self._calls) > 1000:
                self._calls = {c: q for c, q in self._calls.items() if q and now - q[-1] < self.window}
            calls = self._calls.setdefault(client, deque())
            while calls and now - calls[0] >= self.window:
                calls.popleft()
            if len(calls) >= self.limit:
                return False
            calls.append(now)
            return True


class SlotCounter:
    """Caps how many sessions are open at once, in total and per client."""

    def __init__(self, total: int, per_client: int) -> None:
        self.total = total
        self.per_client = per_client
        self._open: Counter = Counter()
        self._lock = threading.Lock()

    def acquire(self, client: str) -> bool:
        with self._lock:
            if sum(self._open.values()) >= self.total or self._open[client] >= self.per_client:
                return False
            self._open[client] += 1
            return True

    def release(self, client: str) -> None:
        with self._lock:
            self._open[client] -= 1
            if self._open[client] <= 0:
                del self._open[client]
