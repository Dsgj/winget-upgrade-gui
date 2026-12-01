"""Tests for handing UI work from worker threads to the Tk thread."""

from __future__ import annotations

import threading

import config
from ui_dispatch import UiDispatcher


class FakeWidget:
    """Stands in for a Tk widget: records after() timers instead of running them."""

    def __init__(self) -> None:
        self.timers: dict[str, object] = {}
        self._next_id = 0

    def after(self, _ms: int, callback) -> str:
        self._next_id += 1
        timer_id = f"after#{self._next_id}"
        self.timers[timer_id] = callback
        return timer_id

    def after_cancel(self, timer_id: str) -> None:
        self.timers.pop(timer_id, None)

    def fire_timers(self) -> None:
        pending, self.timers = self.timers, {}
        for callback in pending.values():
            callback()


def test_posted_callbacks_run_in_order_on_the_next_tick():
    widget = FakeWidget()
    dispatcher = UiDispatcher(widget)
    dispatcher.start()
    ran: list[int] = []
    for i in range(3):
        dispatcher.post(lambda i=i: ran.append(i))
    assert ran == []  # nothing runs on the posting thread
    widget.fire_timers()
    assert ran == [0, 1, 2]


def test_posting_from_a_worker_thread_never_touches_the_widget():
    widget = FakeWidget()
    dispatcher = UiDispatcher(widget)
    worker = threading.Thread(target=lambda: dispatcher.post(lambda: None))
    worker.start()
    worker.join()
    assert widget.timers == {}


def test_failing_callback_does_not_stop_the_ones_after_it(caplog):
    widget = FakeWidget()
    dispatcher = UiDispatcher(widget)
    dispatcher.start()
    ran: list[str] = []

    def broken() -> None:
        raise RuntimeError("widget was destroyed")

    dispatcher.post(broken)
    dispatcher.post(lambda: ran.append("after"))
    widget.fire_timers()
    assert ran == ["after"]
    assert "widget was destroyed" in caplog.text
    assert widget.timers  # still polling


def test_large_backlog_is_spread_over_several_ticks():
    # A burst of output must not freeze the window: each tick has a budget.
    widget = FakeWidget()
    dispatcher = UiDispatcher(widget, budget_seconds=0.01)
    dispatcher.start()
    ran: list[int] = []

    def slow(i: int) -> None:
        threading.Event().wait(0.002)
        ran.append(i)

    for i in range(50):
        dispatcher.post(lambda i=i: slow(i))
    widget.fire_timers()
    assert 0 < len(ran) < 50
    while len(ran) < 50:
        widget.fire_timers()
    assert ran == list(range(50))


def test_stop_cancels_polling():
    widget = FakeWidget()
    dispatcher = UiDispatcher(widget)
    dispatcher.start()
    dispatcher.stop()
    assert widget.timers == {}
    dispatcher.post(lambda: None)  # must not raise after stop


def test_uncaught_worker_exception_is_logged(caplog, monkeypatch):
    # The windowed exe has no stderr, so the default hook prints nowhere.
    monkeypatch.setattr(threading, "excepthook", threading.excepthook)
    config.log_uncaught_thread_exceptions()

    def boom() -> None:
        raise RuntimeError("worker exploded")

    worker = threading.Thread(target=boom, name="winget-test")
    worker.start()
    worker.join()
    assert "worker exploded" in caplog.text
    assert "winget-test" in caplog.text
