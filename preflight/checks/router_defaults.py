"""Find the default gateway and suggest a manual router password check.

Preflight never connects to the router, logs in, or tries a credential.
"""

from __future__ import annotations

import ipaddress
import re

from ..i18n import t
from ..models import Finding, Severity
from ..platform_utils import IS_LINUX, IS_MACOS, IS_WINDOWS, powershell, run_command

TITLE = "Router defaults"
DESCRIPTION = "Finds the gateway address and suggests a manual password check. Never connects."
GUIDE = "https://github.com/Atlante-Systems/preflight/blob/main/docs/guides/router-defaults.md"

IPV4 = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")


def _valid_ip(candidate: str) -> str | None:
    try:
        return str(ipaddress.ip_address(candidate.strip()))
    except ValueError:
        return None


def _windows_gateway() -> str | None:
    script = (
        "(Get-NetRoute -DestinationPrefix '0.0.0.0/0' -ErrorAction SilentlyContinue | "
        "Sort-Object RouteMetric | Select-Object -First 1 -ExpandProperty NextHop)"
    )
    code, out, _ = powershell(script, timeout=10)
    if code == 0:
        gateway = _valid_ip(out)
        if gateway:
            return gateway

    code, out, _ = run_command(["route", "print", "0.0.0.0"], timeout=10)
    if code == 0:
        for line in out.splitlines():
            parts = line.split()
            if len(parts) >= 3 and parts[0] == "0.0.0.0" and parts[1] == "0.0.0.0":
                gateway = _valid_ip(parts[2])
                if gateway:
                    return gateway
    return None


def _linux_gateway() -> str | None:
    code, out, _ = run_command(["ip", "route", "show", "default"], timeout=10)
    if code == 0:
        match = re.search(r"\bvia\s+((?:\d{1,3}\.){3}\d{1,3})", out)
        if match:
            return _valid_ip(match.group(1))

    code, out, _ = run_command(["route", "-n"], timeout=10)
    if code == 0:
        for line in out.splitlines():
            parts = line.split()
            if len(parts) >= 2 and parts[0] == "0.0.0.0":
                gateway = _valid_ip(parts[1])
                if gateway:
                    return gateway
    return None


def _macos_gateway() -> str | None:
    code, out, _ = run_command(["route", "-n", "get", "default"], timeout=10)
    if code == 0:
        match = re.search(r"gateway:\s*((?:\d{1,3}\.){3}\d{1,3})", out)
        if match:
            return _valid_ip(match.group(1))
    return None


def run() -> list[Finding]:
    gateway: str | None = None
    if IS_WINDOWS:
        gateway = _windows_gateway()
    elif IS_LINUX:
        gateway = _linux_gateway()
    elif IS_MACOS:
        gateway = _macos_gateway()

    if gateway:
        return [
            Finding(
                title=t("router.gateway_title", gateway=gateway),
                detail=t("router.gateway_detail"),
                severity=Severity.INFO,
                fix=t("router.gateway_fix"),
                fix_url=GUIDE,
            )
        ]

    return [
        Finding(
            title=t("router.unknown_title"),
            detail=t("router.unknown_detail"),
            severity=Severity.INFO,
            fix=t("router.unknown_fix"),
            fix_url=GUIDE,
        )
    ]
