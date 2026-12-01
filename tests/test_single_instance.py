"""Tests for the single-instance guard: two copies of the app would run two
winget installs at once and race on config.json."""

from __future__ import annotations

import ctypes
import subprocess
import sys
import uuid
from ctypes import wintypes
from pathlib import Path

import single_instance

REPO_ROOT = Path(__file__).resolve().parent.parent


def unique_name() -> str:
    return f"Local\\WingetUpgradeManager.Test.{uuid.uuid4()}"


def test_first_instance_is_not_blocked():
    lock = single_instance.InstanceLock(unique_name())
    try:
        assert not lock.already_running
    finally:
        lock.release()


def test_second_process_sees_the_running_instance():
    name = unique_name()
    lock = single_instance.InstanceLock(name)
    try:
        probe = subprocess.run(
            [
                sys.executable,
                "-c",
                "import sys, single_instance; "
                "print(single_instance.InstanceLock(sys.argv[1]).already_running)",
                name,
            ],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            timeout=30,
            check=True,
        )
    finally:
        lock.release()
    assert probe.stdout.strip() == "True"


def test_lock_is_free_again_after_release():
    name = unique_name()
    single_instance.InstanceLock(name).release()
    again = single_instance.InstanceLock(name)
    try:
        assert not again.already_running
    finally:
        again.release()


def test_failed_check_never_blocks_startup():
    # Another kind of object already owns the name, so CreateMutexW fails
    # (ERROR_INVALID_HANDLE). That is not a running copy of the app: the
    # guard must fail open rather than refuse to start.
    name = unique_name()
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateEventW.argtypes = (
        wintypes.LPVOID, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR
    )
    kernel32.CreateEventW.restype = wintypes.HANDLE
    kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
    event = kernel32.CreateEventW(None, True, False, name)
    assert event
    try:
        lock = single_instance.InstanceLock(name)
        assert not lock.already_running
        lock.release()
    finally:
        kernel32.CloseHandle(event)


def test_activate_window_reports_missing_window():
    assert single_instance.activate_window(f"No such window {uuid.uuid4()}") is False
