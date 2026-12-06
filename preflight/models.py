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


def severity_rank(value: object) -> int:
    """Sort key for a severity code, with unknown values ranked lowest."""
    try:
        return SEVERITY_ORDER[Severity(str(value))]
    except (KeyError, ValueError):
        return -1


@dataclass(frozen=True)
class Finding:
    """A single thing worth telling the user about.

    ``key`` is an optional language-independent identifier. Built-in checks can
    set it so reports generated in different languages still compare correctly.
    """

    title: str
    detail: str
    severity: Severity = Severity.INFO
    fix: str | None = None
    fix_url: str | None = None
    key: str | None = None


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
