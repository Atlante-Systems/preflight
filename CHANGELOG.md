# Changelog

All notable changes to this project are documented here.

## [0.2.0] - 2026-12-03

Easy-to-run release.

- Added a standalone Windows `.exe` (PyInstaller, single file, no Python required)
- Added an Inno Setup installer with Start Menu and optional desktop shortcuts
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
