"""Check whether the system disk is encrypted."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

from ..i18n import t
from ..models import Finding, Severity
from ..platform_utils import (
    IS_LINUX,
    IS_MACOS,
    IS_WINDOWS,
    json_rows,
    powershell,
    run_command,
)
from ._common import finding as _shared_finding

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
    return _shared_finding(title, detail, severity, fix, guide=GUIDE)


def _bitlocker_findings() -> list[Finding]:
    code, out, _ = powershell(PS_BITLOCKER, timeout=20)
    rows = json_rows(out) if code == 0 else []
    findings: list[Finding] = []

    for row in rows:
        mount = str(row.get("MountPoint") or "volume")
        status = str(row.get("VolumeStatus") or "Unknown")
        protection = str(row.get("ProtectionStatus") or "Unknown")
        lowered = status.lower()

        if lowered == "fullyencrypted" and protection.lower() == "on":
            findings.append(
                _finding(
                    t("encryption.bitlocker.on_title", mount=mount),
                    t("encryption.bitlocker.on_detail", status=status, protection=protection),
                    Severity.OK,
                )
            )
        elif lowered in {"fullydecrypted", "decryptioninprogress"} or protection.lower() == "off":
            findings.append(
                _finding(
                    t("encryption.bitlocker.off_title", mount=mount),
                    t("encryption.bitlocker.off_detail", status=status, protection=protection),
                    Severity.WARNING,
                    t("encryption.bitlocker.off_fix"),
                )
            )
        else:
            findings.append(
                _finding(
                    t("encryption.bitlocker.status_title", mount=mount, status=status),
                    t("encryption.bitlocker.status_detail", protection=protection),
                    Severity.INFO,
                    t("encryption.bitlocker.status_fix"),
                )
            )
    return findings


def _cim_findings() -> list[Finding]:
    code, out, _ = powershell(PS_ENCRYPTABLE, timeout=20)
    rows = json_rows(out) if code == 0 else []
    findings: list[Finding] = []

    for row in rows:
        mount = str(row.get("DriveLetter") or "volume")
        protection = PROTECTION_LABELS.get(row.get("ProtectionStatus"), "Unknown")
        conversion = CONVERSION_LABELS.get(row.get("ConversionStatus"), "Unknown")

        if protection == "On" and conversion == "FullyEncrypted":
            findings.append(
                _finding(
                    t("encryption.bitlocker.on_title", mount=mount),
                    t("encryption.cim.on_detail"),
                    Severity.OK,
                )
            )
        elif protection == "Off" or conversion == "FullyDecrypted":
            findings.append(
                _finding(
                    t("encryption.bitlocker.off_title", mount=mount),
                    t("encryption.cim.off_detail"),
                    Severity.WARNING,
                    t("encryption.bitlocker.off_fix"),
                )
            )
        else:
            findings.append(
                _finding(
                    t("encryption.cim.status_title", mount=mount, conversion=conversion),
                    t("encryption.bitlocker.status_detail", protection=protection),
                    Severity.INFO,
                    t("encryption.bitlocker.status_fix"),
                )
            )
    return findings


def _windows_findings() -> list[Finding]:
    # BitLocker cmdlets are slow and absent on some editions, while the CIM
    # fallback is a separate slow call. Run both at once and prefer BitLocker.
    with ThreadPoolExecutor(max_workers=2) as pool:
        bitlocker = pool.submit(_bitlocker_findings)
        cim = pool.submit(_cim_findings)
        findings = bitlocker.result()
        if findings:
            return findings
        findings = cim.result()
    if findings:
        return findings

    return [
        _finding(
            t("encryption.unreadable_title"),
            t("encryption.unreadable_detail"),
            Severity.INFO,
            t("encryption.unreadable_fix"),
        )
    ]


def _linux_finding() -> Finding:
    code, out, _ = run_command(["findmnt", "-n", "-o", "SOURCE", "/"], timeout=10)
    root_source = out.strip() if code == 0 else ""

    if root_source.startswith("/dev/mapper/"):
        return _finding(
            t("encryption.linux.encrypted_title"),
            t("encryption.linux.encrypted_detail", source=root_source),
            Severity.OK,
        )

    code, out, _ = run_command(["lsblk", "-o", "NAME,FSTYPE,TYPE,MOUNTPOINT"], timeout=10)
    if code != 0:
        return _finding(
            t("encryption.linux.unreadable_title"),
            t("encryption.linux.unreadable_detail"),
            Severity.INFO,
            t("encryption.linux.unreadable_fix"),
        )

    luks_lines = [line for line in out.splitlines() if "crypto_luks" in line.lower()]
    if luks_lines:
        return _finding(
            t("encryption.linux.luks_title"),
            t(
                "encryption.linux.luks_detail",
                count=len(luks_lines),
                source=root_source or "source unknown",
            ),
            Severity.INFO,
            t("encryption.linux.luks_fix"),
        )

    return _finding(
        t("encryption.linux.none_title"),
        t("encryption.linux.none_detail"),
        Severity.WARNING,
        t("encryption.linux.none_fix"),
    )


def _macos_finding() -> Finding:
    code, out, err = run_command(["fdesetup", "status"], timeout=15)
    text = (out + "\n" + err).strip()
    lowered = text.lower()

    if "filevault is on" in lowered:
        return _finding(
            t("encryption.macos.on_title"),
            t("encryption.macos.on_detail"),
            Severity.OK,
        )
    if "filevault is off" in lowered:
        return _finding(
            t("encryption.macos.off_title"),
            t("encryption.macos.off_detail"),
            Severity.WARNING,
            t("encryption.macos.off_fix"),
        )
    return _finding(
        t("encryption.macos.unknown_title"),
        t("encryption.macos.unknown_detail"),
        Severity.INFO,
        t("encryption.macos.unknown_fix"),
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
            t("encryption.other_title"),
            t("encryption.other_detail"),
            Severity.INFO,
        )
    ]
