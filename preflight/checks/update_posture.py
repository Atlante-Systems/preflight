"""Check whether the operating system has pending security updates."""

from __future__ import annotations

from ..i18n import t
from ..models import Finding, Severity
from ..platform_utils import IS_LINUX, IS_MACOS, IS_WINDOWS, powershell, run_command

TITLE = "Update posture"
DESCRIPTION = "Reports pending OS updates without installing anything."

PS_SEARCH = (
    "try { $s = New-Object -ComObject Microsoft.Update.Searcher; "
    "$r = $s.Search('IsAssigned=1 and IsInstalled=0'); Write-Output $r.Count } "
    "catch { Write-Output 'ERROR' }"
)


def _windows_finding() -> Finding:
    code, out, err = powershell(PS_SEARCH, timeout=45)
    text = out.strip()
    if code != 0 or not text or text == "ERROR":
        return Finding(
            title=t("update.windows.unreadable_title"),
            detail=(err or t("update.windows.unreadable_detail")).strip(),
            severity=Severity.INFO,
            fix=t("update.windows.unreadable_fix"),
        )
    try:
        count = int(text.splitlines()[0])
    except ValueError:
        return Finding(
            title=t("update.windows.parse_title"),
            detail=t("update.windows.parse_detail", text=text[:120]),
            severity=Severity.INFO,
            fix=t("update.windows.parse_fix"),
        )

    if count == 0:
        return Finding(
            title=t("update.windows.none_title"),
            detail=t("update.windows.none_detail"),
            severity=Severity.OK,
        )
    return Finding(
        title=t("update.windows.pending_title", count=count),
        detail=t("update.windows.pending_detail"),
        severity=Severity.WARNING if count < 10 else Severity.CRITICAL,
        fix=t("update.windows.pending_fix"),
    )


def _linux_finding() -> Finding:
    code, out, _ = run_command(["apt", "list", "--upgradable"], timeout=30)
    if code == 0:
        lines = [line for line in out.splitlines() if "[upgradable" in line]
        count = len(lines)
        if count == 0:
            return Finding(
                title=t("update.linux.none_title"),
                detail=t("update.linux.none_detail"),
                severity=Severity.OK,
            )
        sample = ", ".join(line.split("/")[0] for line in lines[:8])
        return Finding(
            title=t("update.linux.pending_title", count=count),
            detail=t("update.linux.pending_detail", sample=sample),
            severity=Severity.WARNING,
            fix=t("update.linux.pending_fix"),
        )

    # Non-apt distributions: report honestly instead of guessing.
    return Finding(
        title=t("update.linux.unknown_title"),
        detail=t("update.linux.unknown_detail"),
        severity=Severity.INFO,
        fix=t("update.linux.unknown_fix"),
    )


def _macos_finding() -> Finding:
    code, out, _ = run_command(["softwareupdate", "-l"], timeout=45)
    if code != 0:
        return Finding(
            title=t("update.macos.failed_title"),
            detail=t("update.macos.failed_detail"),
            severity=Severity.INFO,
            fix=t("update.macos.failed_fix"),
        )
    count = out.count("Label:")
    if count == 0:
        return Finding(
            title=t("update.macos.none_title"),
            detail=t("update.macos.none_detail"),
            severity=Severity.OK,
        )
    return Finding(
        title=t("update.macos.pending_title", count=count),
        detail=t("update.macos.pending_detail"),
        severity=Severity.WARNING,
        fix=t("update.macos.failed_fix"),
    )


def run() -> list[Finding]:
    if IS_WINDOWS:
        return [_windows_finding()]
    if IS_LINUX:
        return [_linux_finding()]
    if IS_MACOS:
        return [_macos_finding()]
    return [
        Finding(
            title=t("update.other_title"),
            detail=t("update.other_detail"),
            severity=Severity.INFO,
        )
    ]
