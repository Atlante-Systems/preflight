"""Command-line interface for Preflight."""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path
from typing import Any

from . import __version__, i18n
from .diff import build_diff, render_diff
from .disk_usage import DiskUsageScanner, DiskEntry
from .fleet import build_fleet, render_fleet
from .models import CheckResult, Severity
from .registry import Check, get_by_id, get_checks, get_plugin_errors
from .report import render_csv, render_html, render_json, render_markdown, render_text
from .runner import run_checks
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
    """ArgumentParser with translated section titles, errors, and a help flag."""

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

    def error(self, message: str) -> None:
        """Write a translated argparse error, then exit like argparse does."""
        self.print_usage(sys.stderr)
        translated = _translate_argparse_message(message)
        self.exit(2, f"{self.prog}: {i18n.t('cli.error')}: {translated}\n")


_ARGPARSE_PATTERNS = (
    (
        re.compile(r"^the following arguments are required: (.+)$"),
        "cli.required_arguments",
        ("names",),
    ),
    (
        re.compile(r"^unrecognized arguments: (.+)$"),
        "cli.unrecognized_arguments",
        ("arguments",),
    ),
    (
        re.compile(r"^argument (.+?): invalid choice: (.+?) \(choose from (.+)\)$"),
        "cli.invalid_choice",
        ("argument", "value", "choices"),
    ),
    (
        re.compile(r"^argument (.+?): expected one argument$"),
        "cli.expected_one_argument",
        ("argument",),
    ),
)


def _translate_argparse_message(message: str) -> str:
    """Translate the fixed argparse messages Preflight can produce."""
    for pattern, key, names in _ARGPARSE_PATTERNS:
        match = pattern.match(message)
        if match:
            return i18n.t(key, **dict(zip(names, match.groups())))
    return message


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

    disk_usage = subparsers.add_parser(
        "disk-usage",
        help=i18n.t("cli.disk_usage_help"),
        parents=[language],
    )
    disk_usage.add_argument(
        "--top",
        metavar="N",
        type=int,
        choices=(10, 50, 100),
        default=100,
        help=i18n.t("cli.disk_usage_top_help"),
    )
    disk_usage.add_argument(
        "path",
        metavar="PATH",
        nargs="?",
        default=None,
        help=i18n.t("cli.disk_usage_path_help"),
    )
    add_report_arguments(
        disk_usage,
        formats=TEXT_FORMATS,
        allow_redact=False,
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
                candidate = argv[index + 1]
                # Do not mistake the next flag for a language value.
                if candidate and not candidate.startswith("-"):
                    return candidate
        elif argument.startswith("--language="):
            candidate = argument.split("=", 1)[1]
            if candidate and not candidate.startswith("-"):
                return candidate
    return None


def _parse_ids(value: str | None) -> set[str] | None:
    if not value:
        return None
    return {part.strip() for part in value.split(",") if part.strip()}


def _select_checks(only: str | None, skip: str | None) -> list[Check]:
    only_ids = _parse_ids(only)
    skip_ids = _parse_ids(skip) or set()
    checks = get_checks()
    known = set(get_by_id())

    unknown_skips = sorted(skip_ids - known)
    if unknown_skips:
        raise ValueError(i18n.t("cli.unknown_ids", ids=", ".join(unknown_skips)))

    if only_ids:
        unknown = sorted(only_ids - known)
        if unknown:
            raise ValueError(i18n.t("cli.unknown_ids", ids=", ".join(unknown)))
        return [
            check
            for check in checks
            if check.check_id in only_ids and check.check_id not in skip_ids
        ]
    return [check for check in checks if check.check_id not in skip_ids]


def _run_checks(selected: list[Check]) -> list[CheckResult]:
    return run_checks(
        selected,
        on_start=lambda check: print(
            i18n.t("cli.running", check_id=check.check_id), file=sys.stderr
        ),
    )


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


def _render_disk_usage(
    results: list[DiskEntry],
    scanner: DiskUsageScanner,
    fmt: str,
) -> str:
    """Render disk usage results as a report."""
    if fmt == "json":
        entries = [
            {
                "rank": entry.rank,
                "size_bytes": entry.size_bytes,
                "size": entry.size_human(),
                "type": entry.entry_type,
                "path": entry.path,
            }
            for entry in results
        ]
        import json

        return json.dumps(
            {
                "scanned": scanner._scanned,
                "skipped": scanner._skipped,
                "entries": entries,
            },
            indent=2,
            ensure_ascii=False,
        )

    lines = [
        i18n.t("cli.disk_usage_title"),
        "",
        f"{i18n.t('cli.disk_usage_scanned')}: {scanner._scanned}",
        f"{i18n.t('cli.disk_usage_skipped')}: {scanner._skipped}",
        "",
    ]

    header = f"{'#':>4}  {'Size':>10}  {'Type':<8}  Path"
    lines.append(header)
    lines.append("-" * len(header))

    for entry in results:
        lines.append(
            f"{entry.rank:>4}  {entry.size_human():>10}  "
            f"{entry.entry_type:<8}  {entry.path}"
        )

    return "\n".join(lines)


def _write_output(text: str, output: str | None) -> bool:
    if not output:
        print(text)
        return True
    destination = Path(output).expanduser()
    try:
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(text, encoding="utf-8")
    except OSError as exc:
        print(
            i18n.t("cli.prefix", message=i18n.t("cli.write_failed", path=destination, error=exc)),
            file=sys.stderr,
        )
        return False
    print(i18n.t("cli.wrote", path=destination))
    return True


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


def _print_plugin_errors() -> None:
    for error in get_plugin_errors():
        print(
            i18n.t("cli.prefix", message=i18n.t("cli.plugin_ignored", message=error)),
            file=sys.stderr,
        )


def _configure_output() -> None:
    """Use UTF-8 for redirected output so translations survive pipes and files.

    Interactive Windows consoles already handle Unicode themselves, so only
    non-terminal streams are reconfigured.
    """
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        if getattr(stream, "isatty", lambda: True)():
            continue
        try:
            reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, OSError, ValueError):
            pass


def main(argv: list[str] | None = None) -> int:
    _configure_output()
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

    if args.command == "gui":
        _print_plugin_errors()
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
        checks = get_checks()
        _print_plugin_errors()
        print(i18n.t("cli.available_checks", version=__version__))
        for check in checks:
            print(f"  {check.check_id:<20} {check.title}")
            print(f"  {'':<20} {check.description}")
        return 0

    if args.command == "disk-usage":
        root = args.path
        if root is None:
            root = os.path.abspath(os.sep) if os.name == "nt" else os.path.abspath(os.sep)
        top_n = args.top if args.top in (10, 50, 100) else 100

        try:
            scanner = DiskUsageScanner(root, top_n=top_n)
            results = scanner.scan()
        except OSError as exc:
            print(
                i18n.t("cli.prefix", message=i18n.t("cli.disk_usage_failed", error=exc)),
                file=sys.stderr,
            )
            return 2

        report = _render_disk_usage(results, scanner, args.format)
        return 0 if _write_output(report, args.output) else 2

    if args.command in {"check", "baseline"}:
        selected = _selected_or_none(args.only, args.skip)
        if selected is None:
            return 2
        _print_plugin_errors()
        results = _run_checks(selected)

        if args.command == "baseline":
            snapshot = build_snapshot(results, redact=args.redact)
            return 0 if _write_output(dump_snapshot(snapshot), args.output) else 2

        report = _render_results(results, args.format, redact=args.redact)
        if not _write_output(report, args.output):
            return 2
        return _exit_code(results, args.fail_on)

    try:
        if args.command == "diff":
            before, after = _load_reports([args.before, args.after])
            report = render_diff(build_diff(before, after, redact=args.redact), args.format)
        else:
            reports = _load_reports(args.reports)
            report = render_fleet(build_fleet(reports, redact=True), args.format)
    except (SnapshotError, ValueError, KeyError, TypeError, AttributeError) as exc:
        print(i18n.t("cli.prefix", message=str(exc)), file=sys.stderr)
        return 2

    return 0 if _write_output(report, args.output) else 2
