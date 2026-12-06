"""Command-line interface for Preflight."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from . import __version__, i18n
from .diff import build_diff, render_diff
from .fleet import build_fleet, render_fleet
from .models import CheckResult, Severity
from .registry import BY_ID, CHECKS, PLUGIN_ERRORS, Check
from .report import render_csv, render_html, render_json, render_markdown, render_text
from .snapshot import SnapshotError, build_snapshot, dump_snapshot, load_snapshot

TEXT_FORMATS = ("md", "txt", "json")
REPORT_FORMATS = ("md", "txt", "json", "csv", "html")


def _language_parent() -> argparse.ArgumentParser:
    """A shared ``--language`` flag that can appear before or after a command."""
    parent = argparse.ArgumentParser(add_help=False)
    parent.add_argument(
        "--language",
        choices=("en", "es"),
        default=argparse.SUPPRESS,
        help=i18n.t("cli.language_help"),
    )
    return parent


class _HelpFormatter(argparse.HelpFormatter):
    """Localise the ``usage:`` prefix that argparse writes itself."""

    def _format_usage(self, usage, actions, groups, prefix):
        if prefix is None:
            prefix = i18n.t("cli.usage")
        return super()._format_usage(usage, actions, groups, prefix)


class _ArgumentParser(argparse.ArgumentParser):
    """ArgumentParser with translated section titles and a custom help flag."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        kwargs.setdefault("formatter_class", _HelpFormatter)
        kwargs.setdefault("add_help", False)
        super().__init__(*args, **kwargs)
        self._positionals.title = i18n.t("cli.positional_arguments")
        self._optionals.title = i18n.t("cli.options")
        self.add_argument(
            "-h",
            "--help",
            action="help",
            help=i18n.t("cli.help_help"),
        )


def build_parser() -> argparse.ArgumentParser:
    language = _language_parent()
    parser = _ArgumentParser(
        prog="preflight",
        description=i18n.t("cli.description"),
        parents=[language],
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"preflight {__version__}",
        help=i18n.t("cli.version_help"),
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    check = add_report_arguments(
        subparsers.add_parser(
            "check",
            help=i18n.t("cli.check_help"),
            parents=[language],
        ),
        formats=REPORT_FORMATS,
    )
    check.add_argument("--only", metavar="IDS", help=i18n.t("cli.only_help"))
    check.add_argument("--skip", metavar="IDS", help=i18n.t("cli.skip_help"))
    check.add_argument(
        "--fail-on",
        choices=("never", "warning", "critical"),
        default="never",
        help=i18n.t("cli.fail_on_help"),
    )

    baseline = subparsers.add_parser(
        "baseline",
        help=i18n.t("cli.baseline_help"),
        parents=[language],
    )
    baseline.add_argument(
        "-o",
        "--output",
        metavar="FILE",
        default="preflight-baseline.json",
        help=i18n.t("cli.baseline_output_help"),
    )
    baseline.add_argument("--only", metavar="IDS", help=i18n.t("cli.only_help"))
    baseline.add_argument("--skip", metavar="IDS", help=i18n.t("cli.skip_help"))
    baseline.add_argument("--redact", action="store_true", help=i18n.t("cli.redact_help"))

    diff = add_report_arguments(
        subparsers.add_parser(
            "diff",
            help=i18n.t("cli.diff_help"),
            parents=[language],
        ),
        formats=TEXT_FORMATS,
    )
    diff.add_argument("before", metavar="BEFORE.json", help=i18n.t("cli.before_help"))
    diff.add_argument("after", metavar="AFTER.json", help=i18n.t("cli.after_help"))

    fleet = add_report_arguments(
        subparsers.add_parser(
            "fleet",
            help=i18n.t("cli.fleet_help"),
            parents=[language],
        ),
        formats=TEXT_FORMATS,
        allow_redact=False,
    )
    fleet.add_argument(
        "reports",
        metavar="REPORT.json",
        nargs="+",
        help=i18n.t("cli.reports_help"),
    )

    subparsers.add_parser(
        "list",
        help=i18n.t("cli.list_help"),
        parents=[language],
    )
    subparsers.add_parser(
        "gui",
        help=i18n.t("cli.gui_help"),
        parents=[language],
    )
    return parser


def add_report_arguments(
    parser: argparse.ArgumentParser,
    *,
    formats: tuple[str, ...],
    allow_redact: bool = True,
) -> argparse.ArgumentParser:
    parser.add_argument(
        "-o",
        "--output",
        metavar="FILE",
        help=i18n.t("cli.output_help"),
    )
    parser.add_argument(
        "--format",
        choices=formats,
        default="md",
        help=i18n.t("cli.format_help"),
    )
    if allow_redact:
        parser.add_argument(
            "--redact",
            action="store_true",
            help=i18n.t("cli.redact_help"),
        )
    return parser


def _language_from_argv(argv: list[str]) -> str | None:
    """Find ``--language`` wherever it appears, before argparse runs."""
    for index, argument in enumerate(argv):
        if argument == "--language":
            if index + 1 < len(argv):
                return argv[index + 1]
        elif argument.startswith("--language="):
            return argument.split("=", 1)[1]
    return None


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
            raise ValueError(i18n.t("cli.unknown_ids", ids=", ".join(unknown)))
        return [
            check
            for check in CHECKS
            if check.check_id in only_ids and check.check_id not in skip_ids
        ]
    return [check for check in CHECKS if check.check_id not in skip_ids]


def _run_checks(selected: list[Check]) -> list[CheckResult]:
    results: list[CheckResult] = []
    for check in selected:
        print(i18n.t("cli.running", check_id=check.check_id), file=sys.stderr)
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
    print(i18n.t("cli.wrote", path=destination))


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
        print(i18n.t("cli.prefix", message=str(exc)), file=sys.stderr)
        return None
    if not selected:
        print(i18n.t("cli.prefix", message=i18n.t("cli.no_checks")), file=sys.stderr)
        return None
    return selected


def main(argv: list[str] | None = None) -> int:
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    requested = _language_from_argv(raw_argv) or i18n.system_language()
    try:
        i18n.set_language(requested)
    except i18n.LanguageError:
        print(
            i18n.t("cli.prefix", message=i18n.t("cli.invalid_language", language=requested)),
            file=sys.stderr,
        )
        return 2

    args = build_parser().parse_args(raw_argv)
    if getattr(args, "language", None):
        i18n.set_language(args.language)

    for error in PLUGIN_ERRORS:
        print(
            i18n.t("cli.prefix", message=i18n.t("cli.plugin_ignored", message=error)),
            file=sys.stderr,
        )

    if args.command == "gui":
        try:
            from .gui import run_gui
        except ImportError as exc:  # a build without Tk should fail clearly
            print(
                i18n.t("cli.prefix", message=i18n.t("gui.tk_missing", error=exc)),
                file=sys.stderr,
            )
            return 2
        return run_gui(language=i18n.get_language())

    if args.command == "list":
        print(i18n.t("cli.available_checks", version=__version__))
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
        print(i18n.t("cli.prefix", message=str(exc)), file=sys.stderr)
        return 2

    _write_output(report, args.output)
    return 0
