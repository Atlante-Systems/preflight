"""Look for an excessive number of auto-start applications and services."""

from __future__ import annotations

import os
from pathlib import Path

from ..i18n import t
from ..models import Finding, Severity
from ..platform_utils import IS_LINUX, IS_MACOS, IS_WINDOWS, run_command

TITLE = "Startup load"
DESCRIPTION = "Counts apps and services that start automatically."

HIGH_COUNT = 15


def _windows_names() -> tuple[list[str], str | None]:
    """Read the standard Run registry keys and the user Startup folder.

    Disabled startup items (turned off in Task Manager or Settings) remain in
    the ``Run`` keys but are flagged in ``StartupApproved``. Those flagged
    entries are excluded so the count reflects what actually starts. This uses
    raw strings for registry paths to avoid escape-sequence issues.
    """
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

    # Gather names that the user has explicitly disabled via Task Manager /
    # Settings. Windows stores these under StartupApproved\Run (and Run32 for
    # 32-bit apps) instead of removing them from the Run keys.
    disabled = _windows_startup_approved_disabled()

    names = [name for name in names if name not in disabled]

    # 'RunOnce' entries are intentionally excluded: they are one-shot by design.
    return names, None


def _windows_startup_approved_disabled() -> set[str]:
    """Return the set of startup names disabled via Task Manager / Settings.

    Windows stores the enabled/disabled state of each Run-key entry under
    StartupApproved\\Run (and StartupApproved\\Run32 for 32-bit apps)
    as a REG_BINARY value whose first byte encodes the state:
      - 0x03: enabled
      - 0x02: disabled by Task Manager / Settings
      - 0x01: present in Run but no Task Manager override
    """
    import winreg

    disabled: set[str] = set()
    approved_roots = [
        (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\StartupApproved"),
        (winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\StartupApproved"),
    ]
    for root, path in approved_roots:
        try:
            with winreg.OpenKey(root, path) as key:
                sub_index = 0
                while True:
                    try:
                        sub_name = winreg.EnumKey(key, sub_index)
                        sub_index += 1
                    except OSError:
                        break
                    # Each sub-key is "Run", "Run32", etc.
                    for sub_path in (sub_name, f"{sub_name}32"):
                        try:
                            with winreg.OpenKey(key, sub_path) as sub_key:
                                value_index = 0
                                while True:
                                    try:
                                        value_name, value_data, _ = winreg.EnumValue(sub_key, value_index)
                                        value_index += 1
                                    except OSError:
                                        break
                                        # First byte: 0x02 means disabled by Task Manager / Settings.
                                        if isinstance(value_data, bytes) and len(value_data) > 0 and value_data[0] == 0x02:
                                            disabled.add(value_name)
                        except OSError:
                            continue
        except OSError:
            continue

    return disabled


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
                title=t("startup.other_title"),
                detail=t("startup.other_detail"),
                severity=Severity.INFO,
            )
        ]

    if error and not names:
        return [
            Finding(
                title=t("startup.error_title"),
                detail=error,
                severity=Severity.INFO,
            )
        ]

    # De-duplicate while preserving order.
    unique = list(dict.fromkeys(names))
    count = len(unique)
    sample = ", ".join(unique[:10]) if unique else t("common.none_detected")
    suffix = t("common.and_more", count=count - 10) if count > 10 else ""

    if count > HIGH_COUNT:
        return [
            Finding(
                title=t("startup.count_title", count=count),
                detail=t("startup.high_detail", sample=sample, suffix=suffix),
                severity=Severity.WARNING,
                fix=t("startup.high_fix"),
                fix_url="https://learn.microsoft.com/windows/apps/design/settings/app-startup-settings",
            )
        ]

    return [
        Finding(
            title=t("startup.count_title", count=count),
            detail=t("startup.normal_detail", sample=sample, suffix=suffix),
            severity=Severity.OK,
        )
    ]
