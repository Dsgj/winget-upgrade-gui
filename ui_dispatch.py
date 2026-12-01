"""Hand UI work from worker threads to the Tk main thread."""

from __future__ import annotations

import logging
import queue
import time
from collections.abc import Callable

logger = logging.getLogger(__name__)


class UiDispatcher:
    """Run callbacks posted from any thread on the Tk thread.

    Worker threads must not call Tk themselves, not even ``after()``: it
    raises once the main loop has ended (window closed mid-upgrade) and
    makes the worker wait for the Tk thread. ``post()`` only touches a
    thread-safe queue, which the Tk thread drains on a short timer.
    """

    def __init__(
        self,
        widget,
        interval_ms: int = 50,
        budget_seconds: float = 0.05,
    ) -> None:
        self._widget = widget
        self._interval_ms = interval_ms
        self._budget_seconds = budget_seconds
        self._queue: queue.SimpleQueue[Callable[[], None]] = queue.SimpleQueue()
        self._timer: str | None = None
        self._stopped = False

    def post(self, callback: Callable[[], None]) -> None:
        """Queue callback for the Tk thread. Safe from any thread; never raises."""
        self._queue.put(callback)

    def start(self) -> None:
        """Begin polling. Call on the Tk thread."""
        self._stopped = False
        self._schedule()

    def stop(self) -> None:
        """Stop polling (before destroying the widget). Call on the Tk thread."""
        self._stopped = True
        if self._timer is not None:
            try:
                self._widget.after_cancel(self._timer)
            except Exception:
                pass  # widget already destroyed
            self._timer = None

    def _schedule(self) -> None:
        if not self._stopped:
            self._timer = self._widget.after(self._interval_ms, self._tick)

    def _tick(self) -> None:
        self._timer = None
        # A time budget keeps a burst of output from freezing the window;
        # whatever is left runs on the next tick.
        deadline = time.monotonic() + self._budget_seconds
        while time.monotonic() < deadline:
            try:
                callback = self._queue.get_nowait()
            except queue.Empty:
                break
            try:
                callback()
            except Exception:
                logger.exception("UI update failed")
        self._schedule()
