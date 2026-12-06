"""Check whether the daily account has local administrator rights."""

from __future__ import annotations

import csv
import io
import os

from ..i18n import t
from ..models import Finding, Severity
from ..platform_utils import IS_LINUX, IS_MACOS, IS_WINDOWS, run_command
from ._common import finding as _shared_finding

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
    return _shared_finding(title, detail, severity, fix, guide=GUIDE)


def _windows_finding() -> Finding:
    code, out, err = run_command(["whoami", "/groups", "/fo", "csv"], timeout=10)
    if code != 0 or not out:
        return _finding(
            t("admin.windows.error_title"),
            (err or t("admin.windows.error_detail")).strip(),
            Severity.INFO,
            t("admin.windows.error_fix"),
        )

    rows = list(csv.reader(io.StringIO(out)))
    is_admin = any(len(row) >= 3 and row[2].strip() == "S-1-5-32-544" for row in rows)
    elevated = any("S-1-16-12288" in row for row in rows)

    if is_admin:
        if elevated:
            extra = t("admin.windows.elevated")
        else:
            extra = t("admin.windows.limited")
        return _finding(
            t("admin.windows.admin_title"),
            t("admin.windows.admin_detail", extra=extra),
            Severity.WARNING,
            t("admin.windows.admin_fix"),
        )

    return _finding(
        t("admin.standard_title"),
        t("admin.windows.standard_detail"),
        Severity.OK,
    )


def _posix_finding() -> Finding:
    getuid = getattr(os, "getuid", None)
    if getuid is not None and getuid() == 0:
        return _finding(
            t("admin.posix.root_title"),
            t("admin.posix.root_detail"),
            Severity.WARNING,
            t("admin.posix.root_fix"),
        )

    code, out, err = run_command(["id", "-nG"], timeout=10)
    if code != 0 or not out:
        return _finding(
            t("admin.windows.error_title"),
            (err or t("admin.posix.error_detail")).strip(),
            Severity.INFO,
            t("admin.posix.error_fix"),
        )

    groups = set(out.split())
    admin = sorted(groups & ADMIN_GROUPS)
    if admin:
        return _finding(
            t("admin.posix.admin_title"),
            t("admin.posix.admin_detail", groups=", ".join(admin)),
            Severity.WARNING,
            t("admin.posix.admin_fix"),
        )

    return _finding(
        t("admin.standard_title"),
        t("admin.posix.standard_detail", groups=", ".join(sorted(groups)) or t("common.none_detected")),
        Severity.OK,
    )


def run() -> list[Finding]:
    if IS_WINDOWS:
        return [_windows_finding()]
    if IS_LINUX or IS_MACOS:
        return [_posix_finding()]
    return [
        _finding(
            t("admin.other_title"),
            t("admin.other_detail"),
            Severity.INFO,
        )
    ]
