"""Check whether a backup is configured, without reading backup contents."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

from ..i18n import t
from ..models import Finding, Severity
from ..platform_utils import (
    IS_LINUX,
    IS_MACOS,
    IS_WINDOWS,
    installed_windows_apps,
    run_command,
)
from ._common import finding as _shared_finding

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
    return _shared_finding(title, detail, severity, fix, guide=GUIDE)


def _file_history_configured() -> str | None:
    """Return a short evidence string when File History appears configured."""
    local = os.environ.get("LOCALAPPDATA")
    if local:
        config_dir = Path(local) / "Microsoft" / "Windows" / "FileHistory" / "Configuration"
        try:
            if config_dir.is_dir() and any(config_dir.glob("*.xml")):
                return t("backup.file_history.files")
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
                    return t("backup.file_history.setting", name=name)
    except OSError:
        pass
    return None


def _windows_finding() -> Finding:
    evidence = _file_history_configured()
    if evidence:
        return _finding(
            t("backup.file_history.title"),
            t("backup.file_history.detail", evidence=evidence),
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
            t("backup.app.title"),
            t("backup.app.detail", sample=sample),
            Severity.INFO,
            t("backup.app.fix"),
        )

    return _finding(
        t("backup.none.title"),
        t("backup.windows.none_detail"),
        Severity.WARNING,
        t("backup.windows.none_fix"),
    )


def _linux_finding() -> Finding:
    configs = sorted(
        str(Path(path).expanduser())
        for path in LINUX_CONFIG_PATHS
        if Path(path).expanduser().exists()
    )
    if configs:
        return _finding(
            t("backup.linux.config_title"),
            t("backup.linux.config_detail", sample=", ".join(configs[:4])),
            Severity.OK,
        )

    tools = sorted(tool for tool in LINUX_BACKUP_TOOLS if shutil.which(tool))
    if tools:
        return _finding(
            t("backup.app.title"),
            t("backup.app.detail", sample=", ".join(tools)),
            Severity.INFO,
            t("backup.app.fix"),
        )

    return _finding(
        t("backup.none.title"),
        t("backup.linux.none_detail"),
        Severity.WARNING,
        t("backup.linux.none_fix"),
    )


def _macos_finding() -> Finding:
    code, out, err = run_command(["tmutil", "destinationinfo"], timeout=15)
    text = (out + "\n" + err).strip()
    lowered = text.lower()

    if code == 0 and "no destinations configured" in lowered:
        return _finding(
            t("backup.macos.no_destination_title"),
            t("backup.macos.no_destination_detail"),
            Severity.WARNING,
            t("backup.macos.no_destination_fix"),
        )

    if code == 0 and any(marker in text for marker in ("Name", "Kind", "URL")):
        return _finding(
            t("backup.macos.destination_title"),
            t("backup.macos.destination_detail"),
            Severity.OK,
        )

    apps = [name for name in MACOS_BACKUP_APPS if Path("/Applications", f"{name}.app").exists()]
    if apps:
        return _finding(
            t("backup.app.title"),
            t("backup.app.detail", sample=", ".join(apps)),
            Severity.INFO,
            t("backup.macos.app_fix"),
        )

    return _finding(
        t("backup.macos.unknown_title"),
        t("backup.macos.unknown_detail"),
        Severity.INFO,
        t("backup.macos.unknown_fix"),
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
            t("backup.other_title"),
            t("backup.other_detail"),
            Severity.INFO,
        )
    ]
