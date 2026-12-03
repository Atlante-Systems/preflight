"""Check whether the daily account has local administrator rights."""

from __future__ import annotations

import csv
import io
import os

from ..models import Finding, Severity
from ..platform_utils import IS_LINUX, IS_MACOS, IS_WINDOWS, run_command

TITLE = "Local admin rights"
DESCRIPTION = "Checks whether the daily account is an administrator."
GUIDE = "https://github.com/Atlante-Systems/preflight/blob/main/docs/guides/local-admin.md"

ADMIN_GROUPS = {"sudo", "wheel", "admin", "sudoers"}


def _finding(
    title: str,
    detail: str,
    severity: Severity,
    fix: str | None = None,
) -> Finding:
    return Finding(title=title, detail=detail, severity=severity, fix=fix, fix_url=GUIDE)


def _windows_finding() -> Finding:
    code, out, err = run_command(["whoami", "/groups", "/fo", "csv"], timeout=10)
    if code != 0 or not out:
        return _finding(
            "Administrator status could not be checked",
            (err or "whoami did not return group information.").strip(),
            Severity.INFO,
            "Open Computer Management > Local Users and Groups and check your account.",
        )

    rows = list(csv.reader(io.StringIO(out)))
    is_admin = any(len(row) >= 3 and row[2].strip() == "S-1-5-32-544" for row in rows)
    elevated = any("S-1-16-12288" in row for row in rows)

    if is_admin:
        if elevated:
            extra = " Preflight is currently running elevated."
        else:
            extra = " UAC limits this session, but the account can still approve admin actions."
        return _finding(
            "Daily account is an administrator",
            f"This account is in the local Administrators group.{extra} "
            "Malware that gets approval can take over the whole PC.",
            Severity.WARNING,
            "Use a standard account for daily work and a separate admin account for installs.",
        )

    return _finding(
        "Daily account is a standard user",
        "This account is not in the local Administrators group. That limits what malware can do.",
        Severity.OK,
    )


def _posix_finding() -> Finding:
    getuid = getattr(os, "getuid", None)
    if getuid is not None and getuid() == 0:
        return _finding(
            "Running as root",
            "The root account can change anything on the system. Use a normal account for daily work.",
            Severity.WARNING,
            "Create a standard user and use sudo or a separate admin account only when needed.",
        )

    code, out, err = run_command(["id", "-nG"], timeout=10)
    if code != 0 or not out:
        return _finding(
            "Administrator status could not be checked",
            (err or "The id command did not return group information.").strip(),
            Severity.INFO,
            "Run `groups` in a terminal and look for sudo, wheel, or admin.",
        )

    groups = set(out.split())
    admin = sorted(groups & ADMIN_GROUPS)
    if admin:
        return _finding(
            "Daily account has admin rights",
            f"This account belongs to: {', '.join(admin)}. "
            "A mistake or malware can change system files without a separate password.",
            Severity.WARNING,
            "Use a standard account for daily work and keep admin rights on a separate account.",
        )

    return _finding(
        "Daily account is a standard user",
        f"Groups: {', '.join(sorted(groups)) or 'none detected'}. "
        "This limits what a mistake or malware can change.",
        Severity.OK,
    )


def run() -> list[Finding]:
    if IS_WINDOWS:
        return [_windows_finding()]
    if IS_LINUX or IS_MACOS:
        return [_posix_finding()]
    return [
        _finding(
            "Administrator check is not implemented for this platform",
            "Preflight does not know how to read group membership on this OS.",
            Severity.INFO,
        )
    ]
