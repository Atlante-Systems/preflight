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
    """Read startup items that are actually enabled.

    Reads the standard Run registry keys and both Startup folders, then removes
    items the user has disabled via Task Manager or Settings. Disabled items
    remain in the Run keys but are flagged in StartupApproved with a
    REG_BINARY first byte of 0x03.

    Each item is tracked by (name, origin) so that a disabled match in
    StartupOnly excludes the correct entry rather than every entry sharing a
    name.
    """
    import winreg  # only available on Windows

    # (name, origin) tuples. Origin is the StartupApproved subkey name such as
    # "Run" or "Run32", or "startup_folder:<path>" for folder entries.
    items: list[tuple[str, str]] = []

    keys = [
        # (root, path, origin_subkey)
        (
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Run",
            "Run",
        ),
        (
            winreg.HKEY_LOCAL_MACHINE,
            r"Software\Microsoft\Windows\CurrentVersion\Run",
            "Run",
        ),
        (
            winreg.HKEY_LOCAL_MACHINE,
            r"Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Run",
            "Run32",
        ),
    ]
    for root, path, origin in keys:
        try:
            with winreg.OpenKey(root, path) as key:
                index = 0
                while True:
                    try:
                        name, _, _ = winreg.EnumValue(key, index)
                        items.append((name, origin))
                        index += 1
                    except OSError:
                        break
        except OSError:
            continue

    # Both user and common Startup folders.
    startup_dirs: list[Path] = []
    appdata = os.environ.get("APPDATA", "")
    if appdata:
        startup_dirs.append(
            Path(appdata)
            / "Microsoft"
            / "Windows"
            / "Start Menu"
            / "Programs"
            / "Startup"
        )
    allusers = os.environ.get("ALLUSERSPROFILE", "")
    if allusers:
        startup_dirs.append(
            Path(allusers)
            / "Microsoft"
            / "Windows"
            / "Start Menu"
            / "Programs"
            / "Startup"
        )

    for sdir in startup_dirs:
        if sdir.is_dir():
            try:
                for entry in sdir.iterdir():
                    if entry.is_file():
                        items.append((entry.name, f"startup_folder:{sdir}"))
            except OSError:
                pass

    # Load disabled states keyed by (origin, name).
    disabled = _windows_startup_approved_disabled()

    enabled_names = [name for name, origin in items if (origin, name) not in disabled]

    # 'RunOnce' entries are intentionally excluded: they are one-shot by design.
    return enabled_names, None


def _windows_startup_approved_disabled() -> set[tuple[str, str]]:
    """Return the set of (origin, name) tuples disabled via Task Manager / Settings.

    Correct registry location:
        Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\StartupApproved

    State byte meanings:
      - 0x02: Enabled
      - 0x03: Disabled
      - 0x01: Present but no Task Manager / Settings override (treated as enabled)
    """
    import winreg

    disabled: set[tuple[str, str]] = set()
    approved_roots = [
        (
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved",
        ),
        (
            winreg.HKEY_LOCAL_MACHINE,
            r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved",
        ),
    ]
    for root, path in approved_roots:
        root_label = "HKCU" if root == winreg.HKEY_CURRENT_USER else "HKLM"
        try:
            with winreg.OpenKey(root, path) as key:
                sub_index = 0
                while True:
                    try:
                        sub_name = winreg.EnumKey(key, sub_index)
                        sub_index += 1
                    except OSError:
                        break
                    # sub_name is "Run", "Run32", etc. -- used as the origin.
                    try:
                        with winreg.OpenKey(key, sub_name) as sub_key:
                            value_index = 0
                            while True:
                                try:
                                    value_name, value_data, _ = winreg.EnumValue(
                                        sub_key, value_index
                                    )
                                    value_index += 1
                                    if (
                                        isinstance(value_data, bytes)
                                        and len(value_data) > 0
                                        and value_data[0] == 0x03  # Disabled
                                    ):
                                        disabled.add((sub_name, value_name))
                                except OSError:
                                    break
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
