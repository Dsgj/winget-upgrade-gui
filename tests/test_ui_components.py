"""Widget behaviour that needs a real Tk root (the shared session window)."""

from __future__ import annotations

import pytest

from conftest import pump_until
from ui_components import ConfirmDialog, OutputConsole


@pytest.fixture
def prompt(tk_app):
    dialog = ConfirmDialog(tk_app, "Application is running", "Close it?", lambda _answer: None)
    yield dialog
    dialog.dismiss()


def is_topmost(dialog: ConfirmDialog) -> bool:
    return int(dialog.attributes("-topmost")) == 1


def test_prompt_opens_above_other_windows(prompt):
    # The prompt pauses a batch while the user is often working in the very
    # app it asks about; opened behind that window it would go unseen.
    assert is_topmost(prompt)


def test_prompt_does_not_stay_pinned_above_everything(tk_app, prompt):
    assert pump_until(tk_app, lambda: not is_topmost(prompt), timeout=3)


@pytest.fixture
def console(tk_app):
    widget = OutputConsole(tk_app)
    yield widget
    widget.destroy()


def console_lines(console: OutputConsole) -> list[str]:
    return console.textbox.get("1.0", "end-1c").split("\n")[:-1]


def test_console_keeps_only_the_most_recent_lines(console):
    # Long sessions must not grow the console (and its redraw cost) forever.
    total = OutputConsole.MAX_LINES + 250
    for i in range(total):
        console.append(f"line {i}")
    lines = console_lines(console)
    assert len(lines) == OutputConsole.MAX_LINES
    assert lines[0] == f"line {total - OutputConsole.MAX_LINES}"
    assert lines[-1] == f"line {total - 1}"


def test_console_cap_counts_lines_inside_multiline_text(console):
    # A scan's raw output arrives as one multi-line append.
    console.append("\n".join(f"row {i}" for i in range(OutputConsole.MAX_LINES + 10)))
    lines = console_lines(console)
    assert len(lines) == OutputConsole.MAX_LINES
    assert lines[-1] == f"row {OutputConsole.MAX_LINES + 9}"
