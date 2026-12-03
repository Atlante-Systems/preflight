"""Check disks for obvious health and space problems."""

from __future__ import annotations

import json
import shutil
import string
from dataclasses import dataclass

from ..models import Finding, Severity
from ..platform_utils import IS_LINUX, IS_WINDOWS, run_command


TITLE = "Disk health"
DESCRIPTION = "Looks for SMART failures and dangerously low free space."

LOW_FREE_GB = 15
CRITICAL_FREE_GB = 5
LOW_FREE_PERCENT = 10
CRITICAL_FREE_PERCENT = 5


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
        detail = (
            f"{_format_gb(disk.free_gb)} free of {_format_gb(disk.total_gb)} "
            f"({pct:.0f}%) on {disk.mount}."
        )
        if disk.free_gb < CRITICAL_FREE_GB or pct < CRITICAL_FREE_PERCENT:
            findings.append(
                Finding(
                    title=f"Critically low free space on {disk.mount}",
                    detail=detail + " Updates and backups may fail.",
                    severity=Severity.CRITICAL,
                    fix="Free up space now: empty recycle bin, remove large downloads, or move files off the drive.",
                )
            )
        elif disk.free_gb < LOW_FREE_GB or pct < LOW_FREE_PERCENT:
            findings.append(
                Finding(
                    title=f"Low free space on {disk.mount}",
                    detail=detail,
                    severity=Severity.WARNING,
                    fix="Clear temporary files or move large files to another drive before it fills up.",
                )
            )
        else:
            findings.append(
                Finding(
                    title=f"Healthy free space on {disk.mount}",
                    detail=detail,
                    severity=Severity.OK,
                )
            )
    return findings


def _windows_disks() -> list[DiskUsage]:
    disks: list[DiskUsage] = []
    for letter in string.ascii_uppercase:
        mount = f"{letter}:\\"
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
    seen: set[tuple[int, int]] = set()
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
        identity = (usage.total, usage.free)  # cheap dedupe for bind mounts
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


def _powershell_json(script: str) -> list[dict]:
    """Run a read-only PowerShell query and return its JSON rows."""
    code, out, _ = run_command(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
        timeout=20,
    )
    if code != 0 or not out or out == "null":
        return []
    try:
        data = json.loads(out)
    except json.JSONDecodeError:
        return []
    if isinstance(data, dict):
        return [data]
    if isinstance(data, list):
        return [row for row in data if isinstance(row, dict)]
    return []


def _smart_findings_windows() -> list[Finding]:
    # Get-PhysicalDisk works without admin on most Windows 11 machines.
    rows = _powershell_json("Get-PhysicalDisk | Select-Object FriendlyName,HealthStatus | ConvertTo-Json -Compress")
    if rows:
        findings: list[Finding] = []
        for row in rows:
            name = str(row.get("FriendlyName", "disk"))
            status = str(row.get("HealthStatus", "Unknown"))
            lowered = status.lower()
            if lowered in {"healthy", "ok"}:
                severity = Severity.OK
                detail = f"{name} reports HealthStatus '{status}'. This is not a full SMART surface-scan."
            elif lowered in {"unhealthy", "failed", "lost communication", "not healthy"}:
                severity = Severity.CRITICAL
                detail = f"{name} reports HealthStatus '{status}'. Back up important files immediately."
            else:
                severity = Severity.WARNING
                detail = f"{name} reports HealthStatus '{status}', which Preflight cannot interpret."
            findings.append(
                Finding(
                    title=f"Disk health for {name}: {status}",
                    detail=detail,
                    severity=severity,
                    fix="Check the drive with the manufacturer's tool if this result looks wrong.",
                )
            )
        return findings

    # Fallback: WMI failure prediction (needs admin on some systems).
    rows = _powershell_json(
        "Get-CimInstance -Namespace root\\wmi -ClassName MSStorageDriver_FailurePredictStatus "
        "| Select-Object InstanceName,PredictFailure,Reason | ConvertTo-Json -Compress"
    )
    if not rows:
        return [
            Finding(
                title="SMART status could not be read",
                detail="Neither Get-PhysicalDisk nor WMI SMART data was available.",
                severity=Severity.INFO,
                fix="Run Preflight from an elevated terminal, or check drive health in the manufacturer's tool.",
            )
        ]
    if any(str(row.get("PredictFailure", "")).lower() == "true" for row in rows):
        return [
            Finding(
                title="Windows reports a predicted disk failure",
                detail="SMART predicts a drive may fail soon. Back up immediately.",
                severity=Severity.CRITICAL,
                fix="Back up important files now and replace the drive.",
            )
        ]
    return [
        Finding(
            title="SMART did not report a predicted failure",
            detail="Windows SMART failure prediction is clear. This is not a full disk health guarantee.",
            severity=Severity.OK,
        )
    ]


def _smart_findings_linux() -> list[Finding]:
    code, _, _ = run_command(["sh", "-c", "command -v smartctl"], timeout=5)
    if code != 0:
        return [
            Finding(
                title="SMART check skipped (smartctl not installed)",
                detail="Install smartmontools to enable disk health checks.",
                severity=Severity.INFO,
                fix="Run `sudo apt install smartmontools` on Debian/Ubuntu/Mint, then rerun Preflight.",
            )
        ]

    scan_code, scan_out, _ = run_command(["smartctl", "--scan"], timeout=15)
    if scan_code != 0 or not scan_out:
        return [
            Finding(
                title="SMART devices could not be scanned",
                detail="smartctl --scan did not return any devices.",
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
                    title=f"SMART passed for {device}",
                    detail="smartctl reports overall health PASSED.",
                    severity=Severity.OK,
                )
            )
        elif h_code == 0:
            findings.append(
                Finding(
                    title=f"SMART status unclear for {device}",
                    detail="smartctl ran but did not report a clear PASSED status.",
                    severity=Severity.WARNING,
                    fix=f"Run `sudo smartctl -a {device}` for the full report.",
                )
            )
        else:
            findings.append(
                Finding(
                    title=f"SMART could not be read for {device}",
                    detail="You may need to run Preflight with sudo to read SMART data.",
                    severity=Severity.INFO,
                    fix=f"Try `sudo preflight check` or `sudo smartctl -H {device}`.",
                )
            )
    return findings or [
        Finding(title="No SMART devices found", detail="smartctl did not report any disks.", severity=Severity.INFO)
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
                title="Disk checks are limited on this platform",
                detail="Only basic free-space reporting is currently implemented.",
                severity=Severity.INFO,
            )
        )

    if disks:
        findings.extend(_space_findings(disks))
    else:
        findings.append(
            Finding(
                title="No disks were detected",
                detail="Preflight could not enumerate mounted disks on this system.",
                severity=Severity.INFO,
            )
        )
    return findings
