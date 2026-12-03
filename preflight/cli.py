"""Command-line interface for Preflight."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .models import CheckResult, Severity
from .registry import BY_ID, CHECKS
from .report import render_markdown, render_text


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="preflight",
        description="Read-only PC health check with a shareable report.",
    )
    parser.add_argument("--version", action="version", version=f"preflight {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    check = subparsers.add_parser("check", help="run all checks and write a report")
    check.add_argument("-o", "--output", metavar="FILE", help="write the report to FILE instead of stdout")
    check.add_argument("--format", choices=("md", "txt"), default="md", help="report format (default: md)")
    check.add_argument("--only", metavar="IDS", help="comma-separated check IDs to run")
    check.add_argument("--skip", metavar="IDS", help="comma-separated check IDs to skip")
    check.add_argument(
        "--fail-on",
        choices=("never", "warning", "critical"),
        default="never",
        help="exit with status 1 when this severity is found (default: never)",
    )

    subparsers.add_parser("list", help="list available checks")
    return parser


def _parse_ids(value: str | None) -> set[str] | None:
    if not value:
        return None
    return {part.strip() for part in value.split(",") if part.strip()}


def _select_checks(only: str | None, skip: str | None) -> list:
    only_ids = _parse_ids(only)
    skip_ids = _parse_ids(skip) or set()

    if only_ids:
        unknown = sorted(only_ids - set(BY_ID))
        if unknown:
            raise ValueError(f"unknown check ID(s): {', '.join(unknown)}")
        return [check for check in CHECKS if check.check_id in only_ids and check.check_id not in skip_ids]
    return [check for check in CHECKS if check.check_id not in skip_ids]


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


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.command == "list":
        print(f"Preflight {__version__} - available checks:")
        for check in CHECKS:
            print(f"  {check.check_id:<16} {check.title}")
            print(f"  {'':<16} {check.description}")
        return 0

    try:
        selected = _select_checks(args.only, args.skip)
    except ValueError as exc:
        print(f"preflight: {exc}", file=sys.stderr)
        return 2

    if not selected:
        print("preflight: no checks selected", file=sys.stderr)
        return 2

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

    report = render_markdown(results) if args.format == "md" else render_text(results)

    if args.output:
        destination = Path(args.output).expanduser()
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(report, encoding="utf-8")
        print(f"Wrote {destination}")
    else:
        print(report)

    return _exit_code(results, args.fail_on)
