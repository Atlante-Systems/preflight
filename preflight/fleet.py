"""Combine several snapshots into one anonymised fleet summary."""

from __future__ import annotations

import json
from typing import Any

from .constants import SCHEMA_VERSION
from .models import SEVERITY_ORDER, Severity
from .snapshot import generated_at_iso, overall_text, redact_snapshot

SEVERITY_ROWS = ("CRITICAL", "WARNING", "INFO", "OK")


def _severity_rank(value: object) -> int:
    try:
        return SEVERITY_ORDER[Severity(str(value))]
    except (KeyError, ValueError):
        return -1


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
        for finding in check.get("findings", []):
            severity = str(finding.get("severity", "INFO"))
            if severity in counts:
                counts[severity] += 1
    return counts


def _clean(text: object) -> str:
    return str(text).replace("|", "\\|").replace("\r", " ").replace("\n", " ")


def build_fleet(snapshots: list[dict[str, Any]], *, redact: bool = True) -> dict[str, Any]:
    """Aggregate snapshots, redacting machine names by default."""
    if not snapshots:
        raise ValueError("at least one report is required")

    normalized: list[dict[str, Any]] = []
    for index, snapshot in enumerate(snapshots):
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
                "host": str(snapshot.get("host", "unknown-host")),
                "platform": str(snapshot.get("platform", "unknown platform")),
                "overall": overall,
                "summary": counts,
            }
        )

        for check in snapshot.get("checks", []):
            check_id = str(check.get("id", "unknown"))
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
                title = str(finding.get("title", ""))
                key = (check_id, title.lower())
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
                if _severity_rank(finding.get("severity")) > _severity_rank(entry["severity"]):
                    entry["severity"] = str(finding.get("severity", "INFO"))

    findings = []
    for entry in finding_stats.values():
        entry["machines"] = len(entry["machines"])
        findings.append(entry)
    findings.sort(
        key=lambda item: (
            -_severity_rank(item["severity"]),
            -_int(item["machines"]),
            str(item["check_id"]),
            str(item["title"]).lower(),
        )
    )

    overall = _overall(
        max(
            machine_overall_values,
            key=_severity_rank,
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
        "# Preflight fleet summary",
        "",
        f"- **Machines:** {summary['machines']}",
        f"- **Overall:** {summary['overall_text']} ({summary['overall']})",
        f"- **Machines with warnings:** {summary['machines_with_warnings']}",
        f"- **Machines with critical findings:** {summary['machines_with_criticals']}",
        "",
        "## Severity totals",
        "",
        "| Severity | Findings |",
        "|---|---:|",
    ]
    for severity in SEVERITY_ROWS:
        lines.append(f"| {severity} | {summary['severity_counts'].get(severity, 0)} |")

    lines.extend(
        [
            "",
            "## Checks",
            "",
            "| Check | Machines | Critical | Warning | Info | OK |",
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
            "## Most common findings",
            "",
            "| Finding | Check | Severity | Machines |",
            "|---|---|---|---:|",
        ]
    )
    if not fleet["findings"]:
        lines.append("| None |  |  | 0 |")
    else:
        for finding in fleet["findings"][:20]:
            lines.append(
                f"| {_clean(finding['title'])} | {_clean(finding['check_id'])} | "
                f"{finding['severity']} | {finding['machines']} |"
            )
    if len(fleet["findings"]) > 20:
        lines.append(f"| ...and {len(fleet['findings']) - 20} more |  |  |  |")

    lines.extend(
        [
            "",
            "## Machines",
            "",
            "| Host | Platform | Overall | Critical | Warning |",
            "|---|---|---|---:|---:|",
        ]
    )
    for machine in fleet["machines"]:
        counts = machine["summary"]
        lines.append(
            f"| {_clean(machine['host'])} | {_clean(machine['platform'])} | "
            f"{machine['overall']} | {counts.get('CRITICAL', 0)} | {counts.get('WARNING', 0)} |"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            "Hostnames and common mount labels are always redacted. Nothing was uploaded.",
            "",
        ]
    )
    return "\n".join(lines)


def render_fleet_text(fleet: dict[str, Any]) -> str:
    """Render a plain-text fleet summary."""
    summary = fleet["summary"]
    lines = [
        "PREFLIGHT FLEET SUMMARY",
        f"Machines: {summary['machines']}",
        f"Overall:  {summary['overall_text']} ({summary['overall']})",
        f"Machines with warnings:  {summary['machines_with_warnings']}",
        f"Machines with criticals: {summary['machines_with_criticals']}",
        "",
        "SEVERITY TOTALS",
    ]
    for severity in SEVERITY_ROWS:
        lines.append(f"  {severity:<8} {summary['severity_counts'].get(severity, 0)}")

    lines.extend(["", "CHECKS"])
    for check in fleet["checks"]:
        severities = check["severities"]
        lines.append(
            f"  {check['id']}: machines={check['machines']} "
            f"critical={severities.get('CRITICAL', 0)} "
            f"warning={severities.get('WARNING', 0)} "
            f"info={severities.get('INFO', 0)} ok={severities.get('OK', 0)}"
        )

    lines.extend(["", "MOST COMMON FINDINGS"])
    if not fleet["findings"]:
        lines.append("  None")
    else:
        for finding in fleet["findings"][:20]:
            lines.append(
                f"  {finding['severity']}: {finding['title']} "
                f"[{finding['check_id']}] on {finding['machines']} machine(s)"
            )
    if len(fleet["findings"]) > 20:
        lines.append(f"  ...and {len(fleet['findings']) - 20} more")

    lines.extend(["", "MACHINES"])
    for machine in fleet["machines"]:
        counts = machine["summary"]
        lines.append(
            f"  {machine['host']} | {machine['platform']} | {machine['overall']} | "
            f"critical={counts.get('CRITICAL', 0)} warning={counts.get('WARNING', 0)}"
        )

    lines.extend(["", "Hostnames and common mount labels are always redacted. Nothing was uploaded.", ""])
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
