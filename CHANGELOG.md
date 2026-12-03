# Changelog

All notable changes to this project are documented here.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [1.0.1] - 2026-12-03

### Fixed

- Closing an app before its upgrade now asks every window of the app to
  close. Until now the request reached only the app's topmost window, so
  an app that keeps a small always-on-top window (SumatraPDF's tooltip,
  for example) never received it and was force-closed after 10 seconds,
  with no chance to ask about unsaved work.

## [1.0.0] - 2026-12-03

### Upgrading packages

- Lists the packages winget can upgrade, with a checkbox per package,
  **Upgrade Selected**, a *Select all* toggle and a **Cancel** button for
  batches. Deselected packages are remembered across scans.
- Shows pinned packages, deselected by default.
- Matches the package ID exactly (`--exact`), so an ID contained in
  another package's ID cannot hit the wrong package. A package installed
  twice (for example x86 and x64) is listed once.
- Explains why an upgrade failed (app running, needs admin, disk full,
  pinned, no network, outdated App Installer, Microsoft Store failure,
  …), based on winget's return codes. A result that needs a reboot is
  reported separately from a failure.
- Works on localized Windows: winget's output is parsed by its structure,
  not by English header words, and wide (CJK) characters are handled.

### Closing apps that are in use

- Before an upgrade, the app's running processes trigger a yes/no prompt
  to close them: a graceful window close first, then a forced close after
  10 seconds for whatever is left. Declining upgrades anyway.
- Never closes this app or its ancestors, never matches shared install
  roots (Windows, Program Files, the user profile, AppData), requires the
  package name to match exactly or with only a version suffix, and
  re-checks the process before closing it.

### Interface

- Dark, light and system themes, remembered in
  `%LOCALAPPDATA%\WingetUpgradeManager\config.json`.
- Live output console (the most recent 5,000 lines), progress per package
  and for the whole batch, and loading, empty and error states in the
  package list.
- One window: starting the app while it is open brings the open window to
  the front.

### Reliability

- A scan cannot hang on a source-agreement prompt (non-interactive flags,
  180 s timeout), and an unexpected error ends the busy state with "Scan
  failed".
- Errors are written to a rotating log at
  `%LOCALAPPDATA%\WingetUpgradeManager\app.log`.
- Settings are validated on load and saved atomically. An unwritable app
  data folder does not stop the app from starting.

### Build and release

- The exe is built by GitHub Actions from a version tag, after lint and
  tests, and is published with a SHA-256 checksum file and a build
  provenance attestation.
- Dependencies are pinned to exact versions and the workflow actions to
  commit SHAs; Dependabot proposes the updates.
