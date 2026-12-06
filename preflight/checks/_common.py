"""Small helpers shared by built-in checks."""

from __future__ import annotations

from ..models import Finding, Severity


def finding(
    title: str,
    detail: str,
    severity: Severity,
    fix: str | None = None,
    *,
    guide: str | None = None,
    fix_url: str | None = None,
) -> Finding:
    """Build a finding, using ``guide`` as the default reference link."""
    return Finding(
        title=title,
        detail=detail,
        severity=severity,
        fix=fix,
        fix_url=fix_url or guide,
    )
