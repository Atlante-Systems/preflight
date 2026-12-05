"""Command-line interface for Preflight."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from . import __version__
from .diff import build_diff, render_diff
from .fleet import build_fleet, render_fleet
from .models import CheckResult, Severity
from .registry import BY_ID, CHECKS, Check
from .report import render_csv, render_html, render_json, render_markdown, render_text
from .snapshot import SnapshotError, build_snapshot, dump_snapshot, load_snapshot

TEXT_FORMATS = ("md", "txt", "json")
REPORT_FORMATS = ("md", "txt", "json", "csv", "html")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="preflight",
        description="Read-only PC health check with a shareable report.",
    )
    parser.add_argument("--version", action="version", version=f"preflight {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    check = add_report_arguments(
        subparsers.add_parser("check", help="run checks and write a report"),
        formats=REPORT_FORMATS,
    )
    check.add_argument("--only", metavar="IDS", help="comma-separated check IDs to run")
    check.add_argument("--skip", metavar="IDS", help="comma-separated check IDs to skip")
    check.add_argument(
        "--fail-on",
        choices=("never", "warning", "critical"),
        default="never",
        help="exit with status 1 when this severity is found (default: never)",
    )

    baseline = subparsers.add_parser(
        "baseline",
        help="save a local JSON baseline for later comparison",
    )
    baseline.add_argument(
        "-o",
        "--output",
        metavar="FILE",
        default="preflight-baseline.json",
        help="write the baseline to FILE (default: preflight-baseline.json)",
    )
    baseline.add_argument("--only", metavar="IDS", help="comma-separated check IDs to run")
    baseline.add_argument("--skip", metavar="IDS", help="comma-separated check IDs to skip")
    baseline.add_argument("--redact", action="store_true", help="redact hostname and mount labels")

    diff = add_report_arguments(
        subparsers.add_parser("diff", help="compare two JSON reports"),
        formats=TEXT_FORMATS,
    )
    diff.add_argument("before", metavar="BEFORE.json", help="older JSON report")
    diff.add_argument("after", metavar="AFTER.json", help="newer JSON report")

    fleet = add_report_arguments(
        subparsers.add_parser(
            "fleet",
            help="combine several JSON reports into an anonymised summary",
        ),
        formats=TEXT_FORMATS,
        allow_redact=False,
    )
    fleet.add_argument("reports", metavar="REPORT.json", nargs="+", help="JSON reports to combine")

    subparsers.add_parser("list", help="list available checks")
    return parser


def add_report_arguments(
    parser: argparse.ArgumentParser,
    *,
    formats: tuple[str, ...],
    allow_redact: bool = True,
) -> argparse.ArgumentParser:
    parser.add_argument("-o", "--output", metavar="FILE", help="write the result to FILE instead of stdout")
    parser.add_argument(
        "--format",
        choices=formats,
        default="md",
        help="output format (default: md)",
    )
    if allow_redact:
        parser.add_argument(
            "--redact",
            action="store_true",
            help="redact hostname and common drive or mount labels",
        )
    return parser


def _parse_ids(value: str | None) -> set[str] | None:
    if not value:
        return None
    return {part.strip() for part in value.split(",") if part.strip()}


def _select_checks(only: str | None, skip: str | None) -> list[Check]:
    only_ids = _parse_ids(only)
    skip_ids = _parse_ids(skip) or set()

    if only_ids:
        unknown = sorted(only_ids - set(BY_ID))
        if unknown:
            raise ValueError(f"unknown check ID(s): {', '.join(unknown)}")
        return [check for check in CHECKS if check.check_id in only_ids and check.check_id not in skip_ids]
    return [check for check in CHECKS if check.check_id not in skip_ids]


def _run_checks(selected: list[Check]) -> list[CheckResult]:
    results: list[CheckResult] = []
    for check in selected:
        print(f"  running {check.check_id}...", file=sys.stderr)
        try:
            findings = check.run()
            results.append(CheckResult(check.check_id, check.title, findings))
        except Exception as exc:  # a broken check must not break the report
            results.append(
                CheckResult(
                    check.check_id,
                    check.title,
                    [],
                    error=f"{type(exc).__name__}: {exc}",
                )
            )
    return results


def _render_results(results: list[CheckResult], fmt: str, *, redact: bool) -> str:
    if fmt == "txt":
        return render_text(results, redact=redact)
    if fmt == "json":
        return render_json(results, redact=redact)
    if fmt == "csv":
        return render_csv(results, redact=redact)
    if fmt == "html":
        return render_html(results, redact=redact)
    return render_markdown(results, redact=redact)


def _write_output(text: str, output: str | None) -> None:
    if not output:
        print(text)
        return
    destination = Path(output).expanduser()
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(text, encoding="utf-8")
    print(f"Wrote {destination}")


def _load_reports(paths: list[str]) -> list[dict[str, Any]]:
    return [load_snapshot(path) for path in paths]


def _exit_code(results: list[CheckResult], fail_on: str) -> int:
    if fail_on == "never":
        return 0
    for result in results:
        severity = result.highest_severity
        if fail_on == "critical" and severity == Severity.CRITICAL:
            return 1
        if fail_on == "warning" and severity in (Severity.WARNING, Severity.CRITICAL):
            return 1
    return 0


def _selected_or_none(only: str | None, skip: str | None) -> list[Check] | None:
    try:
        selected = _select_checks(only, skip)
    except ValueError as exc:
        print(f"preflight: {exc}", file=sys.stderr)
        return None
    if not selected:
        print("preflight: no checks selected", file=sys.stderr)
        return None
    return selected


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.command == "list":
        print(f"Preflight {__version__} - available checks:")
        for check in CHECKS:
            print(f"  {check.check_id:<20} {check.title}")
            print(f"  {'':<20} {check.description}")
        return 0

    if args.command in {"check", "baseline"}:
        selected = _selected_or_none(args.only, args.skip)
        if selected is None:
            return 2
        results = _run_checks(selected)

        if args.command == "baseline":
            snapshot = build_snapshot(results, redact=args.redact)
            _write_output(dump_snapshot(snapshot), args.output)
            return 0

        report = _render_results(results, args.format, redact=args.redact)
        _write_output(report, args.output)
        return _exit_code(results, args.fail_on)

    try:
        if args.command == "diff":
            before, after = _load_reports([args.before, args.after])
            report = render_diff(build_diff(before, after, redact=args.redact), args.format)
        else:
            reports = _load_reports(args.reports)
            report = render_fleet(build_fleet(reports, redact=True), args.format)
    except (SnapshotError, ValueError) as exc:
        print(f"preflight: {exc}", file=sys.stderr)
        return 2

    _write_output(report, args.output)
    return 0
