"""Shared fixtures for tests that need a real Tk window.

Creating a second Tcl/Tk interpreter in one pytest process fails
intermittently ("Can't find a usable init.tcl", msgcat errors inside
tk.tcl), so all GUI tests drive one application window for the session.
"""

from __future__ import annotations

import time
import tkinter

import pytest


def pump_until(app, condition, timeout: float = 10.0) -> bool:
    """Process Tk events until condition() holds; False on timeout."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        app.update()
        if condition():
            return True
        time.sleep(0.01)
    return False


def status_text(app) -> str:
    return app.status_bar.status_label.cget("text")


@pytest.fixture(scope="session")
def tk_app(tmp_path_factory):
    import main
    from winget_runner import ScanResult

    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("LOCALAPPDATA", str(tmp_path_factory.mktemp("appdata")))
        mp.setattr(main, "get_upgradable_packages", lambda: ScanResult(packages=[]))
        try:
            app = main.WingetUpgradeApp()
        except tkinter.TclError as exc:
            pytest.skip(f"Tk unavailable: {exc}")
        # Start every test from an idle window: let the startup scan finish.
        assert pump_until(app, lambda: status_text(app) == "All packages are up to date")
        yield app
        app._on_close()
