"""List installed browser extensions and flag broad permissions.

Unknown manifests are never judged. If Preflight cannot read an extension it
says so instead of guessing.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from pathlib import Path

from ..models import Finding, Severity

TITLE = "Browser extensions"
DESCRIPTION = "Lists installed extensions and flags broad site or data access."
GUIDE = "https://github.com/Atlante-Systems/preflight/blob/main/docs/guides/browser-extensions.md"

SENSITIVE_PERMISSIONS = {
    "tabs",
    "webrequest",
    "webrequestblocking",
    "cookies",
    "history",
    "downloads",
    "management",
    "proxy",
    "nativemessaging",
    "debugger",
    "clipboardread",
    "bookmarks",
    "browsingdata",
    "privacy",
    "userscripts",
    "geolocation",
}

ALL_SITES = {
    "<all_urls>",
    "*://*/*",
    "http://*/*",
    "https://*/*",
    "file:///*",
}

MESSAGE_PATTERN = re.compile(r"__MSG_(.+)__", re.IGNORECASE)


@dataclass(frozen=True)
class Extension:
    browser: str
    name: str
    extension_id: str
    broad: tuple[str, ...]


def _finding(
    title: str,
    detail: str,
    severity: Severity,
    fix: str | None = None,
) -> Finding:
    return Finding(title=title, detail=detail, severity=severity, fix=fix, fix_url=GUIDE)


def _load_json(path: Path) -> dict | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


def _broad_permissions(permissions: list, host_permissions: list) -> tuple[str, ...]:
    broad: list[str] = []
    for permission in permissions:
        lowered = str(permission).lower()
        if lowered in SENSITIVE_PERMISSIONS:
            broad.append(str(permission))
    for host in host_permissions:
        lowered = str(host).lower()
        if lowered in ALL_SITES:
            broad.append(str(host))
    return tuple(dict.fromkeys(broad))


def _message_from_locales(manifest: dict, manifest_path: Path, key: str) -> str | None:
    default_locale = manifest.get("default_locale")
    locales_dir = manifest_path.parent / "_locales"
    candidates = []
    if isinstance(default_locale, str) and default_locale:
        candidates.append(locales_dir / default_locale)
    candidates.extend([locales_dir / "en", locales_dir / "en_US", locales_dir / "en_GB"])

    for directory in dict.fromkeys(candidates):
        data = _load_json(directory / "messages.json")
        if not data:
            continue
        for name, entry in data.items():
            if name.lower() != key.lower() or not isinstance(entry, dict):
                continue
            message = entry.get("message")
            if isinstance(message, str) and message:
                return message
    return None


def _extension_name(manifest: dict, manifest_path: Path, fallback: str) -> str:
    name = manifest.get("name")
    if not isinstance(name, str) or not name:
        return fallback
    match = MESSAGE_PATTERN.fullmatch(name)
    if match:
        return _message_from_locales(manifest, manifest_path, match.group(1)) or fallback
    return name


def _latest_manifest(extension_dir: Path) -> Path | None:
    try:
        manifests = [path for path in extension_dir.glob("*/manifest.json") if path.is_file()]
    except OSError:
        return None
    if not manifests:
        return None

    def modified(path: Path) -> float:
        try:
            return path.stat().st_mtime
        except OSError:
            return 0.0

    return max(manifests, key=modified)


def _as_list(value: object) -> list:
    return value if isinstance(value, list) else []


def _scan_chromium_profile(browser: str, profile: Path) -> tuple[list[Extension], int]:
    extensions: list[Extension] = []
    skipped = 0
    extensions_dir = profile / "Extensions"

    try:
        extension_dirs = [path for path in extensions_dir.iterdir() if path.is_dir()]
    except OSError:
        return [], 0

    for extension_dir in extension_dirs:
        manifest_path = _latest_manifest(extension_dir)
        if manifest_path is None:
            skipped += 1
            continue
        manifest = _load_json(manifest_path)
        if manifest is None:
            skipped += 1
            continue

        permissions = _as_list(manifest.get("permissions"))
        host_permissions = _as_list(manifest.get("host_permissions"))
        broad = _broad_permissions(permissions, host_permissions)
        name = _extension_name(manifest, manifest_path, extension_dir.name)
        extensions.append(
            Extension(
                browser=browser,
                name=name,
                extension_id=extension_dir.name,
                broad=broad,
            )
        )
    return extensions, skipped


def _chromium_profiles(base: Path) -> list[Path]:
    profiles: list[Path] = []
    default = base / "Default"
    if default.is_dir():
        profiles.append(default)
    try:
        profiles.extend(path for path in base.glob("Profile *") if path.is_dir())
    except OSError:
        pass
    if not profiles and (base / "Extensions").is_dir():
        profiles.append(base)
    return profiles


def _chromium_browsers() -> list[tuple[str, Path]]:
    local = os.environ.get("LOCALAPPDATA")
    roaming = os.environ.get("APPDATA")
    home = Path.home()
    candidates: list[tuple[str, Path]] = []

    if local:
        local_path = Path(local)
        candidates.extend(
            [
                ("Chrome", local_path / "Google" / "Chrome" / "User Data"),
                ("Edge", local_path / "Microsoft" / "Edge" / "User Data"),
                ("Brave", local_path / "BraveSoftware" / "Brave-Browser" / "User Data"),
                ("Chromium", local_path / "Chromium" / "User Data"),
                ("Vivaldi", local_path / "Vivaldi" / "User Data"),
            ]
        )
    if roaming:
        candidates.append(("Opera", Path(roaming) / "Opera Software" / "Opera Stable"))

    candidates.extend(
        [
            ("Chrome", home / ".config" / "google-chrome"),
            ("Chromium", home / ".config" / "chromium"),
            ("Edge", home / ".config" / "microsoft-edge"),
            ("Brave", home / ".config" / "BraveSoftware" / "Brave-Browser"),
            ("Vivaldi", home / ".config" / "vivaldi"),
            ("Opera", home / ".config" / "opera"),
        ]
    )

    seen: set[tuple[str, str]] = set()
    browsers: list[tuple[str, Path]] = []
    for browser, path in candidates:
        key = (browser, str(path).lower())
        if key in seen:
            continue
        seen.add(key)
        if path.is_dir():
            browsers.append((browser, path))
    return browsers


def _firefox_profiles() -> list[Path]:
    roots: list[Path] = []
    appdata = os.environ.get("APPDATA")
    if appdata:
        roots.append(Path(appdata) / "Mozilla" / "Firefox" / "Profiles")
    roots.append(Path.home() / ".mozilla" / "firefox")

    profiles: list[Path] = []
    seen: set[str] = set()
    for root in roots:
        try:
            if not root.is_dir():
                continue
            for profile in root.iterdir():
                if profile.is_dir() and (profile / "extensions.json").is_file():
                    key = str(profile).lower()
                    if key not in seen:
                        seen.add(key)
                        profiles.append(profile)
        except OSError:
            continue
    return profiles


def _scan_firefox_profile(profile: Path) -> tuple[list[Extension], int]:
    path = profile / "extensions.json"
    if not path.is_file():
        return [], 0
    data = _load_json(path)
    if data is None:
        return [], 1

    addons = data.get("addons")
    if not isinstance(addons, list):
        return [], 0

    extensions: list[Extension] = []
    skipped = 0
    for addon in addons:
        if not isinstance(addon, dict):
            continue
        if addon.get("type") != "extension":
            continue
        if addon.get("location") != "app-profile":
            continue
        if addon.get("active") is False or addon.get("userDisabled") is True:
            continue

        default_locale = addon.get("defaultLocale")
        name = ""
        if isinstance(default_locale, dict):
            name = str(default_locale.get("name") or "")
        extension_id = str(addon.get("id") or name or "unknown")

        permissions: list = []
        origins: list = []
        for key in ("userPermissions", "requestedPermissions"):
            payload = addon.get(key)
            if not isinstance(payload, dict):
                continue
            permissions.extend(_as_list(payload.get("permissions")))
            origins.extend(_as_list(payload.get("origins")))

        broad = _broad_permissions(permissions, origins)
        extensions.append(
            Extension(
                browser="Firefox",
                name=name or extension_id,
                extension_id=extension_id,
                broad=broad,
            )
        )
    return extensions, skipped


def _collect() -> tuple[list[Extension], int, int]:
    extensions: list[Extension] = []
    skipped = 0
    profiles = 0

    for browser, base in _chromium_browsers():
        for profile in _chromium_profiles(base):
            profiles += 1
            found, missing = _scan_chromium_profile(browser, profile)
            extensions.extend(found)
            skipped += missing

    for profile in _firefox_profiles():
        profiles += 1
        found, missing = _scan_firefox_profile(profile)
        extensions.extend(found)
        skipped += missing

    # The same extension can be installed in several profiles. Report it once.
    unique: dict[tuple[str, str], Extension] = {}
    for extension in extensions:
        key = (extension.browser.lower(), extension.extension_id.lower())
        existing = unique.get(key)
        if existing is None or len(extension.broad) > len(existing.broad):
            unique[key] = extension

    return list(unique.values()), skipped, profiles


def run() -> list[Finding]:
    extensions, skipped, profiles = _collect()

    if profiles == 0:
        return [
            _finding(
                "No supported browser profiles were found",
                "Preflight looked for Chrome, Edge, Brave, Chromium, Vivaldi, Opera, and "
                "Firefox profiles. It did not judge any extensions.",
                Severity.INFO,
                "If you use a browser Preflight does not know, review its extensions manually.",
            )
        ]

    flagged = [extension for extension in extensions if extension.broad]
    findings: list[Finding] = []

    for extension in flagged[:10]:
        permissions = ", ".join(extension.broad)
        findings.append(
            _finding(
                f"{extension.name} has broad browser permissions",
                f"{extension.browser} extension with: {permissions}.",
                Severity.WARNING,
                "Open the browser's extension page and remove it if you do not use or trust it.",
            )
        )

    if len(flagged) > 10:
        findings.append(
            _finding(
                f"{len(flagged) - 10} more extensions have broad permissions",
                "Only the first ten are listed above.",
                Severity.WARNING,
                "Review all extensions in your browser's extension page.",
            )
        )

    if not flagged:
        findings.append(
            _finding(
                f"{len(extensions)} browser extensions installed",
                "None of the extensions Preflight could read has broad site or data access.",
                Severity.OK,
            )
        )

    if skipped:
        findings.append(
            _finding(
                f"{skipped} extension(s) could not be read",
                "Preflight could not read these manifests, so it did not judge them. "
                "Unknown does not mean unsafe.",
                Severity.INFO,
                "Review them manually in the browser's extension page.",
            )
        )

    names = sorted({extension.name for extension in extensions})
    if names:
        sample = ", ".join(names[:15])
        suffix = "" if len(names) <= 15 else f", and {len(names) - 15} more"
        findings.append(
            _finding(
                f"{len(extensions)} extension(s) scanned",
                f"Installed: {sample}{suffix}.",
                Severity.INFO,
            )
        )

    return findings
