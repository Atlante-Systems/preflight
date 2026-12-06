"""Small cross-platform helpers shared by all checks.

Everything here is read-only. Commands are run without a shell and with a
timeout so a broken tool can never hang the whole report.
"""

from __future__ import annotations

import json
import platform
import subprocess
import sys
from functools import lru_cache

IS_WINDOWS = sys.platform == "win32"
IS_LINUX = sys.platform.startswith("linux")
IS_MACOS = sys.platform == "darwin"


def platform_label() -> str:
    """Human-readable platform, e.g. 'Windows 11 (build 26100)'.

    Windows 11 reports release '10' to Python, so the build number decides.
    """
    if IS_WINDOWS:
        version = platform.version()
        build_part = version.rsplit(".", 1)[-1]
        try:
            build = int(build_part)
        except ValueError:
            build = 0
        name = "11" if build >= 22000 else "10" if build >= 10240 else platform.release()
        return f"Windows {name} (build {build_part})"
    if IS_MACOS:
        return f"macOS {platform.mac_ver()[0]}"
    return platform.platform()


def hostname() -> str:
    """The machine name, with a safe fallback."""
    return platform.node() or "unknown-host"


def run_command(args: list[str], timeout: int = 15) -> tuple[int, str, str]:
    """Run a command safely.

    Returns ``(returncode, stdout, stderr)``. Failures are returned as data
    instead of raised, so checks can report "unavailable" gracefully.
    """
    try:
        completed = subprocess.run(
            args,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
            creationflags=subprocess.CREATE_NO_WINDOW if IS_WINDOWS else 0,
        )
    except FileNotFoundError:
        return 127, "", f"command not found: {args[0]}"
    except subprocess.TimeoutExpired:
        return 124, "", f"timed out after {timeout}s: {args[0]}"
    except OSError as exc:
        return 1, "", str(exc)
    return completed.returncode, completed.stdout.strip(), completed.stderr.strip()


def powershell(script: str, timeout: int = 15) -> tuple[int, str, str]:
    """Run a read-only PowerShell expression on Windows."""
    # Make non-ASCII paths and device names decode consistently.
    prologue = "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; "
    return run_command(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", prologue + script],
        timeout=timeout,
    )


def json_rows(text: str) -> list[dict]:
    """Parse a PowerShell ``ConvertTo-Json`` result into a list of objects."""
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


def powershell_json(script: str, timeout: int = 20) -> list[dict]:
    """Run a read-only PowerShell query and return its JSON rows."""
    code, out, _ = powershell(script, timeout=timeout)
    return json_rows(out) if code == 0 else []


@lru_cache(maxsize=1)
def installed_windows_apps() -> list[str]:
    """Display names from the Windows uninstall registry keys.

    This is a read-only way to notice installed software. It returns an empty
    list on other platforms, so callers do not need to guard on the OS.
    """
    if not IS_WINDOWS:
        return []

    import winreg  # only available on Windows

    roots = [
        (winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_LOCAL_MACHINE, r"Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Uninstall"),
    ]
    names: list[str] = []
    for root, path in roots:
        try:
            with winreg.OpenKey(root, path) as parent:
                index = 0
                while True:
                    try:
                        subkey = winreg.EnumKey(parent, index)
                    except OSError:
                        break
                    index += 1
                    try:
                        with winreg.OpenKey(parent, subkey) as key:
                            value, _ = winreg.QueryValueEx(key, "DisplayName")
                            if value:
                                names.append(str(value))
                    except OSError:
                        continue
        except OSError:
            continue
    return names
