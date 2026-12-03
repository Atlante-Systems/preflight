"""Check whether the operating system has pending security updates."""

from __future__ import annotations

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
            title="Windows Update status could not be checked",
            detail=(err or "The Windows Update COM interface did not respond.").strip(),
            severity=Severity.INFO,
            fix="Open Settings > Windows Update to see if anything is pending.",
        )
    try:
        count = int(text.splitlines()[0])
    except ValueError:
        return Finding(
            title="Windows Update status could not be parsed",
            detail=f"Unexpected response: {text[:120]}",
            severity=Severity.INFO,
            fix="Open Settings > Windows Update to check manually.",
        )

    if count == 0:
        return Finding(
            title="No pending Windows updates",
            detail="Windows Update reports nothing assigned and uninstalled right now.",
            severity=Severity.OK,
        )
    return Finding(
        title=f"{count} Windows updates are pending",
        detail="These are approved updates that are not installed yet. Some may be security fixes.",
        severity=Severity.WARNING if count < 10 else Severity.CRITICAL,
        fix="Open Settings > Windows Update and install the pending updates when convenient.",
    )


def _linux_finding() -> Finding:
    code, out, _ = run_command(["apt", "list", "--upgradable"], timeout=30)
    if code == 0:
        lines = [line for line in out.splitlines() if "[upgradable" in line]
        count = len(lines)
        if count == 0:
            return Finding(
                title="No pending apt upgrades",
                detail="apt reports all packages are at their newest available versions.",
                severity=Severity.OK,
            )
        sample = ", ".join(line.split("/")[0] for line in lines[:8])
        return Finding(
            title=f"{count} package upgrades are available",
            detail=f"Examples: {sample}. Security updates are usually included.",
            severity=Severity.WARNING,
            fix="Run `sudo apt update && sudo apt upgrade` when you are ready.",
        )

    # Non-apt distributions: report honestly instead of guessing.
    return Finding(
        title="Update status could not be checked with apt",
        detail="Preflight currently uses apt on Linux and could not run it here.",
        severity=Severity.INFO,
        fix="Use your distribution's package manager to check for updates.",
    )


def _macos_finding() -> Finding:
    code, out, _ = run_command(["softwareupdate", "-l"], timeout=45)
    if code != 0:
        return Finding(
            title="macOS update check failed",
            detail="softwareupdate -l did not complete successfully.",
            severity=Severity.INFO,
            fix="Open System Settings > General > Software Update.",
        )
    count = out.count("Label:")
    if count == 0:
        return Finding(
            title="No macOS updates found",
            detail="softwareupdate reports no available updates.",
            severity=Severity.OK,
        )
    return Finding(
        title=f"{count} macOS updates are available",
        detail="softwareupdate found updates that have not been installed.",
        severity=Severity.WARNING,
        fix="Open System Settings > General > Software Update.",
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
            title="Update check is not implemented for this platform",
            detail="Preflight does not have an update-command rule for this OS yet.",
            severity=Severity.INFO,
        )
    ]
