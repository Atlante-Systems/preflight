"""Look for an excessive number of auto-start applications and services."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

from ..models import Finding, Severity
from ..platform_utils import IS_LINUX, IS_MACOS, IS_WINDOWS, run_command

TITLE = "Startup load"
DESCRIPTION = "Counts apps and services that start automatically."

HIGH_COUNT = 15


def _windows_names() -> tuple[list[str], str | None]:
    """Read the standard Run registry keys and the user Startup folder."""
    import winreg  # only available on Windows

    names: list[str] = []
    keys = [
        (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run"),
        (winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\Run"),
        (winreg.HKEY_LOCAL_MACHINE, r"Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Run"),
    ]
    for root, path in keys:
        try:
            with winreg.OpenKey(root, path) as key:
                index = 0
                while True:
                    try:
                        name, _, _ = winreg.EnumValue(key, index)
                        names.append(name)
                        index += 1
                    except OSError:
                        break
        except OSError:
            continue

    startup_dir = Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"
    if startup_dir.is_dir():
        names.extend(entry.name for entry in startup_dir.iterdir() if entry.is_file())

    # 'RunOnce' entries are intentionally excluded: they are one-shot by design.
    return names, None


def _linux_names() -> tuple[list[str], str | None]:
    names: list[str] = []
    autostart = Path.home() / ".config" / "autostart"
    if autostart.is_dir():
        names.extend(p.stem for p in autostart.glob("*.desktop") if p.is_file())

    code, out, err = run_command(
        ["systemctl", "--user", "list-unit-files", "--type=service", "--state=enabled", "--no-pager"],
        timeout=10,
    )
    if code == 0 and out:
        for line in out.splitlines()[1:]:
            parts = line.split()
            if parts:
                names.append(parts[0])
    elif not names:
        return [], (err or "systemd user services were unavailable.").strip()
    return names, None


def _macos_names() -> tuple[list[str], str | None]:
    agents = Path.home() / "Library" / "LaunchAgents"
    if not agents.is_dir():
        return [], "No user LaunchAgents directory was found."
    names = [p.stem for p in agents.glob("*.plist") if p.is_file()]
    return names, None


def run() -> list[Finding]:
    if IS_WINDOWS:
        names, error = _windows_names()
    elif IS_LINUX:
        names, error = _linux_names()
    elif IS_MACOS:
        names, error = _macos_names()
    else:
        return [
            Finding(
                title="Startup check is not implemented for this platform",
                detail="Preflight does not know where this OS stores auto-start entries.",
                severity=Severity.INFO,
            )
        ]

    if error and not names:
        return [
            Finding(
                title="Startup entries could not be read",
                detail=error,
                severity=Severity.INFO,
            )
        ]

    # De-duplicate while preserving order.
    unique = list(dict.fromkeys(names))
    count = len(unique)
    sample = ", ".join(unique[:10]) if unique else "none detected"
    suffix = "" if count <= 10 else f", and {count - 10} more"

    if count > HIGH_COUNT:
        return [
            Finding(
                title=f"{count} apps and services start automatically",
                detail=f"Examples: {sample}{suffix}. This can make boot slow and use memory all day.",
                severity=Severity.WARNING,
                fix=(
                    "In Windows, open Settings > Apps > Startup and disable what you do not need. "
                    "On Linux, disable unused user services with `systemctl --user disable NAME`."
                ),
                fix_url="https://learn.microsoft.com/windows/apps/design/settings/app-startup-settings",
            )
        ]

    return [
        Finding(
            title=f"{count} apps and services start automatically",
            detail=f"Examples: {sample}{suffix}. This is a reasonable number.",
            severity=Severity.OK,
        )
    ]
