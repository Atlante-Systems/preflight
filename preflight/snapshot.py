"""Build, load, and redact the machine-readable Preflight report format.

The JSON snapshot is the source of truth for `preflight diff` and
`preflight fleet`. It contains no machine identifier unless the caller asks
for a redacted report first.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import __version__
from .constants import MAINTAINER, REPO_URL, SCHEMA_VERSION
from .i18n import t
from .models import SEVERITY_ORDER, CheckResult, Finding, Severity
from .platform_utils import hostname, platform_label

REDACTED_HOST = "[redacted host]"
MAX_SNAPSHOT_BYTES = 20 * 1024 * 1024

_WINDOWS_DRIVE = re.compile(r"(?<![A-Za-z0-9_])[A-Za-z]:(?=\\|[\s,.;:)\]]|$)")
_UNC_PATH = re.compile(r"\\\\[^\s\\/]+\\[^\s)\]]*")
_UNIX_MOUNT = re.compile(
    r"(?<![\w:/])/(?:home|mnt|media|Volumes|run/media|Users|srv|opt|var)"
    r"(?=/|[\s.,)]|$)(?:/[^\s,.;:)]*)?"
)
_ROOT_MOUNT = re.compile(r"(?<=on )/(?=[\s.,)])")

SEVERITIES = (Severity.CRITICAL, Severity.WARNING, Severity.INFO, Severity.OK)


class SnapshotError(ValueError):
    """A report file could not be read or was not a supported snapshot."""


def generated_at_iso() -> str:
    """Current UTC timestamp in a stable, sortable format."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def all_findings(results: Iterable[CheckResult]) -> list[Finding]:
    """Flatten every finding from a collection of check results."""
    return [finding for result in results for finding in result.findings]


def overall_severity(results: Iterable[CheckResult]) -> Severity:
    """The worst severity across all checks."""
    severities = [result.highest_severity for result in results]
    if not severities:
        return Severity.INFO
    return max(severities, key=lambda severity: SEVERITY_ORDER[severity])


def overall_text(severity: Severity) -> str:
    """A short human summary of the overall severity."""
    if severity in (Severity.WARNING, Severity.CRITICAL):
        return t("overall.needs_attention")
    return t("overall.looks_good")


def severity_counts(findings: Iterable[Finding]) -> dict[str, int]:
    """Count findings by severity, always with all four keys present."""
    counts = {severity.value: 0 for severity in SEVERITIES}
    for finding in findings:
        counts[finding.severity.value] += 1
    return counts


class Redactor:
    """Replace hostnames and common mount labels consistently."""

    def __init__(self, host: str = "", *, enabled: bool = True) -> None:
        self.host = host
        self.enabled = enabled
        self._labels: dict[tuple[str, str], str] = {}
        self._next_label = {"drive": 1, "mount": 1, "share": 1}
        self._host_pattern = (
            re.compile(rf"\b{re.escape(host)}\b", re.IGNORECASE) if host else None
        )

    def _label(self, kind: str, value: str) -> str:
        key = (kind, value)
        if key not in self._labels:
            self._labels[key] = f"[{t(f'redact.{kind}')} {self._next_label[kind]}]"
            self._next_label[kind] += 1
        return self._labels[key]

    def _undecorate(self, kind: str, value: str) -> str:
        """Redact a path but keep any trailing sentence punctuation."""
        stripped = value.rstrip(".,;:")
        return self._label(kind, stripped) + value[len(stripped):]

    def text(self, value: object) -> str:
        """Redact a value when redaction is enabled, otherwise return it unchanged."""
        text = str(value)
        if not self.enabled:
            return text
        if self._host_pattern is not None:
            text = self._host_pattern.sub(t("redact.host"), text)
        text = _UNC_PATH.sub(lambda match: self._undecorate("share", match.group(0)), text)
        text = _WINDOWS_DRIVE.sub(lambda match: self._label("drive", match.group(0).upper()), text)
        text = _UNIX_MOUNT.sub(lambda match: self._label("mount", match.group(0)), text)
        return _ROOT_MOUNT.sub(t("redact.root"), text)


def _finding_dict(finding: Finding, redactor: Redactor, key: str | None) -> dict[str, Any]:
    return {
        "title": redactor.text(finding.title),
        "detail": redactor.text(finding.detail),
        "severity": finding.severity.value,
        "fix": redactor.text(finding.fix) if finding.fix else None,
        "fix_url": finding.fix_url,
        "key": key,
    }


def _finding_keys(findings: list[Finding]) -> list[str | None]:
    """Derive language-independent keys, numbering repeated catalog entries."""
    seen: dict[str, int] = {}
    keys: list[str | None] = []
    for finding in findings:
        base = finding.key or getattr(finding.title, "catalog_key", None)
        if not base:
            keys.append(None)
            continue
        occurrence = seen.get(base, 0)
        seen[base] = occurrence + 1
        keys.append(base if occurrence == 0 else f"{base}:{occurrence}")
    return keys


def build_snapshot(
    results: list[CheckResult],
    *,
    redact: bool = False,
    generated_at: str | None = None,
    host: str | None = None,
    platform: str | None = None,
) -> dict[str, Any]:
    """Turn check results into the versioned JSON report structure."""
    host_value = hostname() if host is None else host
    platform_value = platform_label() if platform is None else platform
    redactor = Redactor(host_value, enabled=redact)
    findings = all_findings(results)
    overall = overall_severity(results)

    checks = []
    for result in results:
        keys = _finding_keys(result.findings)
        checks.append(
            {
                "id": result.check_id,
                "title": redactor.text(result.title),
                "severity": result.highest_severity.value,
                "error": redactor.text(result.error) if result.error else None,
                "findings": [
                    _finding_dict(finding, redactor, key)
                    for finding, key in zip(result.findings, keys)
                ],
            }
        )

    return {
        "schema_version": SCHEMA_VERSION,
        "generator": {
            "name": "Preflight",
            "version": __version__,
            "url": REPO_URL,
            "maintainer": MAINTAINER,
        },
        "generated_at": generated_at or generated_at_iso(),
        "host": redactor.text(host_value),
        "platform": redactor.text(platform_value),
        "overall": overall.value,
        "overall_text": overall_text(overall),
        "summary": severity_counts(findings),
        "checks": checks,
    }


def _validate_finding(
    finding: object,
    source: str,
    check_id: str,
    index: int,
) -> None:
    if not isinstance(finding, dict):
        raise SnapshotError(
            f"{source} check {check_id!r} has an invalid finding at position {index}"
        )
    for field in ("title", "detail"):
        if not isinstance(finding.get(field), str):
            raise SnapshotError(
                f"{source} check {check_id!r} finding {index} is missing a text {field!r}"
            )
    if not isinstance(finding.get("severity"), str):
        raise SnapshotError(
            f"{source} check {check_id!r} finding {index} is missing a severity"
        )


def _validate_snapshot(data: object, source: str) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise SnapshotError(f"{source} does not contain a JSON object")
    if data.get("schema_version") != SCHEMA_VERSION:
        raise SnapshotError(
            f"{source} uses snapshot schema {data.get('schema_version')!r}; "
            f"this build supports schema {SCHEMA_VERSION}"
        )
    checks = data.get("checks")
    if not isinstance(checks, list):
        raise SnapshotError(f"{source} is missing the 'checks' list")
    for index, check in enumerate(checks):
        if not isinstance(check, dict) or not isinstance(check.get("id"), str):
            raise SnapshotError(f"{source} has an invalid check at position {index}")
        findings = check.get("findings")
        if not isinstance(findings, list):
            raise SnapshotError(f"{source} check {check['id']!r} is missing a findings list")
        for finding_index, finding in enumerate(findings):
            _validate_finding(finding, source, check["id"], finding_index)
    return data


def load_snapshot(path: str | Path) -> dict[str, Any]:
    """Read and validate a JSON snapshot from disk."""
    source = Path(path)
    try:
        size = source.stat().st_size
    except OSError as exc:
        raise SnapshotError(f"could not read {source}: {exc}") from exc
    if size > MAX_SNAPSHOT_BYTES:
        raise SnapshotError(
            f"{source} is {size} bytes; the maximum supported report size is "
            f"{MAX_SNAPSHOT_BYTES} bytes"
        )
    try:
        # utf-8-sig accepts reports written by Windows tools with a BOM.
        text = source.read_text(encoding="utf-8-sig")
    except OSError as exc:
        raise SnapshotError(f"could not read {source}: {exc}") from exc
    except UnicodeDecodeError as exc:
        raise SnapshotError(f"{source} is not valid UTF-8: {exc}") from exc
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise SnapshotError(f"{source} is not valid JSON: {exc}") from exc
    return _validate_snapshot(data, str(source))


def _redact_value(value: object, redactor: Redactor) -> Any:
    if isinstance(value, str):
        return redactor.text(value)
    if isinstance(value, list):
        return [_redact_value(item, redactor) for item in value]
    if isinstance(value, dict):
        return {key: _redact_value(item, redactor) for key, item in value.items()}
    return value


def redact_snapshot(snapshot: dict[str, Any]) -> dict[str, Any]:
    """Return a copy of a snapshot with hostnames and mount labels replaced."""
    redactor = Redactor(str(snapshot.get("host", "")))
    return _redact_value(snapshot, redactor)


def dump_snapshot(snapshot: dict[str, Any]) -> str:
    """Serialize a snapshot with stable, readable formatting."""
    return json.dumps(snapshot, indent=2, ensure_ascii=False) + "\n"
