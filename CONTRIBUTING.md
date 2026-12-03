# Contributing to Winget Upgrade Manager

Thank you for your interest in contributing! 🎉

## How to Contribute

### Reporting Bugs

1. Check if the issue already exists in [Issues](../../issues)
2. If not, create a new issue with:
   - Clear description of the problem
   - Steps to reproduce
   - Expected vs actual behavior
   - App version (shown in the title bar), Windows version and display
     language, and the output of `winget --version`
   - The relevant part of `%LOCALAPPDATA%\WingetUpgradeManager\app.log`.
     It contains package names and install paths, so read it before you
     post it

### Suggesting Features

Open an issue with the `enhancement` label describing:

- What problem it solves
- Proposed solution
- Any alternatives considered

### Submitting Changes

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Make your changes
4. Run the checks below, and add a test for what you changed
5. Add an entry to [CHANGELOG.md](CHANGELOG.md)
6. Commit with clear messages (`git commit -m 'Add amazing feature'`)
7. Push to your fork (`git push origin feature/amazing-feature`)
8. Open a Pull Request

## Development Setup

The app targets Python 3.8 or higher. The test tools need Python 3.10 or
higher, and CI runs everything on Python 3.14 only.

```powershell
# Clone your fork
git clone https://github.com/YOUR_USERNAME/winget-upgrade-gui.git
cd winget-upgrade-gui

# Create virtual environment
python -m venv .venv
.\.venv\Scripts\Activate

# Install dependencies
pip install -r requirements.txt
pip install -r requirements-dev.txt

# Run the app
python main.py
```

## Checks

CI runs these three commands on every push and pull request, and all of
them must pass:

```powershell
ruff check .          # lint
python -m pytest -q   # tests
python build.py       # build smoke test
```

The GUI tests open a real window for a few seconds. They share one window
for the whole test session (the `tk_app` fixture in `tests/conftest.py`);
use that fixture instead of creating another Tk root, because a second one
in the same process fails intermittently.

## Code Style

- `ruff check .` must be clean; the rules are in [ruff.toml](ruff.toml)
  (line length 100)
- Keep the app importable on Python 3.8: a module that uses newer type
  hint syntax (`list[str]`, `str | None`) starts with
  `from __future__ import annotations`
- Use type hints where appropriate
- Add docstrings to functions and classes
- Keep functions focused and concise
- Text files use LF line endings

## Rules the Code Depends On

- **Never match winget's output by English words.** winget translates its
  headers and messages to the Windows display language. `winget_runner.py`
  finds the table columns from the header row, and decides success or
  failure from winget's return code.
- **Worker threads never call Tk**, not even `after()`. They hand UI work
  to the UI thread with `self._post(...)` (see `ui_dispatch.py`).
- **Closing other programs is guarded.** The safety rules are listed at
  the top of `process_guard.py` and covered by
  `tests/test_process_guard.py`.

## Releasing

`version.py` is the only place the version is set. A release is a new
version there, a matching CHANGELOG.md section, and a `vX.Y.Z` tag. The
tag starts the [release workflow](.github/workflows/release.yml), which
fails if the tag and `version.py` differ.

## Questions?

Feel free to open an issue for any questions!
