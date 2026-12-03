"""Report whether the installed operating system is still supported."""

from __future__ import annotations

import platform
import re
from datetime import date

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
            title="Could not read Linux version information",
            detail="Preflight looks for /etc/os-release to identify the distribution.",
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
                    title=f"{pretty} is no longer supported",
                    detail=f"Security updates ended on {eol.isoformat()}.",
                    severity=Severity.CRITICAL,
                    fix="Back up your files and upgrade to a supported release as soon as you can.",
                    fix_url="https://endoflife.date/linux",
                )
            days_left = (eol - _today()).days
            if days_left < 180:
                return Finding(
                    title=f"{pretty} reaches end of support soon",
                    detail=f"Security updates end on {eol.isoformat()} ({days_left} days left).",
                    severity=Severity.WARNING,
                    fix="Plan an upgrade before the end-of-support date.",
                    fix_url="https://endoflife.date/linux",
                )
            return Finding(
                title=f"{pretty} is supported",
                detail=f"Security updates are scheduled until {eol.isoformat()}.",
                severity=Severity.OK,
            )

    return Finding(
        title=f"{pretty} support status is unknown to Preflight",
        detail="This distro/version is not in Preflight's small built-in list yet.",
        severity=Severity.INFO,
        fix="Check the vendor's support page or add this release to preflight/checks/os_support.py.",
        fix_url="https://endoflife.date/",
    )


def _windows_finding() -> Finding:
    """Windows 11 reports release '10', so use the build number instead."""
    build_text = platform.version()
    match = re.search(r"\.(\d+)$", build_text) or re.search(r"\b(\d{4,6})\b", build_text)
    build = int(match.group(1)) if match else 0

    if build >= 22000:
        return Finding(
            title="Windows 11 is currently supported",
            detail=f"Build {build}. Keep Windows Update turned on for security fixes.",
            severity=Severity.OK,
        )
    if build in {17763, 20348}:
        return Finding(
            title="Windows Server is currently supported",
            detail=f"Build {build}. Keep Windows Update turned on for security fixes.",
            severity=Severity.OK,
        )
    if 10240 <= build < 22000:
        eol = WINDOWS_EOL["10"]
        return Finding(
            title="Windows 10 is no longer supported",
            detail=(
                f"Windows 10 (build {build}) stopped receiving security updates on "
                f"{eol.isoformat()}. Unsupported systems are an easy target for malware."
            ),
            severity=Severity.CRITICAL,
            fix=(
                "Back up your files. If the PC supports Windows 11, upgrade. If it does not, "
                "consider Linux Mint XFCE or replacing the machine."
            ),
            fix_url="https://endoflife.date/windows",
        )
    return Finding(
        title="Windows support status is unknown to Preflight",
        detail=f"Build {build}. Preflight has explicit rules for Windows 10 and 11.",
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
            title=f"{platform.system()} support check is not implemented yet",
            detail="This is a good place for a community contribution.",
            severity=Severity.INFO,
        )
    ]
