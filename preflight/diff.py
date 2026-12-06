"""Compare two JSON snapshots and describe what changed."""

from __future__ import annotations

import json
from typing import Any

from .constants import SCHEMA_VERSION
from .formatting import clean_cell
from .i18n import severity_label, t
from .models import severity_rank
from .snapshot import generated_at_iso, redact_snapshot

KIND_ORDER = {
    "worsened": 0,
    "new": 1,
    "changed": 2,
    "improved": 3,
    "resolved": 4,
}
CHANGE_KEYS = ("new", "resolved", "improved", "worsened", "changed")


def _kind_label(kind: str) -> str:
    return t(f"diff.kind.{kind}")


def _metadata(snapshot: dict[str, Any]) -> dict[str, Any]:
    return {
        key: snapshot.get(key)
        for key in ("generated_at", "host", "platform", "overall", "overall_text")
    }


def _check_map(snapshot: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        str(check["id"]): check
        for check in snapshot.get("checks", [])
        if isinstance(check, dict) and isinstance(check.get("id"), str)
    }


def _check_ids(before: dict[str, Any], after: dict[str, Any]) -> list[str]:
    ids = [str(check["id"]) for check in before.get("checks", [])]
    for check in after.get("checks", []):
        check_id = str(check["id"])
        if check_id not in ids:
            ids.append(check_id)
    return ids


def _finding_key(finding: dict[str, Any]) -> object:
    """Stable identity for a finding, preferring an explicit language-free key."""
    key = finding.get("key")
    if isinstance(key, str) and key:
        return ("key", key)
    return str(finding.get("title", "")).strip().lower()


def _finding_map(check: dict[str, Any] | None) -> dict[object, dict[str, Any]]:
    """Index findings by stable key, keeping duplicate titles distinct."""
    if not check:
        return {}
    result: dict[object, dict[str, Any]] = {}
    occurrences: dict[str, int] = {}
    for finding in check.get("findings", []):
        if not isinstance(finding, dict):
            continue
        base = _finding_key(finding)
        if isinstance(base, tuple):
            key = base
        else:
            occurrence = occurrences.get(base, 0)
            occurrences[base] = occurrence + 1
            key = (base, occurrence)
        result[key] = finding
    return result


def _finding_body(finding: dict[str, Any]) -> tuple[str, str]:
    return (str(finding.get("detail", "")), str(finding.get("fix", "")))


def _has_stable_key(finding: dict[str, Any]) -> bool:
    """Whether a finding carries a language-independent identity."""
    key = finding.get("key")
    return isinstance(key, str) and bool(key)


def _change(
    kind: str,
    check_id: str,
    check_title: str,
    title: str,
    severity: str,
    *,
    before: dict[str, Any] | None = None,
    after: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "kind": kind,
        "check_id": check_id,
        "check_title": check_title,
        "title": title,
        "severity": severity,
        "before": before,
        "after": after,
    }


def build_diff(
    before: dict[str, Any],
    after: dict[str, Any],
    *,
    redact: bool = False,
) -> dict[str, Any]:
    """Compare two validated snapshots and return a structured diff."""
    if redact:
        before = redact_snapshot(before)
        after = redact_snapshot(after)

    before_checks = _check_map(before)
    after_checks = _check_map(after)
    changes: list[dict[str, Any]] = []

    for check_id in _check_ids(before, after):
        old_check = before_checks.get(check_id)
        new_check = after_checks.get(check_id)
        check_title = str((new_check or old_check or {}).get("title", check_id))
        old_error = old_check.get("error") if old_check else None
        new_error = new_check.get("error") if new_check else None

        if old_error != new_error:
            if not old_error and new_error:
                changes.append(
                    _change(
                        "new",
                        check_id,
                        check_title,
                        t("diff.check_failed", error=new_error),
                        "WARNING",
                        after={"error": new_error},
                    )
                )
            elif old_error and not new_error:
                changes.append(
                    _change(
                        "resolved",
                        check_id,
                        check_title,
                        t("diff.check_recovered"),
                        "OK",
                        before={"error": old_error},
                    )
                )
            else:
                changes.append(
                    _change(
                        "changed",
                        check_id,
                        check_title,
                        t("diff.check_error_changed"),
                        "WARNING",
                        before={"error": old_error},
                        after={"error": new_error},
                    )
                )

        old_findings = _finding_map(old_check)
        new_findings = _finding_map(new_check)

        for key, new_finding in new_findings.items():
            old_finding = old_findings.get(key)
            if old_finding is None:
                changes.append(
                    _change(
                        "new",
                        check_id,
                        check_title,
                        str(new_finding.get("title", "")),
                        str(new_finding.get("severity", "INFO")),
                        after=new_finding,
                    )
                )
                continue

            old_severity = str(old_finding.get("severity", "INFO"))
            new_severity = str(new_finding.get("severity", "INFO"))
            if old_severity != new_severity:
                kind = (
                    "improved"
                    if severity_rank(new_severity) < severity_rank(old_severity)
                    else "worsened"
                )
                changes.append(
                    _change(
                        kind,
                        check_id,
                        check_title,
                        str(new_finding.get("title", "")),
                        new_severity,
                        before=old_finding,
                        after=new_finding,
                    )
                )
            elif _finding_body(old_finding) != _finding_body(new_finding) and not _has_stable_key(
                new_finding
            ):
                # A stable key means both reports describe the same finding, so
                # translated text is presentation, not a change worth reporting.
                changes.append(
                    _change(
                        "changed",
                        check_id,
                        check_title,
                        str(new_finding.get("title", "")),
                        new_severity,
                        before=old_finding,
                        after=new_finding,
                    )
                )

        for key, old_finding in old_findings.items():
            if key in new_findings:
                continue
            changes.append(
                _change(
                    "resolved",
                    check_id,
                    check_title,
                    str(old_finding.get("title", "")),
                    str(old_finding.get("severity", "INFO")),
                    before=old_finding,
                )
            )

    changes.sort(
        key=lambda change: (
            KIND_ORDER.get(str(change["kind"]), 99),
            -severity_rank(change["severity"]),
            str(change["check_id"]),
            str(change["title"]).lower(),
        )
    )
    summary = {key: 0 for key in CHANGE_KEYS}
    for change in changes:
        summary[str(change["kind"])] += 1

    return {
        "schema_version": SCHEMA_VERSION,
        "generated_at": generated_at_iso(),
        "before": _metadata(before),
        "after": _metadata(after),
        "summary": summary,
        "changes": changes,
    }


def render_diff_markdown(diff: dict[str, Any]) -> str:
    """Render a human-readable Markdown diff."""
    before = diff["before"]
    after = diff["after"]
    summary = diff["summary"]
    lines = [
        f"# {t('diff.title')}",
        "",
        f"- **{t('diff.before')}:** {clean_cell(before.get('host'))} / "
        f"{clean_cell(before.get('platform'))} / {clean_cell(before.get('generated_at'))} / "
        f"{clean_cell(before.get('overall_text'))}",
        f"- **{t('diff.after')}:** {clean_cell(after.get('host'))} / "
        f"{clean_cell(after.get('platform'))} / {clean_cell(after.get('generated_at'))} / "
        f"{clean_cell(after.get('overall_text'))}",
        "",
        f"## {t('diff.summary')}",
        "",
        f"| {t('diff.change')} | {t('diff.count')} |",
        "|---|---:|",
    ]
    for key in KIND_ORDER:
        lines.append(f"| {_kind_label(key)} | {summary.get(key, 0)} |")

    changes = diff["changes"]
    if not changes:
        lines.extend(["", t("diff.no_changes")])
    else:
        for kind in KIND_ORDER:
            group = [change for change in changes if change["kind"] == kind]
            if not group:
                continue
            lines.extend(["", f"## {_kind_label(kind)}", ""])
            for change in group:
                lines.append(
                    f"- **{severity_label(change['severity'])} - [{change['check_id']}] "
                    f"{clean_cell(change['title'])}**"
                )
                if kind in ("improved", "worsened"):
                    lines.append(
                        "  - "
                        + t(
                            "diff.severity_changed",
                            before=severity_label(change["before"]["severity"]),
                            after=severity_label(change["after"]["severity"]),
                        )
                    )
                detail = (change.get("after") or change.get("before") or {}).get("detail")
                if detail:
                    lines.append(f"  - {t('diff.detail')}: {clean_cell(detail)}")

    lines.extend(["", "---", "", t("diff.footer"), ""])
    return "\n".join(lines)


def render_diff_text(diff: dict[str, Any]) -> str:
    """Render a plain-text diff for terminals and email."""
    before = diff["before"]
    after = diff["after"]
    summary = diff["summary"]
    lines = [
        t("diff.title").upper(),
        f"{t('diff.before')}: {before.get('host')} / {before.get('generated_at')} / "
        f"{before.get('overall_text')}",
        f"{t('diff.after')}:  {after.get('host')} / {after.get('generated_at')} / "
        f"{after.get('overall_text')}",
        "",
        t("diff.summary").upper(),
    ]
    for key in KIND_ORDER:
        lines.append(f"  {_kind_label(key):<10} {summary.get(key, 0)}")

    changes = diff["changes"]
    if not changes:
        lines.extend(["", t("diff.no_changes")])
    else:
        for kind in KIND_ORDER:
            group = [change for change in changes if change["kind"] == kind]
            if not group:
                continue
            lines.extend(["", _kind_label(kind).upper()])
            for change in group:
                lines.append(
                    f"  {severity_label(change['severity'])}: [{change['check_id']}] "
                    f"{change['title']}"
                )
                if kind in ("improved", "worsened"):
                    lines.append(
                        "    "
                        + t(
                            "diff.severity_changed",
                            before=severity_label(change["before"]["severity"]),
                            after=severity_label(change["after"]["severity"]),
                        )
                    )
                detail = (change.get("after") or change.get("before") or {}).get("detail")
                if detail:
                    lines.append(f"    {t('diff.detail')}: {detail}")

    lines.extend(["", t("diff.footer"), ""])
    return "\n".join(lines)


def render_diff_json(diff: dict[str, Any]) -> str:
    """Serialize the structured diff."""
    return json.dumps(diff, indent=2, ensure_ascii=False) + "\n"


def render_diff(diff: dict[str, Any], fmt: str) -> str:
    """Render a diff in one of the supported text formats."""
    if fmt == "txt":
        return render_diff_text(diff)
    if fmt == "json":
        return render_diff_json(diff)
    return render_diff_markdown(diff)
