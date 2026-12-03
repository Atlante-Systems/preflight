"""The list of checks Preflight knows about.

Adding a check here is the only registration step — the CLI, report, and
tests all read from this list.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from .models import Finding


@dataclass(frozen=True)
class Check:
    check_id: str
    title: str
    description: str
    run: Callable[[], list[Finding]]


def _load_checks() -> list[Check]:
    # Imported lazily so `preflight list` does not import every platform tool.
    from .checks import disk_health, os_support, startup_load, update_posture

    return [
        Check("os_support", os_support.TITLE, os_support.DESCRIPTION, os_support.run),
        Check("disk_health", disk_health.TITLE, disk_health.DESCRIPTION, disk_health.run),
        Check("startup_load", startup_load.TITLE, startup_load.DESCRIPTION, startup_load.run),
        Check("update_posture", update_posture.TITLE, update_posture.DESCRIPTION, update_posture.run),
    ]


CHECKS: list[Check] = _load_checks()
BY_ID: dict[str, Check] = {check.check_id: check for check in CHECKS}
