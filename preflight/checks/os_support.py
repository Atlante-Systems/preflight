"""Report whether the installed operating system is still supported."""

from __future__ import annotations

import platform
import re
from datetime import date

from ..i18n import t
from ..models import Finding, Severity
from ..platform_utils import IS_LINUX, IS_WINDOWS

TITLE = "Operating system support"
DESCRIPTION = "Checks whether the OS is still receiving security updates."

WINDOWS_EOL = {
    "10": date(2025, 10, 14),
}

LINUX_EOL = {
    "ubuntu": {
        "20.04": date(2025, 4, 30),
        "22.04": date(2027, 4, 30),
        "24.04": date(2029, 4, 30),
    },
    "linux mint": {
        "20": date(2025, 4, 30),
        "21": date(2027, 4, 30),
        "22": date(2029, 4, 30),
    },
    "debian": {
        "11": date(2026, 8, 31),
        "12": date(2028, 6, 30),
    },
}


def _today() -> date:
    return date.today()


def _parse_os_release(path: str = "/etc/os-release") -> dict[str, str]:
    data: dict[str, str] = {}
    try:
        with open(path, encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                data[key] = value.strip().strip('"')
    except OSError:
        return {}
    return data


def _linux_finding() -> Finding:
    info = _parse_os_release()
    if not info:
        return Finding(
            title=t("os.linux.read_error_title"),
            detail=t("os.linux.read_error_detail"),
            severity=Severity.INFO,
        )

    name = info.get("NAME", "Linux")
    pretty = info.get("PRETTY_NAME", name)
    version_id = info.get("VERSION_ID", "").strip()
    version_major_minor = re.match(r"(\d+(?:\.\d+)?)", version_id)
    version_key = version_major_minor.group(1) if version_major_minor else version_id

    name_lower = name.lower()
    for distro, releases in LINUX_EOL.items():
        if distro in name_lower and version_key in releases:
            eol = releases[version_key]
            if _today() > eol:
                return Finding(
                    title=t("os.linux.eol_title", name=pretty),
                    detail=t("os.linux.eol_detail", date=eol.isoformat()),
                    severity=Severity.CRITICAL,
                    fix=t("os.linux.eol_fix"),
                    fix_url="https://endoflife.date/linux",
                )
            days_left = (eol - _today()).days
            if days_left < 180:
                return Finding(
                    title=t("os.linux.soon_title", name=pretty),
                    detail=t("os.linux.soon_detail", date=eol.isoformat(), days=days_left),
                    severity=Severity.WARNING,
                    fix=t("os.linux.soon_fix"),
                    fix_url="https://endoflife.date/linux",
                )
            return Finding(
                title=t("os.linux.supported_title", name=pretty),
                detail=t("os.linux.supported_detail", date=eol.isoformat()),
                severity=Severity.OK,
            )

    return Finding(
        title=t("os.linux.unknown_title", name=pretty),
        detail=t("os.linux.unknown_detail"),
        severity=Severity.INFO,
        fix=t("os.linux.unknown_fix"),
        fix_url="https://endoflife.date/",
    )


def _windows_finding() -> Finding:
    """Windows 11 reports release '10', so use the build number instead."""
    build_text = platform.version()
    match = re.search(r"\.(\d+)$", build_text) or re.search(r"\b(\d{4,6})\b", build_text)
    build = int(match.group(1)) if match else 0

    if build >= 22000:
        return Finding(
            title=t("os.windows.11_title"),
            detail=t("os.windows.11_detail", build=build),
            severity=Severity.OK,
        )
    if build in {17763, 20348}:
        return Finding(
            title=t("os.windows.server_title"),
            detail=t("os.windows.server_detail", build=build),
            severity=Severity.OK,
        )
    if 10240 <= build < 22000:
        eol = WINDOWS_EOL["10"]
        return Finding(
            title=t("os.windows.10_title"),
            detail=t("os.windows.10_detail", build=build, date=eol.isoformat()),
            severity=Severity.CRITICAL,
            fix=t("os.windows.10_fix"),
            fix_url="https://endoflife.date/windows",
        )
    return Finding(
        title=t("os.windows.unknown_title"),
        detail=t("os.windows.unknown_detail", build=build),
        severity=Severity.INFO,
        fix_url="https://endoflife.date/windows",
    )


def run() -> list[Finding]:
    if IS_WINDOWS:
        return [_windows_finding()]

    if IS_LINUX:
        return [_linux_finding()]

    return [
        Finding(
            title=t("os.other.title", system=platform.system()),
            detail=t("os.other.detail"),
            severity=Severity.INFO,
        )
    ]
