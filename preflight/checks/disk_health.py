"""Check disks for obvious health and space problems."""

from __future__ import annotations

import ctypes
import shutil
import string
from dataclasses import dataclass

from ..i18n import t
from ..models import Finding, Severity
from ..platform_utils import IS_LINUX, IS_WINDOWS, powershell_json, run_command

TITLE = "Disk health"
DESCRIPTION = "Looks for SMART failures and dangerously low free space."

LOW_FREE_GB = 15
CRITICAL_FREE_GB = 5
LOW_FREE_PERCENT = 10
CRITICAL_FREE_PERCENT = 5
SMART_FAILURE_MARKERS = (
    "failed!",
    "failed",
    "failure",
    "failing",
    "not passed",
)


@dataclass(frozen=True)
class DiskUsage:
    mount: str
    total_gb: float
    free_gb: float

    @property
    def free_percent(self) -> float:
        if self.total_gb <= 0:
            return 100.0
        return (self.free_gb / self.total_gb) * 100


def _format_gb(value: float) -> str:
    return f"{value:.1f} GB"


def _space_findings(disks: list[DiskUsage]) -> list[Finding]:
    findings: list[Finding] = []
    for disk in disks:
        pct = disk.free_percent
        detail = t(
            "disk.space.detail",
            free=_format_gb(disk.free_gb),
            total=_format_gb(disk.total_gb),
            percent=f"{pct:.0f}",
            mount=disk.mount,
        )
        if disk.free_gb < CRITICAL_FREE_GB or pct < CRITICAL_FREE_PERCENT:
            findings.append(
                Finding(
                    title=t("disk.space.critical_title", mount=disk.mount),
                    detail=detail + t("disk.space.critical_suffix"),
                    severity=Severity.CRITICAL,
                    fix=t("disk.space.critical_fix"),
                )
            )
        elif disk.free_gb < LOW_FREE_GB or pct < LOW_FREE_PERCENT:
            findings.append(
                Finding(
                    title=t("disk.space.low_title", mount=disk.mount),
                    detail=detail,
                    severity=Severity.WARNING,
                    fix=t("disk.space.low_fix"),
                )
            )
        else:
            findings.append(
                Finding(
                    title=t("disk.space.ok_title", mount=disk.mount),
                    detail=detail,
                    severity=Severity.OK,
                )
            )
    return findings


def _windows_disks() -> list[DiskUsage]:
    """List local fixed/removable drives without probing every letter."""
    if not IS_WINDOWS:
        return []
    kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
    mask = kernel32.GetLogicalDrives()
    disks: list[DiskUsage] = []
    for index, letter in enumerate(string.ascii_uppercase):
        if not mask & (1 << index):
            continue
        mount = f"{letter}:\\"
        # Skip network, optical, and unavailable drives: probing them can stall.
        if kernel32.GetDriveTypeW(mount) in {0, 1, 4, 5}:
            continue
        try:
            usage = shutil.disk_usage(mount)
        except OSError:
            continue
        disks.append(
            DiskUsage(
                mount=mount,
                total_gb=usage.total / (1024**3),
                free_gb=usage.free / (1024**3),
            )
        )
    return disks


def _linux_disks() -> list[DiskUsage]:
    disks: list[DiskUsage] = []
    seen: set[str] = set()
    try:
        with open("/proc/mounts", encoding="utf-8") as handle:
            mounts = handle.readlines()
    except OSError:
        mounts = []

    for line in mounts:
        parts = line.split()
        if len(parts) < 3:
            continue
        device, mountpoint, fstype = parts[0], parts[1], parts[2]
        if not device.startswith("/dev/"):
            continue
        if fstype in {"tmpfs", "devtmpfs", "squashfs", "overlay"}:
            continue
        try:
            usage = shutil.disk_usage(mountpoint)
        except OSError:
            continue
        identity = device
        if identity in seen:
            continue
        seen.add(identity)
        disks.append(
            DiskUsage(
                mount=mountpoint,
                total_gb=usage.total / (1024**3),
                free_gb=usage.free / (1024**3),
            )
        )
    return disks


def _smart_findings_windows() -> list[Finding]:
    # Get-PhysicalDisk works without admin on most Windows 11 machines.
    rows = powershell_json(
        "Get-PhysicalDisk | Select-Object FriendlyName,HealthStatus | ConvertTo-Json -Compress"
    )
    if rows:
        findings: list[Finding] = []
        for row in rows:
            name = str(row.get("FriendlyName", "disk"))
            status = str(row.get("HealthStatus", "Unknown"))
            lowered = status.lower()
            if lowered in {"healthy", "ok"}:
                severity = Severity.OK
                detail = t("disk.smart.healthy_detail", name=name, status=status)
            elif lowered in {"unhealthy", "failed", "lost communication", "not healthy"}:
                severity = Severity.CRITICAL
                detail = t("disk.smart.unhealthy_detail", name=name, status=status)
            else:
                severity = Severity.WARNING
                detail = t("disk.smart.unknown_detail", name=name, status=status)
            findings.append(
                Finding(
                    title=t("disk.smart.title", name=name, status=status),
                    detail=detail,
                    severity=severity,
                    fix=t("disk.smart.fix"),
                )
            )
        return findings

    # Fallback: WMI failure prediction (needs admin on some systems).
    rows = powershell_json(
        "Get-CimInstance -Namespace root\\wmi -ClassName MSStorageDriver_FailurePredictStatus "
        "| Select-Object InstanceName,PredictFailure,Reason | ConvertTo-Json -Compress"
    )
    if not rows:
        return [
            Finding(
                title=t("disk.smart.unreadable_title"),
                detail=t("disk.smart.unreadable_detail"),
                severity=Severity.INFO,
                fix=t("disk.smart.unreadable_fix"),
            )
        ]
    if any(str(row.get("PredictFailure", "")).lower() == "true" for row in rows):
        return [
            Finding(
                title=t("disk.smart.predicted_title"),
                detail=t("disk.smart.predicted_detail"),
                severity=Severity.CRITICAL,
                fix=t("disk.smart.predicted_fix"),
            )
        ]
    return [
        Finding(
            title=t("disk.smart.clear_title"),
            detail=t("disk.smart.clear_detail"),
            severity=Severity.OK,
        )
    ]


def _smart_findings_linux() -> list[Finding]:
    if shutil.which("smartctl") is None:
        return [
            Finding(
                title=t("disk.smart.missing_title"),
                detail=t("disk.smart.missing_detail"),
                severity=Severity.INFO,
                fix=t("disk.smart.missing_fix"),
            )
        ]

    scan_code, scan_out, _ = run_command(["smartctl", "--scan"], timeout=15)
    if scan_code != 0 or not scan_out:
        return [
            Finding(
                title=t("disk.smart.scan_failed_title"),
                detail=t("disk.smart.scan_failed_detail"),
                severity=Severity.INFO,
            )
        ]

    findings: list[Finding] = []
    for line in scan_out.splitlines():
        device = line.split()[0].strip()
        if not device.startswith("/dev/"):
            continue
        h_code, h_out, h_err = run_command(["smartctl", "-H", device], timeout=15)
        text = (h_out + "\n" + h_err).lower()
        if "passed" in text:
            findings.append(
                Finding(
                    title=t("disk.smart.passed_title", device=device),
                    detail=t("disk.smart.passed_detail"),
                    severity=Severity.OK,
                )
            )
        elif any(marker in text for marker in SMART_FAILURE_MARKERS):
            findings.append(
                Finding(
                    title=t("disk.smart.title", name=device, status="FAILED"),
                    detail=t("disk.smart.unhealthy_detail", name=device, status=h_out.strip() or h_err.strip() or "FAILED"),
                    severity=Severity.CRITICAL,
                    fix=t("disk.smart.fix"),
                )
            )
        elif h_code == 0:
            findings.append(
                Finding(
                    title=t("disk.smart.unclear_title", device=device),
                    detail=t("disk.smart.unclear_detail"),
                    severity=Severity.WARNING,
                    fix=t("disk.smart.unclear_fix", device=device),
                )
            )
        else:
            findings.append(
                Finding(
                    title=t("disk.smart.read_failed_title", device=device),
                    detail=t("disk.smart.read_failed_detail"),
                    severity=Severity.INFO,
                    fix=t("disk.smart.read_failed_fix", device=device),
                )
            )
    return findings or [
        Finding(
            title=t("disk.smart.none_title"),
            detail=t("disk.smart.none_detail"),
            severity=Severity.INFO,
        )
    ]


def run() -> list[Finding]:
    findings: list[Finding] = []

    if IS_WINDOWS:
        disks = _windows_disks()
        findings.extend(_smart_findings_windows())
    elif IS_LINUX:
        disks = _linux_disks()
        findings.extend(_smart_findings_linux())
    else:
        disks = []
        findings.append(
            Finding(
                title=t("disk.platform_title"),
                detail=t("disk.platform_detail"),
                severity=Severity.INFO,
            )
        )

    if disks:
        findings.extend(_space_findings(disks))
    else:
        findings.append(
            Finding(
                title=t("disk.no_disks_title"),
                detail=t("disk.no_disks_detail"),
                severity=Severity.INFO,
            )
        )
    return findings
