"""Behaviour of the main window that only shows up with a real Tk loop:
errors must never leave the UI stuck or vanish silently, and a prompt that
blocks a batch must be visible."""

from __future__ import annotations

import threading
from dataclasses import dataclass
from pathlib import Path

import pytest

import main
import process_guard
from conftest import pump_until, status_text
from winget_runner import Package


@dataclass
class FakeProcess:
    pid: int
    name: str


def test_crashing_scan_still_ends_the_busy_state(tk_app, monkeypatch):
    def crashing_scan():
        raise RuntimeError("parser exploded")

    monkeypatch.setattr(main, "get_upgradable_packages", crashing_scan)
    tk_app.refresh_packages()
    assert pump_until(tk_app, lambda: status_text(tk_app) == "Scan failed")
    assert tk_app.busy is None


def test_error_in_a_ui_callback_is_logged_and_shown(tk_app, caplog):
    def broken_callback():
        raise ValueError("widget state is inconsistent")

    tk_app.after(0, broken_callback)
    assert pump_until(tk_app, lambda: "widget state is inconsistent" in caplog.text)
    assert "Unexpected error" in status_text(tk_app)


@pytest.fixture
def running_app_prompt(tk_app, monkeypatch):
    """The next preflight finds a running process; the prompt is recorded."""
    shown: dict[str, object] = {}
    closed: list[dict] = []

    class FakeDialog:
        answer = False

        def __init__(self, parent, title, message, on_answer):
            shown["parent_state"] = parent.state()
            shown["message"] = message
            on_answer(FakeDialog.answer)

        def dismiss(self):
            pass

    def fake_close(processes, grace_seconds=5.0, protected_pids=None):
        closed.append({"processes": processes, "grace_seconds": grace_seconds})
        return []

    monkeypatch.setattr(main, "ConfirmDialog", FakeDialog)
    monkeypatch.setattr(process_guard, "find_install_dirs", lambda name: [Path("C:/Fake")])
    monkeypatch.setattr(
        process_guard,
        "find_running_processes",
        lambda dirs, exclude_pids=None: [FakeProcess(4242, "FakeApp.exe")],
    )
    monkeypatch.setattr(process_guard, "close_processes", fake_close)

    def run_preflight(answer: bool) -> None:
        FakeDialog.answer = answer
        pkg = Package("Fake App", "Fake.App", "1.0", "2.0", "winget")
        worker = threading.Thread(target=tk_app._preflight_close_running, args=(pkg,))
        worker.start()
        assert pump_until(tk_app, lambda: not worker.is_alive())

    return run_preflight, shown, closed


def test_close_prompt_restores_a_minimized_window(tk_app, running_app_prompt):
    # The prompt is a child of the main window: while that is minimized the
    # prompt is invisible and the batch silently waits for it.
    run_preflight, shown, _closed = running_app_prompt
    tk_app.iconify()
    tk_app.update()
    run_preflight(answer=False)
    assert shown["parent_state"] == "normal"


def test_close_prompt_warns_about_unsaved_work(running_app_prompt):
    run_preflight, shown, _closed = running_app_prompt
    run_preflight(answer=False)
    assert "unsaved" in shown["message"].lower()


def test_accepting_the_prompt_gives_apps_time_to_close(running_app_prompt):
    # Graceful close first: an app asking "save changes?" needs a moment
    # before it would be force-closed.
    run_preflight, _shown, closed = running_app_prompt
    run_preflight(answer=True)
    assert len(closed) == 1
    assert closed[0]["grace_seconds"] >= 10
