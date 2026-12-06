"""The list of checks Preflight knows about.

Built-in checks live in ``preflight/checks``. Third-party checks can be
discovered through the ``preflight.checks`` Python entry-point group, so a
community package can add checks without editing this repository.
"""

from __future__ import annotations

import inspect
from dataclasses import dataclass
from typing import Any, Callable, Iterable

from . import i18n
from .models import Finding

ENTRY_POINT_GROUP = "preflight.checks"


@dataclass(frozen=True)
class Check:
    """A runnable check and the strings that describe it.

    ``title_key`` and ``description_key`` are normally translation keys such as
    ``check.os_support.title``. If a third-party check passes a plain English
    string instead, the translator returns it unchanged.
    """

    check_id: str
    title_key: str
    description_key: str
    run: Callable[[], list[Finding]]
    source: str = "built-in"

    @property
    def title(self) -> str:
        return i18n.t(self.title_key)

    @property
    def description(self) -> str:
        return i18n.t(self.description_key)


def _builtin_checks() -> list[Check]:
    # Imported lazily so `preflight list` does not import every platform tool.
    from .checks import (
        backup_status,
        browser_extensions,
        disk_encryption,
        disk_health,
        local_admin,
        os_support,
        password_manager,
        router_defaults,
        startup_load,
        update_posture,
    )

    return [
        Check("os_support", "check.os_support.title", "check.os_support.description", os_support.run),
        Check("disk_health", "check.disk_health.title", "check.disk_health.description", disk_health.run),
        Check(
            "disk_encryption",
            "check.disk_encryption.title",
            "check.disk_encryption.description",
            disk_encryption.run,
        ),
        Check(
            "backup_status",
            "check.backup_status.title",
            "check.backup_status.description",
            backup_status.run,
        ),
        Check("startup_load", "check.startup_load.title", "check.startup_load.description", startup_load.run),
        Check("update_posture", "check.update_posture.title", "check.update_posture.description", update_posture.run),
        Check("local_admin", "check.local_admin.title", "check.local_admin.description", local_admin.run),
        Check(
            "browser_extensions",
            "check.browser_extensions.title",
            "check.browser_extensions.description",
            browser_extensions.run,
        ),
        Check(
            "password_manager",
            "check.password_manager.title",
            "check.password_manager.description",
            password_manager.run,
        ),
        Check("router_defaults", "check.router_defaults.title", "check.router_defaults.description", router_defaults.run),
    ]


def _as_check(value: Any, name: str) -> Check | None:
    """Convert the many shapes a plugin may expose into a Check."""
    if isinstance(value, Check):
        return value
    if isinstance(value, type) and hasattr(value, "run"):
        value = value()
    if isinstance(value, dict):
        try:
            return Check(
                str(value["check_id"]),
                str(value.get("title", value["check_id"])),
                str(value.get("description", "")),
                value["run"],
                source="plugin",
            )
        except (KeyError, TypeError):
            return None
    if hasattr(value, "run") and hasattr(value, "check_id"):
        return Check(
            str(value.check_id),
            str(getattr(value, "title", value.check_id)),
            str(getattr(value, "description", "")),
            value.run,
            source="plugin",
        )
    return None


def _expand_plugin(value: Any, name: str) -> tuple[list[Check], str | None]:
    """Return checks from an entry point, or one readable error string."""
    try:
        if hasattr(value, "CHECKS"):
            value = value.CHECKS
        elif isinstance(value, Check):
            return [value], None
        elif inspect.ismodule(value) and hasattr(value, "run"):
            title = str(getattr(value, "TITLE", name))
            description = str(getattr(value, "DESCRIPTION", ""))
            value = Check(name, title, description, value.run, source="plugin")
        elif inspect.isclass(value):
            value = value()
        elif not hasattr(value, "run") and callable(value):
            # A bare entry point such as ``package.module:run`` is a check
            # function. Wrap it instead of calling it during discovery, so the
            # check runs only when the user asks for it.
            title = str(getattr(value, "TITLE", name))
            description = str(getattr(value, "DESCRIPTION", ""))
            return [Check(name, title, description, value, source="plugin")], None

        if isinstance(value, Check):
            return [value], None
        if isinstance(value, (list, tuple, set)):
            checks: list[Check] = []
            for index, item in enumerate(value):
                check = _as_check(item, f"{name}-{index}")
                if check is not None:
                    checks.append(check)
            return checks, None
        check = _as_check(value, name)
        if check is not None:
            return [check], None
        return [], f"{name}: did not return a Check or a list of checks"
    except Exception as exc:  # a broken plugin must not break the built-ins
        return [], f"{name}: {type(exc).__name__}: {exc}"


def _iter_entry_points() -> Iterable[Any]:
    try:
        from importlib.metadata import entry_points

        discovered = entry_points()
        if hasattr(discovered, "select"):
            return discovered.select(group=ENTRY_POINT_GROUP)
        return discovered.get(ENTRY_POINT_GROUP, [])
    except Exception:
        return ()


def load_plugin_checks(entry_points: Iterable[Any] | None = None) -> tuple[list[Check], list[str]]:
    """Load third-party checks and return them with readable error messages."""
    checks: list[Check] = []
    errors: list[str] = []
    for entry_point in _iter_entry_points() if entry_points is None else entry_points:
        name = str(getattr(entry_point, "name", entry_point))
        try:
            loaded = entry_point.load()
        except Exception as exc:
            errors.append(f"{name}: {type(exc).__name__}: {exc}")
            continue
        found, error = _expand_plugin(loaded, name)
        checks.extend(found)
        if error:
            errors.append(error)
    return checks, errors


def _load_checks() -> tuple[list[Check], list[str]]:
    builtins = _builtin_checks()
    plugins, errors = load_plugin_checks()
    known = {check.check_id for check in builtins}
    accepted: list[Check] = []
    for check in plugins:
        if not check.check_id or check.check_id in known:
            errors.append(f"{check.check_id or 'unnamed plugin'}: duplicate or empty check ID")
            continue
        known.add(check.check_id)
        accepted.append(check)
    return builtins + accepted, errors


CHECKS, PLUGIN_ERRORS = _load_checks()
BY_ID: dict[str, Check] = {check.check_id: check for check in CHECKS}
