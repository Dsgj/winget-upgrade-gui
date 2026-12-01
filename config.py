"""Persistent user settings and logging, stored under %LOCALAPPDATA%\\WingetUpgradeManager."""

from __future__ import annotations

import contextlib
import json
import logging
import logging.handlers
import os
import sys
import threading
from pathlib import Path

APP_DIR_NAME = "WingetUpgradeManager"

DEFAULTS = {
    "appearance": "dark",  # "system" | "light" | "dark"
    "skipped_ids": [],  # package IDs deselected by the user, remembered across scans
}

APPEARANCES = ("system", "light", "dark")

logger = logging.getLogger(__name__)


def config_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home())
    directory = Path(base) / APP_DIR_NAME
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def config_path() -> Path:
    return config_dir() / "config.json"


def log_path() -> Path:
    return config_dir() / "app.log"


def _sanitize(data: dict) -> dict:
    """Replace missing or malformed values with defaults; keep unknown keys,
    which a newer version of the app may have written."""
    result = dict(data)
    if result.get("appearance") not in APPEARANCES:
        result["appearance"] = DEFAULTS["appearance"]
    ids = result.get("skipped_ids")
    result["skipped_ids"] = (
        [i for i in ids if isinstance(i, str) and i.strip()] if isinstance(ids, list) else []
    )
    return result


def load_config() -> dict:
    """Read the settings. Never raises: a damaged file means defaults."""
    data: object = {}
    try:
        # utf-8-sig also accepts the BOM Notepad writes for "UTF-8 with BOM".
        data = json.loads(config_path().read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        pass
    except (OSError, ValueError) as exc:  # ValueError: bad JSON or not UTF-8
        logger.warning("Could not read config, using defaults: %s", exc)
    return _sanitize(data if isinstance(data, dict) else {})


def save_config(config: dict) -> None:
    """Write the settings atomically: a crash, full disk or locked file
    leaves the previous config intact instead of a truncated one."""
    tmp: Path | None = None
    try:
        target = config_path()
        tmp = target.with_name(target.name + ".tmp")
        tmp.write_text(json.dumps(config, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, target)
    except (OSError, TypeError, ValueError) as exc:
        logger.warning("Could not save config: %s", exc)
        if tmp is not None:
            with contextlib.suppress(OSError):
                tmp.unlink(missing_ok=True)


def setup_logging() -> None:
    """Log to a small rotating file so failed upgrades can be diagnosed.

    Never raises: an unwritable profile must not stop the app from starting.
    """
    handler: logging.Handler
    try:
        handler = logging.handlers.RotatingFileHandler(
            log_path(), maxBytes=512 * 1024, backupCount=2, encoding="utf-8"
        )
    except OSError:
        # The windowed exe has no stderr; then logging goes nowhere.
        handler = logging.StreamHandler() if sys.stderr else logging.NullHandler()
    handler.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    )
    logging.basicConfig(level=logging.INFO, handlers=[handler])


def log_uncaught_thread_exceptions() -> None:
    """Send exceptions that escape a worker thread to the log.

    The default hook prints to stderr, which the windowed exe does not have.
    """

    def hook(args: threading.ExceptHookArgs) -> None:
        if args.exc_type is SystemExit:
            return
        name = args.thread.name if args.thread is not None else "unknown"
        logger.error(
            "Unhandled error in thread %s",
            name,
            exc_info=(args.exc_type, args.exc_value, args.exc_traceback),
        )

    threading.excepthook = hook
