# Changelog

All notable changes to this project are documented here.

## [Unreleased]

- Added read-only `firewall_status` check (Windows Defender Firewall profiles, ufw/firewalld, macOS Application Firewall)

## [0.5.5] - 2026-12-17

Fix startup load accuracy for disabled items.

- Windows startup check now reads the correct registry location
  (`Explorer\\StartupApproved`) and correctly interprets the state byte
  (0x03 = Disabled, 0x02 = Enabled)
- Each startup entry is tracked by its registry origin so disabled
  filtering only removes the matching entry, not every entry sharing a name
- Both the user and common Startup folders are scanned
- Disabled startup items are no longer counted as auto-starting

## [0.5.4] - 2026-12-17

Fix startup load count to exclude disabled items.

- Windows startup check now reads `StartupApproved\Run` (and `Run32`) so items disabled in Task Manager or Settings are no longer counted
- The count now reflects what actually starts automatically, not just what is listed in the registry

## [0.5.3] - 2026-12-17

Full Spanish documentation and a new logo.

- Spanish translations for every fix guide: backup status, disk encryption, browser extensions, local admin rights, password manager, and router defaults
- Each English guide links to its Spanish translation, and the guides index lists both languages side by side
- New project logo: shield with checkmark and subtle wing suggestion, in deep blue and white
- New `assets/icon.svg` as the source, with `make_icon.py` to regenerate `icon.png` and `icon.ico`

## [0.5.2] - 2026-12-07

Disk usage scanning: find the largest files and folders on any drive.

- New `preflight disk-usage` CLI command: list the top 10, 50, or 100 largest files and folders, with JSON, Markdown, and plain-text output
- New "Scan disk usage" button in the GUI with a path picker and top-N selector
- Disk scans run in the background with progress and cancel, never blocking the health check run
- Skips symlinks, junctions, pseudo-filesystems, and unreadable paths
- Merged Spanish translation for the browser extensions fix guide (thanks to Pau Gómez)

## [0.5.1] - 2026-12-06

Faster checks, sturdier reports, and a more consistent language experience.

- Run independent checks concurrently while keeping report order stable; set `PREFLIGHT_JOBS=1` to run sequentially
- Run the Windows BitLocker and CIM queries in parallel, and skip absent or network drives instead of probing every letter
- Load checks lazily so startup and `preflight --version` do not import every platform tool
- Accept UTF-8 reports with a byte-order mark and reject oversized or malformed reports with a readable error
- Redact UNC shares, bare drive letters, and common `/Users`, `/srv`, `/opt`, and `/var` paths
- Give findings language-independent keys so `diff` and `fleet` compare reports across English and Spanish
- Translate CLI argument errors and CSV column headers
- Refuse an unknown `--skip` check ID instead of silently ignoring it
- Keep GUI language changes consistent by disabling the selector during a run and re-running checks afterward
- Add a redaction option and a descriptive default filename to GUI exports
- Decode command output as UTF-8, keep trailing timestamps intact, and hide the console window behind the GUI
- Use system-neutral language throughout the interface, docs, and package metadata
- Updated documentation and added 28 regression tests, bringing the suite to 126

## [0.5.0] - 2026-12-05

A graphical app, in your language.

- Added a standard-library Tkinter graphical app for the double-click experience
- Added English and Spanish localisation for the GUI, CLI help, reports, severity labels, check titles, and every finding
- Added `--language en|es` to `check`, `baseline`, `diff`, `fleet`, and `list`, plus a `gui` subcommand
- Made `PREFLIGHT_LANG` set the default language for a session
- Added plugin discovery through the `preflight.checks` Python entry point group
- Added a docs site with the check catalogue and an add-a-check walkthrough
- Added false-positive and unsupported-OS issue templates
- Added `CONTRIBUTORS.md` and good-first-issue guidance
- Kept report generation local, read-only, and free of network requests

## [0.4.0] - 2026-12-05

Reports that travel.

- Added a self-contained HTML report with severity colours and print/PDF styling
- Added JSON and CSV export alongside Markdown and plain text
- Added a versioned JSON report schema for scripts and later comparisons
- Added `preflight baseline` for an explicit local baseline snapshot
- Added `preflight diff` for new, resolved, improved, and worsened findings
- Added `preflight fleet` for an anonymised multi-system summary
- Added `--redact` to replace hostnames and common drive or mount labels
- Neutralised spreadsheet formulas in CSV cells before export
- Added 19 new tests, bringing the suite to 67
- Clarified unsigned releases and false-positive guidance in the README
- Kept report generation local, read-only, and free of network requests

## [0.3.0] - 2026-12-03

Broader checks and a permissive installer toolchain.

- Added `backup_status` for File History, Time Machine, Timeshift, deja-dup, and common backup apps
- Added `disk_encryption` for BitLocker, LUKS, and FileVault
- Added `browser_extensions` with broad-permission flags and an "unknown = not judged" rule
- Added `local_admin` for daily-account administrator rights
- Added `router_defaults` with a gateway address and a manual password reminder. It never connects to the router.
- Added `password_manager` for dedicated password manager presence
- Added a plain-English fix guide in `docs/guides/` for every new finding
- Switched the Windows installer from Inno Setup to NSIS, which is free for commercial use
- Added AppStream metadata to the AppImage
- Added 22 new tests, bringing the suite to 48
- Updated the README check table, download names, roadmap, and offline guarantees

## [0.2.0] - 2026-12-03

Easy-to-run release.

- Added a standalone Windows `.exe` (PyInstaller, single file, no Python required)
- Added an Inno Setup installer with Start Menu and optional shortcuts
- Added a Linux AppImage build
- Added a release workflow that publishes the `.exe`, installer, AppImage, and `SHA256SUMS.txt` on every `v*` tag
- Added optional code signing support for Windows builds via repository secrets
- Added a custom application icon, generated reproducibly from `assets/make_icon.py`
- Double-clicking the executable now runs every check, opens the report, and pauses
- Added `PREFLIGHT_NO_OPEN` and `PREFLIGHT_NO_PAUSE` environment flags for automation
- Made the offline, no-telemetry guarantee prominent in the README
- Added `requirements-build.txt` and full build instructions

## [0.1.0] - 2026-12-03

First public release.

- Added `os_support` check for Windows 10 end-of-support and Linux distro EOL dates
- Added `disk_health` check with SMART status and free-space warnings
- Added `startup_load` check for auto-start apps and services
- Added `update_posture` check for pending OS updates
- Added Markdown and plain-text report output
- Added `--only`, `--skip`, `--format`, and `--fail-on` options
- Added contributor guide and check-idea issue template
