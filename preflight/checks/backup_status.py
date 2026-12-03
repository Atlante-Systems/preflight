"""Check whether a backup is configured, without reading backup contents."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

from ..models import Finding, Severity
from ..platform_utils import (
    IS_LINUX,
    IS_MACOS,
    IS_WINDOWS,
    installed_windows_apps,
    run_command,
)

TITLE = "Backup status"
DESCRIPTION = "Looks for a configured backup without reading backup contents."
GUIDE = "https://github.com/Atlante-Systems/preflight/blob/main/docs/guides/backup-status.md"

WINDOWS_BACKUP_APPS = (
    "backblaze",
    "acronis",
    "macrium",
    "veeam",
    "duplicati",
    "easeus",
    "aomei",
    "cobian",
    "urbackup",
    "paragon backup",
    "windows server backup",
    "nakivo",
    "arcserve",
)

LINUX_BACKUP_TOOLS = (
    "timeshift",
    "borg",
    "restic",
    "duplicity",
    "deja-dup",
    "backintime",
    "rsnapshot",
)

LINUX_CONFIG_PATHS = (
    "~/.config/timeshift/timeshift.json",
    "/etc/timeshift/timeshift.json",
    "/etc/timeshift.json",
    "~/.config/deja-dup",
    "~/.config/backintime",
    "~/.config/restic",
    "~/.cache/restic",
    "~/.cache/duplicity",
    "/etc/rsnapshot.conf",
    "/etc/urbackup",
)

MACOS_BACKUP_APPS = (
    "Backblaze",
    "Carbon Copy Cloner",
    "Arq",
    "ChronoSync",
)


def _finding(
    title: str,
    detail: str,
    severity: Severity,
    fix: str | None = None,
) -> Finding:
    return Finding(title=title, detail=detail, severity=severity, fix=fix, fix_url=GUIDE)


def _file_history_configured() -> str | None:
    """Return a short evidence string when File History appears configured."""
    local = os.environ.get("LOCALAPPDATA")
    if local:
        config_dir = Path(local) / "Microsoft" / "Windows" / "FileHistory" / "Configuration"
        try:
            if config_dir.is_dir() and any(config_dir.glob("*.xml")):
                return "File History configuration files are present"
        except OSError:
            pass

    try:
        import winreg  # only available on Windows

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\FileHistory",
        ) as key:
            index = 0
            while True:
                try:
                    name, value, _ = winreg.EnumValue(key, index)
                except OSError:
                    break
                index += 1
                lowered = name.lower()
                if value and ("target" in lowered or "drive" in lowered):
                    return f"File History setting '{name}' is configured"
    except OSError:
        pass
    return None


def _windows_finding() -> Finding:
    evidence = _file_history_configured()
    if evidence:
        return _finding(
            "File History is configured",
            f"{evidence}. Preflight only confirms the setting exists; it does not read your files.",
            Severity.OK,
        )

    installed = sorted(
        {
            name
            for name in installed_windows_apps()
            if any(token in name.lower() for token in WINDOWS_BACKUP_APPS)
        }
    )
    if installed:
        sample = ", ".join(installed[:4])
        return _finding(
            "Backup software is installed",
            f"Found: {sample}. Preflight cannot confirm that a backup job has run. "
            "Open the app and check its last backup.",
            Severity.INFO,
            "Run a test backup and confirm that it completes.",
        )

    return _finding(
        "No backup configuration was found",
        "Preflight found no File History configuration and no common backup app. "
        "A failed disk or ransomware could erase everything.",
        Severity.WARNING,
        "Turn on File History or install a backup app, then confirm one backup completes.",
    )


def _linux_finding() -> Finding:
    configs = sorted(
        str(Path(path).expanduser())
        for path in LINUX_CONFIG_PATHS
        if Path(path).expanduser().exists()
    )
    if configs:
        sample = ", ".join(configs[:4])
        return _finding(
            "Backup configuration found",
            f"Found: {sample}. Preflight only checks that the configuration exists; "
            "it does not read backup contents.",
            Severity.OK,
        )

    tools = sorted(tool for tool in LINUX_BACKUP_TOOLS if shutil.which(tool))
    if tools:
        return _finding(
            "Backup software is installed",
            f"Found: {', '.join(tools)}. Preflight cannot confirm that a backup job has run.",
            Severity.INFO,
            "Open the backup tool and confirm that the latest backup completed.",
        )

    return _finding(
        "No backup configuration was found",
        "Preflight found no Timeshift, deja-dup, Back In Time, restic, borg, or duplicity "
        "configuration. A failed disk could erase everything.",
        Severity.WARNING,
        "Set up Timeshift or a backup tool, then confirm one backup completes.",
    )


def _macos_finding() -> Finding:
    code, out, err = run_command(["tmutil", "destinationinfo"], timeout=15)
    text = (out + "\n" + err).strip()
    lowered = text.lower()

    if code == 0 and "no destinations configured" in lowered:
        return _finding(
            "No Time Machine destination is configured",
            "Time Machine is the built-in backup tool on macOS, and it has no destination.",
            Severity.WARNING,
            "Open System Settings > General > Time Machine and choose a backup disk.",
        )

    if code == 0 and any(marker in text for marker in ("Name", "Kind", "URL")):
        return _finding(
            "Time Machine has a backup destination",
            "A Time Machine destination is configured. Preflight does not read backup contents.",
            Severity.OK,
        )

    apps = [name for name in MACOS_BACKUP_APPS if Path("/Applications", f"{name}.app").exists()]
    if apps:
        return _finding(
            "Backup software is installed",
            f"Found: {', '.join(apps)}. Preflight cannot confirm that a backup job has run.",
            Severity.INFO,
            "Open the backup app and confirm that the latest backup completed.",
        )

    return _finding(
        "Backup status could not be determined",
        "Preflight could not read Time Machine destinations and found no common backup app.",
        Severity.INFO,
        "Open System Settings > General > Time Machine and check the backup status.",
    )


def run() -> list[Finding]:
    if IS_WINDOWS:
        return [_windows_finding()]
    if IS_LINUX:
        return [_linux_finding()]
    if IS_MACOS:
        return [_macos_finding()]
    return [
        _finding(
            "Backup check is not implemented for this platform",
            "Preflight does not know where this OS stores backup settings.",
            Severity.INFO,
        )
    ]
