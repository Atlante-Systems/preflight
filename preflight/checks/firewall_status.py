"""Check whether the built-in firewall is enabled."""

from __future__ import annotations

import shutil

from ..i18n import t
from ..models import Finding, Severity
from ..platform_utils import (
    IS_LINUX,
    IS_MACOS,
    IS_WINDOWS,
    powershell_json,
    run_command,
)
from ._common import finding as _finding

TITLE = "Firewall status"
DESCRIPTION = "Checks whether the built-in firewall is enabled."

SOCKETFILTERFW = "/usr/libexec/ApplicationFirewall/socketfilterfw"

PS_PROFILES = "Get-NetFirewallProfile | Select-Object Name,Enabled | ConvertTo-Json -Compress"


def _on(source: str, state: str) -> Finding:
    return _finding(
        t("firewall.on_title"),
        t("firewall.on_detail", source=source, state=state),
        Severity.OK,
    )


def _off(source: str, state: str, fix_key: str) -> Finding:
    return _finding(
        t("firewall.off_title"),
        t("firewall.off_detail", source=source, state=state),
        Severity.WARNING,
        t(fix_key),
    )


def _unreadable() -> Finding:
    return _finding(
        t("firewall.unreadable_title"),
        t("firewall.unreadable_detail"),
        Severity.INFO,
        t("firewall.unreadable_fix"),
    )


def _is_enabled(value: object) -> bool:
    if isinstance(value, str):
        return value.strip().lower() in {"true", "1", "yes"}
    return bool(value)


def _windows_finding() -> Finding:
    rows = powershell_json(PS_PROFILES, timeout=20)
    if not rows:
        return _unreadable()
    disabled = [str(row.get("Name") or "?") for row in rows if not _is_enabled(row.get("Enabled"))]
    if disabled:
        return _off("Windows Defender Firewall", ", ".join(disabled), "firewall.off_fix_windows")
    return _on("Windows Defender Firewall", ", ".join(str(row.get("Name") or "?") for row in rows))


def _linux_finding() -> Finding:
    if shutil.which("ufw"):
        code, out, err = run_command(["ufw", "status"], timeout=10)
        text = (out + "\n" + err).lower()
        if code == 0 and "status: active" in text:
            return _on("ufw", "active")
        if code == 0 and "status: inactive" in text:
            return _off("ufw", "inactive", "firewall.off_fix_linux")
    if shutil.which("firewall-cmd"):
        code, out, err = run_command(["firewall-cmd", "--state"], timeout=10)
        text = (out + "\n" + err).strip().lower()
        if code == 0 and text == "running":
            return _on("firewalld", "running")
        if "not running" in text:
            return _off("firewalld", "not running", "firewall.off_fix_linux")
    return _unreadable()


def _macos_finding() -> Finding:
    code, out, err = run_command([SOCKETFILTERFW, "--getglobalstate"], timeout=10)
    text = (out + "\n" + err).lower()
    if "enabled" in text:
        return _on("Application Firewall", "enabled")
    if "disabled" in text:
        return _off("Application Firewall", "disabled", "firewall.off_fix_macos")
    return _unreadable()


def run() -> list[Finding]:
    if IS_WINDOWS:
        return [_windows_finding()]
    if IS_LINUX:
        return [_linux_finding()]
    if IS_MACOS:
        return [_macos_finding()]
    return [
        _finding(
            t("firewall.other_title"),
            t("firewall.other_detail"),
            Severity.INFO,
        )
    ]
