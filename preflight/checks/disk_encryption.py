"""Check whether the system disk is encrypted."""

from __future__ import annotations

import json
from pathlib import Path

from ..models import Finding, Severity
from ..platform_utils import IS_LINUX, IS_MACOS, IS_WINDOWS, powershell, run_command

TITLE = "Full-disk encryption"
DESCRIPTION = "Checks whether the system disk is encrypted at rest."
GUIDE = "https://github.com/Atlante-Systems/preflight/blob/main/docs/guides/disk-encryption.md"

PROTECTION_LABELS = {0: "Off", 1: "On", 2: "Unknown"}
CONVERSION_LABELS = {
    0: "FullyDecrypted",
    1: "FullyEncrypted",
    2: "EncryptionInProgress",
    3: "DecryptionInProgress",
    4: "EncryptionPaused",
    5: "DecryptionPaused",
}

PS_BITLOCKER = (
    "Get-BitLockerVolume -ErrorAction SilentlyContinue | "
    "Select-Object MountPoint,VolumeStatus,ProtectionStatus | ConvertTo-Json -Compress"
)

PS_ENCRYPTABLE = (
    "Get-CimInstance -Namespace root/cimv2/security/microsoftvolumeencryption "
    "-ClassName Win32_EncryptableVolume -ErrorAction SilentlyContinue | "
    "Select-Object DriveLetter,ProtectionStatus,ConversionStatus | ConvertTo-Json -Compress"
)


def _finding(
    title: str,
    detail: str,
    severity: Severity,
    fix: str | None = None,
) -> Finding:
    return Finding(title=title, detail=detail, severity=severity, fix=fix, fix_url=GUIDE)


def _json_rows(text: str) -> list[dict]:
    if not text or text == "null":
        return []
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return []
    if isinstance(data, dict):
        return [data]
    if isinstance(data, list):
        return [row for row in data if isinstance(row, dict)]
    return []


def _bitlocker_findings() -> list[Finding]:
    code, out, _ = powershell(PS_BITLOCKER, timeout=20)
    rows = _json_rows(out) if code == 0 else []
    findings: list[Finding] = []

    for row in rows:
        mount = str(row.get("MountPoint") or "volume")
        status = str(row.get("VolumeStatus") or "Unknown")
        protection = str(row.get("ProtectionStatus") or "Unknown")
        lowered = status.lower()

        if lowered == "fullyencrypted" and protection.lower() == "on":
            findings.append(
                _finding(
                    f"BitLocker is on for {mount}",
                    f"Volume status is {status} and protection is {protection}.",
                    Severity.OK,
                )
            )
        elif lowered in {"fullydecrypted", "decryptioninprogress"} or protection.lower() == "off":
            findings.append(
                _finding(
                    f"BitLocker is off for {mount}",
                    f"Volume status is {status} and protection is {protection}. "
                    "Anyone with physical access can read the disk.",
                    Severity.WARNING,
                    "Turn on BitLocker or device encryption in Windows settings.",
                )
            )
        else:
            findings.append(
                _finding(
                    f"BitLocker status for {mount} is {status}",
                    f"Protection is {protection}. Preflight cannot confirm that the volume is fully protected.",
                    Severity.INFO,
                    "Open Settings > Privacy & security > Device encryption to check the state.",
                )
            )
    return findings


def _cim_findings() -> list[Finding]:
    code, out, _ = powershell(PS_ENCRYPTABLE, timeout=20)
    rows = _json_rows(out) if code == 0 else []
    findings: list[Finding] = []

    for row in rows:
        mount = str(row.get("DriveLetter") or "volume")
        protection = PROTECTION_LABELS.get(row.get("ProtectionStatus"), "Unknown")
        conversion = CONVERSION_LABELS.get(row.get("ConversionStatus"), "Unknown")

        if protection == "On" and conversion == "FullyEncrypted":
            findings.append(
                _finding(
                    f"BitLocker is on for {mount}",
                    "Windows reports the volume as fully encrypted and protected.",
                    Severity.OK,
                )
            )
        elif protection == "Off" or conversion == "FullyDecrypted":
            findings.append(
                _finding(
                    f"BitLocker is off for {mount}",
                    "Windows reports the volume as not protected. Anyone with physical access can read the disk.",
                    Severity.WARNING,
                    "Turn on BitLocker or device encryption in Windows settings.",
                )
            )
        else:
            findings.append(
                _finding(
                    f"BitLocker status for {mount} is {conversion}",
                    f"Protection is {protection}. Preflight cannot confirm that the volume is fully protected.",
                    Severity.INFO,
                    "Open Settings > Privacy & security > Device encryption to check the state.",
                )
            )
    return findings


def _windows_findings() -> list[Finding]:
    findings = _bitlocker_findings()
    if findings:
        return findings

    findings = _cim_findings()
    if findings:
        return findings

    return [
        _finding(
            "BitLocker status could not be read",
            "Windows did not return volume encryption status. This usually needs an elevated "
            "PowerShell window, or BitLocker may not be available on this edition.",
            Severity.INFO,
            "Open Settings > Privacy & security > Device encryption, or run Preflight as administrator.",
        )
    ]


def _linux_finding() -> Finding:
    code, out, _ = run_command(["findmnt", "-n", "-o", "SOURCE", "/"], timeout=10)
    root_source = out.strip() if code == 0 else ""

    if root_source.startswith("/dev/mapper/"):
        return _finding(
            "Root filesystem is encrypted",
            f"The root filesystem uses the encrypted device {root_source}.",
            Severity.OK,
        )

    code, out, _ = run_command(["lsblk", "-o", "NAME,FSTYPE,TYPE,MOUNTPOINT"], timeout=10)
    if code != 0:
        return _finding(
            "Linux encryption status could not be read",
            "The lsblk command was not available, so Preflight could not look for LUKS volumes.",
            Severity.INFO,
            "Install util-linux or check encryption manually with `lsblk -f`.",
        )

    luks_lines = [line for line in out.splitlines() if "crypto_luks" in line.lower()]
    if luks_lines:
        return _finding(
            "LUKS volumes were detected",
            f"Preflight found {len(luks_lines)} LUKS volume(s), but the root filesystem "
            f"({root_source or 'source unknown'}) does not appear to be on one. "
            "Confirm that the system disk itself is encrypted.",
            Severity.INFO,
            "Run `lsblk -f` and check whether the root device is inside a LUKS mapping.",
        )

    return _finding(
        "No LUKS encryption was detected",
        "The root filesystem does not appear to be encrypted and no LUKS volumes were found. "
        "A stolen laptop exposes all local files.",
        Severity.WARNING,
        "Plan a reinstall with LUKS encryption, or encrypt your important data with a tool you trust.",
    )


def _macos_finding() -> Finding:
    code, out, err = run_command(["fdesetup", "status"], timeout=15)
    text = (out + "\n" + err).strip()
    lowered = text.lower()

    if "filevault is on" in lowered:
        return _finding(
            "FileVault is on",
            "The startup disk is encrypted with FileVault.",
            Severity.OK,
        )
    if "filevault is off" in lowered:
        return _finding(
            "FileVault is off",
            "The startup disk is not encrypted. Anyone with physical access can read it.",
            Severity.WARNING,
            "Open System Settings > Privacy & Security > FileVault and turn it on.",
        )
    return _finding(
        "FileVault status could not be read",
        "The fdesetup command did not report a clear state.",
        Severity.INFO,
        "Open System Settings > Privacy & Security > FileVault to check manually.",
    )


def run() -> list[Finding]:
    if IS_WINDOWS:
        return _windows_findings()
    if IS_LINUX:
        return [_linux_finding()]
    if IS_MACOS:
        return [_macos_finding()]
    return [
        _finding(
            "Encryption check is not implemented for this platform",
            "Preflight does not know how to read encryption status on this OS.",
            Severity.INFO,
        )
    ]
