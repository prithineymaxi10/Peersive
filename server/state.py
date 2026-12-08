"""Process-wide runtime state: live event bus and the browser bridge."""
from __future__ import annotations

import queue
import threading
import time


class EventBus:
    """Fan-out of small JSON events to every connected SSE client."""

    def __init__(self) -> None:
        self._subs: set[queue.Queue] = set()
        self._lock = threading.Lock()

    def subscribe(self) -> queue.Queue:
        q: queue.Queue = queue.Queue(maxsize=200)
        with self._lock:
            self._subs.add(q)
        return q

    def unsubscribe(self, q: queue.Queue) -> None:
        with self._lock:
            self._subs.discard(q)

    def publish(self, event: dict) -> None:
        with self._lock:
            subs = list(self._subs)
        for q in subs:
            try:
                q.put_nowait(event)
            except queue.Full:
                pass


class Bridge:
    """Latest tab reported by the optional browser extension, plus a pending redirect command."""

    FRESH_SECONDS = 6.0

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.tab: dict | None = None
        self.seen_at = 0.0
        self.pending_redirect: str | None = None
        self.pending_notice: dict | None = None

    def update(self, tab: dict) -> None:
        with self._lock:
            self.tab, self.seen_at = tab, time.time()

    def fresh(self) -> dict | None:
        with self._lock:
            if self.tab and time.time() - self.seen_at < self.FRESH_SECONDS:
                return dict(self.tab)
        return None

    def connected(self) -> bool:
        return self.fresh() is not None

    def request_notice(self, notice: dict) -> None:
        """Ask the extension to warn on the page itself for N seconds, then go to notice['redirect']."""
        with self._lock:
            self.pending_notice, self.pending_redirect = notice, notice.get("redirect")

    def request_redirect(self, url: str) -> None:
        self.request_notice({"redirect": url, "seconds": 0})

    def take_notice(self) -> dict | None:
        with self._lock:
            n, self.pending_notice, self.pending_redirect = self.pending_notice, None, None
            return n

    def take_redirect(self) -> str | None:
        n = self.take_notice()
        return n.get("redirect") if n else None


bus = EventBus()
bridge = Bridge()
