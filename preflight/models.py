"""Shared data structures for findings and check results."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class Severity(str, Enum):
    """How urgently a finding should be acted on."""

    OK = "OK"
    INFO = "INFO"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"


SEVERITY_ORDER = {
    Severity.OK: 0,
    Severity.INFO: 1,
    Severity.WARNING: 2,
    Severity.CRITICAL: 3,
}


@dataclass(frozen=True)
class Finding:
    """A single thing worth telling the user about."""

    title: str
    detail: str
    severity: Severity = Severity.INFO
    fix: str | None = None
    fix_url: str | None = None


@dataclass(frozen=True)
class CheckResult:
    """The outcome of one check."""

    check_id: str
    title: str
    findings: list[Finding] = field(default_factory=list)
    error: str | None = None

    @property
    def highest_severity(self) -> Severity:
        """The worst severity present in this result."""
        if self.error:
            return Severity.WARNING
        if not self.findings:
            return Severity.INFO
        return max(
            (finding.severity for finding in self.findings),
            key=lambda severity: SEVERITY_ORDER[severity],
        )
