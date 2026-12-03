"""Look for a dedicated password manager without reading any vault."""

from __future__ import annotations

import shutil
from pathlib import Path

from ..models import Finding, Severity
from ..platform_utils import (
    IS_LINUX,
    IS_MACOS,
    IS_WINDOWS,
    installed_windows_apps,
)

TITLE = "Password manager"
DESCRIPTION = "Looks for a dedicated password manager without reading any vault."
GUIDE = "https://github.com/Atlante-Systems/preflight/blob/main/docs/guides/password-manager.md"

WINDOWS_NAMES = (
    "1password",
    "bitwarden",
    "dashlane",
    "keepass",
    "lastpass",
    "nordpass",
    "keeper password",
    "keeper security",
    "roboform",
    "enpass",
    "passbolt",
    "proton pass",
    "zoho vault",
    "stickypassword",
    "password depot",
    "safeincloud",
    "buttercup",
)

POSIX_BINARIES = (
    "keepassxc",
    "keepassx",
    "bitwarden",
    "1password",
    "op",
    "dashlane",
    "enpass",
    "lastpass",
    "pass",
    "gopass",
    "bw",
    "protonpass",
    "keeper",
)

POSIX_CONFIG_PATHS = (
    "~/.config/keepassxc",
    "~/.password-store",
    "~/.config/bitwarden",
    "~/.config/1password",
    "~/.config/enpass",
)

MACOS_APPS = (
    "1Password",
    "Bitwarden",
    "Dashlane",
    "KeePassXC",
    "KeePassX",
    "LastPass",
    "NordPass",
    "Keeper",
    "RoboForm",
    "Enpass",
    "Passbolt",
    "Proton Pass",
)


def _finding(
    title: str,
    detail: str,
    severity: Severity,
    fix: str | None = None,
) -> Finding:
    return Finding(title=title, detail=detail, severity=severity, fix=fix, fix_url=GUIDE)


def _matches_windows(name: str) -> bool:
    lowered = name.lower()
    return any(token in lowered for token in WINDOWS_NAMES)


def _windows_finding() -> Finding:
    matches = sorted({name for name in installed_windows_apps() if _matches_windows(name)})
    if matches:
        return _finding(
            "A password manager is installed",
            f"Found: {', '.join(matches[:4])}. Preflight only checks that it exists; "
            "it does not read or evaluate your vault.",
            Severity.OK,
        )
    return _finding(
        "No password manager was detected",
        "Preflight did not find a dedicated password manager. Reusing passwords is one of "
        "the easiest ways for one breach to spread to every account.",
        Severity.INFO,
        "Install a password manager and use a unique password for every site.",
    )


def _posix_finding() -> Finding:
    binaries = sorted(name for name in POSIX_BINARIES if shutil.which(name))
    configs = sorted(
        str(Path(path).expanduser())
        for path in POSIX_CONFIG_PATHS
        if Path(path).expanduser().exists()
    )
    found = binaries + configs
    if found:
        return _finding(
            "A password manager is installed",
            f"Found: {', '.join(found[:4])}. Preflight only checks that it exists; "
            "it does not read or evaluate your vault.",
            Severity.OK,
        )
    return _finding(
        "No password manager was detected",
        "Preflight did not find a dedicated password manager. Reusing passwords is one of "
        "the easiest ways for one breach to spread to every account.",
        Severity.INFO,
        "Install a password manager and use a unique password for every site.",
    )


def _macos_finding() -> Finding:
    apps = [name for name in MACOS_APPS if Path("/Applications", f"{name}.app").exists()]
    binaries = sorted(name for name in ("op", "bw", "pass", "keepassxc") if shutil.which(name))
    found = apps + binaries
    if found:
        return _finding(
            "A password manager is installed",
            f"Found: {', '.join(found[:4])}. Preflight only checks that it exists; "
            "it does not read or evaluate your vault.",
            Severity.OK,
        )
    return _finding(
        "No password manager was detected",
        "Preflight did not find a dedicated password manager. Reusing passwords is one of "
        "the easiest ways for one breach to spread to every account.",
        Severity.INFO,
        "Install a password manager and use a unique password for every site.",
    )


def run() -> list[Finding]:
    if IS_WINDOWS:
        return [_windows_finding()]
    if IS_LINUX:
        return [_posix_finding()]
    if IS_MACOS:
        return [_macos_finding()]
    return [
        _finding(
            "Password manager check is not implemented for this platform",
            "Preflight does not know how to look for password managers on this OS.",
            Severity.INFO,
        )
    ]
