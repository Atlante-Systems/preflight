"""Combine several snapshots into one anonymised fleet summary."""

from __future__ import annotations

import json
from typing import Any

from .constants import SCHEMA_VERSION
from .formatting import SEVERITY_ROWS, clean_cell
from .i18n import severity_label, t
from .models import Severity, severity_rank
from .snapshot import generated_at_iso, overall_text, redact_snapshot


def _int(value: object) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def _overall(value: object) -> Severity:
    try:
        return Severity(str(value))
    except ValueError:
        return Severity.INFO


def _snapshot_counts(snapshot: dict[str, Any]) -> dict[str, int]:
    summary = snapshot.get("summary")
    if isinstance(summary, dict):
        return {severity: _int(summary.get(severity)) for severity in SEVERITY_ROWS}
    counts = {severity: 0 for severity in SEVERITY_ROWS}
    for check in snapshot.get("checks", []):
        if not isinstance(check, dict):
            continue
        for finding in check.get("findings", []):
            if not isinstance(finding, dict):
                continue
            severity = str(finding.get("severity", "INFO"))
            if severity in counts:
                counts[severity] += 1
    return counts


def _clean(text: object) -> str:
    """Backwards-compatible alias for ``formatting.clean_cell``."""
    return clean_cell(text)


def build_fleet(snapshots: list[dict[str, Any]], *, redact: bool = True) -> dict[str, Any]:
    """Aggregate snapshots, redacting machine names by default."""
    if not snapshots:
        raise ValueError(t("fleet.requires_report"))

    normalized: list[dict[str, Any]] = []
    for index, snapshot in enumerate(snapshots):
        if not isinstance(snapshot, dict):
            raise ValueError(t("fleet.invalid_report", index=index + 1))
        item = redact_snapshot(snapshot) if redact else snapshot
        if redact:
            item = dict(item)
            item["host"] = f"machine-{index + 1}"
        normalized.append(item)

    totals = {severity: 0 for severity in SEVERITY_ROWS}
    machines: list[dict[str, Any]] = []
    check_stats: dict[str, dict[str, Any]] = {}
    finding_stats: dict[tuple[str, str], dict[str, Any]] = {}
    machine_overall_values: list[str] = []
    machines_with_warnings = 0
    machines_with_criticals = 0

    for index, snapshot in enumerate(normalized):
        counts = _snapshot_counts(snapshot)
        for severity, count in counts.items():
            totals[severity] += count
        overall = str(snapshot.get("overall", "INFO"))
        machine_overall_values.append(overall)
        if overall in {"WARNING", "CRITICAL"}:
            machines_with_warnings += 1
        if overall == "CRITICAL":
            machines_with_criticals += 1
        machines.append(
            {
                "host": str(snapshot.get("host", t("fleet.unknown_host"))),
                "platform": str(snapshot.get("platform", t("fleet.unknown_platform"))),
                "overall": overall,
                "summary": counts,
            }
        )

        for check in snapshot.get("checks", []):
            if not isinstance(check, dict):
                continue
            check_id = str(check.get("id") or "unknown")
            check_title = str(check.get("title", check_id))
            severity = str(check.get("severity", "INFO"))
            stat = check_stats.setdefault(
                check_id,
                {
                    "id": check_id,
                    "title": check_title,
                    "machines": 0,
                    "severities": {item: 0 for item in SEVERITY_ROWS},
                },
            )
            stat["machines"] += 1
            if severity in stat["severities"]:
                stat["severities"][severity] += 1

            for finding in check.get("findings", []):
                if not isinstance(finding, dict):
                    continue
                title = str(finding.get("title", ""))
                stable = finding.get("key")
                key = (
                    (check_id, f"key:{stable}")
                    if isinstance(stable, str) and stable
                    else (check_id, title.lower())
                )
                entry = finding_stats.setdefault(
                    key,
                    {
                        "check_id": check_id,
                        "check_title": check_title,
                        "title": title,
                        "severity": str(finding.get("severity", "INFO")),
                        "detail": str(finding.get("detail", "")),
                        "machines": set(),
                    },
                )
                entry["machines"].add(index)
                if severity_rank(finding.get("severity")) > severity_rank(entry["severity"]):
                    entry["severity"] = str(finding.get("severity", "INFO"))

    findings = []
    for entry in finding_stats.values():
        entry["machines"] = len(entry["machines"])
        findings.append(entry)
    findings.sort(
        key=lambda item: (
            -severity_rank(item["severity"]),
            -_int(item["machines"]),
            str(item["check_id"]),
            str(item["title"]).lower(),
        )
    )

    overall = _overall(
        max(
            machine_overall_values,
            key=severity_rank,
            default="INFO",
        )
    )
    return {
        "schema_version": SCHEMA_VERSION,
        "generated_at": generated_at_iso(),
        "summary": {
            "machines": len(normalized),
            "overall": overall.value,
            "overall_text": overall_text(overall),
            "severity_counts": totals,
            "machines_with_warnings": machines_with_warnings,
            "machines_with_criticals": machines_with_criticals,
        },
        "machines": sorted(machines, key=lambda item: str(item["host"]).lower()),
        "checks": sorted(check_stats.values(), key=lambda item: str(item["id"])),
        "findings": findings,
    }


def render_fleet_markdown(fleet: dict[str, Any]) -> str:
    """Render an anonymised Markdown fleet summary."""
    summary = fleet["summary"]
    lines = [
        f"# {t('fleet.title')}",
        "",
        f"- **{t('fleet.machines')}:** {summary['machines']}",
        f"- **{t('fleet.overall')}:** {summary['overall_text']} "
        f"({severity_label(summary['overall'])})",
        f"- **{t('fleet.machines_with_warnings')}:** {summary['machines_with_warnings']}",
        f"- **{t('fleet.machines_with_criticals')}:** {summary['machines_with_criticals']}",
        "",
        f"## {t('fleet.severity_totals')}",
        "",
        f"| {t('report.severity')} | {t('fleet.findings')} |",
        "|---|---:|",
    ]
    for severity in SEVERITY_ROWS:
        lines.append(
            f"| {severity_label(severity)} | {summary['severity_counts'].get(severity, 0)} |"
        )

    lines.extend(
        [
            "",
            f"## {t('fleet.checks')}",
            "",
            f"| {t('fleet.check')} | {t('fleet.machines')} | {t('fleet.critical')} | "
            f"{t('fleet.warning')} | {t('fleet.info')} | {t('fleet.ok')} |",
            "|---|---:|---:|---:|---:|---:|",
        ]
    )
    for check in fleet["checks"]:
        severities = check["severities"]
        lines.append(
            f"| {_clean(check['title'])} (`{_clean(check['id'])}`) | {check['machines']} | "
            f"{severities.get('CRITICAL', 0)} | {severities.get('WARNING', 0)} | "
            f"{severities.get('INFO', 0)} | {severities.get('OK', 0)} |"
        )

    lines.extend(
        [
            "",
            f"## {t('fleet.most_common_findings')}",
            "",
            f"| {t('gui.finding')} | {t('fleet.check')} | {t('report.severity')} | "
            f"{t('fleet.machines')} |",
            "|---|---|---|---:|",
        ]
    )
    if not fleet["findings"]:
        lines.append(f"| {t('fleet.none')} |  |  | 0 |")
    else:
        for finding in fleet["findings"][:20]:
            lines.append(
                f"| {_clean(finding['title'])} | {_clean(finding['check_id'])} | "
                f"{severity_label(finding['severity'])} | {finding['machines']} |"
            )
    if len(fleet["findings"]) > 20:
        lines.append(
            f"| {t('fleet.and_more', count=len(fleet['findings']) - 20)} |  |  |  |"
        )

    lines.extend(
        [
            "",
            f"## {t('fleet.machines_section')}",
            "",
            f"| {t('fleet.host')} | {t('fleet.platform')} | {t('fleet.overall')} | "
            f"{t('fleet.critical')} | {t('fleet.warning')} |",
            "|---|---|---|---:|---:|",
        ]
    )
    for machine in fleet["machines"]:
        counts = machine["summary"]
        lines.append(
            f"| {_clean(machine['host'])} | {_clean(machine['platform'])} | "
            f"{severity_label(machine['overall'])} | {counts.get('CRITICAL', 0)} | "
            f"{counts.get('WARNING', 0)} |"
        )

    lines.extend(["", "---", "", t("fleet.footer"), ""])
    return "\n".join(lines)


def render_fleet_text(fleet: dict[str, Any]) -> str:
    """Render a plain-text fleet summary."""
    summary = fleet["summary"]
    lines = [
        t("fleet.title").upper(),
        f"{t('fleet.machines')}: {summary['machines']}",
        f"{t('fleet.overall')}:  {summary['overall_text']} "
        f"({severity_label(summary['overall'])})",
        f"{t('fleet.machines_with_warnings')}:  {summary['machines_with_warnings']}",
        f"{t('fleet.machines_with_criticals')}: {summary['machines_with_criticals']}",
        "",
        t("fleet.severity_totals").upper(),
    ]
    for severity in SEVERITY_ROWS:
        label = severity_label(severity)
        lines.append(f"  {label:<8} {summary['severity_counts'].get(severity, 0)}")

    lines.extend(["", t("fleet.checks").upper()])
    for check in fleet["checks"]:
        severities = check["severities"]
        lines.append(
            f"  {check['id']}: {t('fleet.machines').lower()}={check['machines']} "
            f"{t('fleet.critical').lower()}={severities.get('CRITICAL', 0)} "
            f"{t('fleet.warning').lower()}={severities.get('WARNING', 0)} "
            f"{t('fleet.info').lower()}={severities.get('INFO', 0)} "
            f"{t('fleet.ok').lower()}={severities.get('OK', 0)}"
        )

    lines.extend(["", t("fleet.most_common_findings").upper()])
    if not fleet["findings"]:
        lines.append(f"  {t('fleet.none')}")
    else:
        for finding in fleet["findings"][:20]:
            lines.append(
                f"  {severity_label(finding['severity'])}: {finding['title']} "
                f"[{finding['check_id']}] {finding['machines']}"
            )
    if len(fleet["findings"]) > 20:
        lines.append(f"  {t('fleet.and_more', count=len(fleet['findings']) - 20)}")

    lines.extend(["", t("fleet.machines_section").upper()])
    for machine in fleet["machines"]:
        counts = machine["summary"]
        lines.append(
            f"  {machine['host']} | {machine['platform']} | "
            f"{severity_label(machine['overall'])} | "
            f"{t('fleet.critical').lower()}={counts.get('CRITICAL', 0)} "
            f"{t('fleet.warning').lower()}={counts.get('WARNING', 0)}"
        )

    lines.extend(["", t("fleet.footer"), ""])
    return "\n".join(lines)


def render_fleet_json(fleet: dict[str, Any]) -> str:
    """Serialize the structured fleet summary."""
    return json.dumps(fleet, indent=2, ensure_ascii=False) + "\n"


def render_fleet(fleet: dict[str, Any], fmt: str) -> str:
    """Render a fleet summary in one of the supported text formats."""
    if fmt == "txt":
        return render_fleet_text(fleet)
    if fmt == "json":
        return render_fleet_json(fleet)
    return render_fleet_markdown(fleet)
