"""Find the default gateway and suggest a manual router password check.

Preflight never connects to the router, logs in, or tries a credential.
"""

from __future__ import annotations

import ipaddress
import re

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
                title=f"Check your router at {gateway}",
                detail=(
                    "Preflight found the default gateway but did not connect to it, log in, "
                    "or try any password. Open the router's admin page yourself and confirm "
                    "the admin password is not the factory default."
                ),
                severity=Severity.INFO,
                fix=(
                    "Change the router admin password and the Wi-Fi password if you have never "
                    "changed them. Use a long, unique passphrase."
                ),
                fix_url=GUIDE,
            )
        ]

    return [
        Finding(
            title="Default gateway could not be determined",
            detail=(
                "Preflight could not read the default route on this system, so it did not "
                "judge the router."
            ),
            severity=Severity.INFO,
            fix=(
                "Open your router's admin page manually and check that the factory password "
                "has been changed."
            ),
            fix_url=GUIDE,
        )
    ]
