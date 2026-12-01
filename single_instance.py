"""Keep one copy of the app running per Windows session.

Two copies would start two winget installs at once (winget then fails with
"another installation is in progress") and race on config.json.
"""

from __future__ import annotations

import ctypes
import logging
from ctypes import wintypes

logger = logging.getLogger(__name__)

# Local\ = per logon session, so other users on the same PC are unaffected.
# Keep this name stable across versions.
MUTEX_NAME = "Local\\WingetUpgradeManager.SingleInstance"

ERROR_ACCESS_DENIED = 5
ERROR_ALREADY_EXISTS = 183
SW_RESTORE = 9
MB_ICONINFORMATION = 0x40
MB_SETFOREGROUND = 0x10000

_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_kernel32.CreateMutexW.argtypes = (wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR)
_kernel32.CreateMutexW.restype = wintypes.HANDLE
_kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
_kernel32.CloseHandle.restype = wintypes.BOOL

_user32 = ctypes.WinDLL("user32", use_last_error=True)
_user32.FindWindowW.argtypes = (wintypes.LPCWSTR, wintypes.LPCWSTR)
_user32.FindWindowW.restype = wintypes.HWND
_user32.IsIconic.argtypes = (wintypes.HWND,)
_user32.IsIconic.restype = wintypes.BOOL
_user32.ShowWindow.argtypes = (wintypes.HWND, ctypes.c_int)
_user32.ShowWindow.restype = wintypes.BOOL
_user32.SetForegroundWindow.argtypes = (wintypes.HWND,)
_user32.SetForegroundWindow.restype = wintypes.BOOL
_user32.MessageBoxW.argtypes = (wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.UINT)
_user32.MessageBoxW.restype = ctypes.c_int


class InstanceLock:
    """A named mutex held for the lifetime of the process.

    ``already_running`` is True when another copy holds it. If the check
    itself fails, the lock fails open: refusing to start would be worse.
    """

    def __init__(self, name: str = MUTEX_NAME) -> None:
        self._handle: int | None = None
        self.already_running = False

        ctypes.set_last_error(0)
        handle = _kernel32.CreateMutexW(None, False, name)
        error = ctypes.get_last_error()
        if not handle:
            # Access denied: the mutex exists but belongs to a copy running
            # in another security context (e.g. elevated) — still a copy.
            self.already_running = error == ERROR_ACCESS_DENIED
            if not self.already_running:
                logger.warning("Single-instance check unavailable (error %d)", error)
            return
        if error == ERROR_ALREADY_EXISTS:
            _kernel32.CloseHandle(handle)
            self.already_running = True
            return
        self._handle = handle

    def release(self) -> None:
        if self._handle:
            _kernel32.CloseHandle(self._handle)
            self._handle = None


def activate_window(title: str) -> bool:
    """Restore and focus the top-level window with exactly this title.

    False when there is no such window or Windows refused to focus it
    (e.g. it belongs to an elevated process).
    """
    hwnd = _user32.FindWindowW(None, title)
    if not hwnd:
        return False
    if _user32.IsIconic(hwnd):
        _user32.ShowWindow(hwnd, SW_RESTORE)
    return bool(_user32.SetForegroundWindow(hwnd))


def show_message(title: str, text: str) -> None:
    """Native message box; usable before (or without) a Tk root."""
    _user32.MessageBoxW(None, text, title, MB_ICONINFORMATION | MB_SETFOREGROUND)
