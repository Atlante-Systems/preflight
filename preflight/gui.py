"""Tkinter graphical interface for Preflight.

The GUI is a thin, standard-library front end: it runs the same checks as the
CLI, shows the findings, and exports the same HTML or JSON reports. It never
opens a network connection and never writes outside the file the user picks.

Importing this module does not import ``tkinter``. That keeps the CLI usable on
minimal Linux installs that ship Python without Tk, and lets the GUI helper
functions be tested on systems without a display.
"""

from __future__ import annotations

import os
import queue
import threading
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable, Optional

from . import i18n
from .disk_usage import DiskEntry, DiskUsageScanner
from .models import CheckResult, Finding, Severity
from .platform_utils import hostname
from .registry import Check, get_checks
from .report import render_html, render_json
from .runner import run_checks
from .snapshot import overall_severity, overall_text

LANGUAGE_CHOICES = ("en", "es")


def collect_results(checks: Iterable[Check] | None = None) -> list[CheckResult]:
    """Run checks and turn failures into reportable results.

    A failing check becomes a warning result instead of aborting the run, which
    matches the CLI and keeps one broken plugin from hiding every other result.
    """
    return run_checks(get_checks() if checks is None else checks)


def overall_label(results: list[CheckResult]) -> str:
    """Localised overall state for a set of results."""
    return overall_text(overall_severity(results))


def severity_totals(results: list[CheckResult]) -> dict[str, int]:
    """Count findings by severity code, always with every key present."""
    totals = {severity.value: 0 for severity in Severity}
    for result in results:
        for finding in result.findings:
            totals[finding.severity.value] += 1
    return totals


def summary_line(results: list[CheckResult]) -> str:
    """One line such as ``CRITICAL 1  WARNING 2  INFO 0  OK 5``."""
    totals = severity_totals(results)
    return "   ".join(
        f"{i18n.severity_label(severity)} {totals[severity]}"
        for severity in ("CRITICAL", "WARNING", "INFO", "OK")
    )


def finding_rows(results: list[CheckResult]) -> list[tuple[str, str, str, str]]:
    """Flatten findings for simple list views: (check, severity, title, detail)."""
    rows: list[tuple[str, str, str, str]] = []
    for result in results:
        for finding in result.findings:
            rows.append(
                (
                    result.title,
                    i18n.severity_label(finding.severity.value),
                    finding.title,
                    finding.detail,
                )
            )
    return rows


def export_report(results: list[CheckResult], fmt: str, *, redact: bool = False) -> str:
    """Return a ready-to-write report, defaulting to HTML."""
    if fmt == "json":
        return render_json(results, redact=redact)
    return render_html(results, redact=redact)


def default_filename(fmt: str) -> str:
    """A privacy-conscious default name for an exported report."""
    machine = "".join(
        character if character.isalnum() or character in "-_" else "-"
        for character in hostname()
    ).strip("-") or "machine"
    stamp = datetime.now().strftime("%Y-%m-%d")
    return f"preflight-{machine}-{stamp}.{'json' if fmt == 'json' else 'html'}"


def write_report(text: str, path: str | Path) -> Path:
    """Write a report to ``path`` and return the resolved destination."""
    destination = Path(path).expanduser()
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(text, encoding="utf-8")
    return destination


def _detail_text(check: CheckResult, finding: Finding | None) -> str:
    """Plain text for the details pane."""
    if finding is None:
        if check.error:
            return f"{i18n.t('gui.check_failed')}: {check.error}"
        if not check.findings:
            return i18n.t("gui.no_findings")
        return i18n.t("gui.select_finding")

    lines = [
        f"{i18n.t('gui.finding')}: {finding.title}",
        f"{i18n.t('gui.severity')}: {i18n.severity_label(finding.severity.value)}",
        "",
        finding.detail,
    ]
    if finding.fix:
        lines.extend(["", f"{i18n.t('gui.fix')}: {finding.fix}"])
    if finding.fix_url:
        lines.extend(["", f"{i18n.t('gui.guide')}: {finding.fix_url}"])
    return "\n".join(lines)


class PreflightGUI:
    """The main window. Kept small on purpose: checks live in ``preflight.checks``."""

    def __init__(self, root: Any) -> None:
        # Imported here so simply importing preflight.gui never needs a display.
        from tkinter import ttk

        self.root = root
        self.ttk = ttk
        self.results: list[CheckResult] = []
        self._items: dict[str, tuple[CheckResult, Finding | None]] = {}
        self._queue: queue.Queue[tuple[Any, ...]] = queue.Queue()
        self._running = False

        self.disk_results: list[DiskEntry] = []
        self._disk_items: dict[str, DiskEntry] = {}
        self._disk_scanner: Optional[DiskUsageScanner] = None
        self._disk_cancel = threading.Event()

        self.language_var = None
        self._build()
        self.apply_language()

    def _build(self) -> None:
        import tkinter as tk
        from tkinter import ttk

        root = self.root
        root.minsize(760, 520)

        self.container = ttk.Frame(root, padding=16)
        self.container.pack(fill="both", expand=True)

        header = ttk.Frame(self.container)
        header.pack(fill="x")
        self.title_label = ttk.Label(header, font=("Segoe UI", 20, "bold"))
        self.title_label.pack(anchor="w")
        self.subtitle_label = ttk.Label(header, wraplength=620)
        self.subtitle_label.pack(anchor="w", pady=(2, 0))

        language_row = ttk.Frame(self.container)
        language_row.pack(fill="x", pady=(12, 0))
        self.language_label = ttk.Label(language_row)
        self.language_label.pack(side="left")
        self.language_box = ttk.Combobox(
            language_row,
            state="readonly",
            width=16,
            values=[i18n.language_name(code) for code in LANGUAGE_CHOICES],
        )
        current = i18n.get_language()
        self.language_box.current(
            LANGUAGE_CHOICES.index(current) if current in LANGUAGE_CHOICES else 0
        )
        self.language_box.bind("<<ComboboxSelected>>", self._on_language)
        self.language_box.pack(side="left", padx=(8, 0))

        toolbar = ttk.Frame(self.container)
        toolbar.pack(fill="x", pady=(12, 0))
        self.run_button = ttk.Button(toolbar, command=self.start_run)
        self.run_button.pack(side="left")
        self.progress = ttk.Progressbar(toolbar, mode="indeterminate", length=180)
        self.progress.pack(side="left", padx=(12, 0))
        self.status_label = ttk.Label(toolbar)
        self.status_label.pack(side="left", padx=(12, 0))

        summary = ttk.Frame(self.container)
        summary.pack(fill="x", pady=(12, 0))
        self.overall_title = ttk.Label(summary, font=("Segoe UI", 10, "bold"))
        self.overall_title.pack(side="left")
        self.overall_value = ttk.Label(summary, font=("Segoe UI", 14, "bold"))
        self.overall_value.pack(side="left", padx=(8, 16))
        self.summary_value = ttk.Label(summary)
        self.summary_value.pack(side="left")

        panes = ttk.Panedwindow(self.container, orient="horizontal")
        panes.pack(fill="both", expand=True, pady=(12, 0))

        left = ttk.Frame(panes)
        self.tree = ttk.Treeview(left, columns=("severity",), show="tree headings")
        self.tree.heading("#0", anchor="w")
        self.tree.heading("severity", anchor="w")
        self.tree.column("#0", width=360, anchor="w")
        self.tree.column("severity", width=110, anchor="w")
        scroll = ttk.Scrollbar(left, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        panes.add(left, weight=3)

        right = ttk.Frame(panes)
        self.detail_title = ttk.Label(right, font=("Segoe UI", 10, "bold"))
        self.detail_title.pack(anchor="w")
        body = ttk.Frame(right)
        body.pack(fill="both", expand=True, pady=(6, 0))
        self.detail = tk.Text(body, wrap="word", height=12, width=40, state="disabled")
        detail_scroll = ttk.Scrollbar(body, orient="vertical", command=self.detail.yview)
        self.detail.configure(yscrollcommand=detail_scroll.set)
        self.detail.pack(side="left", fill="both", expand=True)
        detail_scroll.pack(side="right", fill="y")
        panes.add(right, weight=2)

        # -- disk usage section -------------------------------------------
        disk_frame = ttk.LabelFrame(self.container, text=i18n.t("gui.disk_usage"))
        disk_frame.pack(fill="x", pady=(12, 0))

        disk_toolbar = ttk.Frame(disk_frame)
        disk_toolbar.pack(fill="x", pady=(6, 6))

        self.disk_button = ttk.Button(disk_toolbar, command=self.start_disk_scan)
        self.disk_button.pack(side="left")

        self.disk_top_var = tk.StringVar(value="100")
        self.disk_dropdown = ttk.Combobox(
            disk_toolbar,
            state="readonly",
            width=8,
            values=["10", "50", "100"],
            textvariable=self.disk_top_var,
        )
        self.disk_dropdown.pack(side="left", padx=(8, 0))
        self.disk_top_label = ttk.Label(disk_toolbar, text=i18n.t("gui.disk_usage_top"))
        self.disk_top_label.pack(side="left", padx=(0, 16))

        self.disk_path_var = tk.StringVar(value="")
        self.disk_path_entry = ttk.Entry(
            disk_toolbar,
            textvariable=self.disk_path_var,
            width=40,
        )
        self.disk_path_entry.pack(side="left", padx=(0, 4))
        self.disk_browse_button = ttk.Button(
            disk_toolbar,
            text=i18n.t("gui.disk_usage_browse"),
            command=self._browse_disk_path,
        )
        self.disk_browse_button.pack(side="left", padx=(0, 16))

        self.disk_cancel_button = ttk.Button(
            disk_toolbar, command=self.cancel_disk_scan, state="disabled"
        )
        self.disk_cancel_button.pack(side="left", padx=(16, 0))

        self.disk_progress = ttk.Progressbar(disk_toolbar, mode="indeterminate", length=140)
        self.disk_progress.pack(side="left", padx=(16, 0))

        self.disk_status = ttk.Label(disk_toolbar)
        self.disk_status.pack(side="left", padx=(12, 0))

        disk_columns = ("size", "type", "path")
        self.disk_tree = ttk.Treeview(
            disk_frame,
            columns=disk_columns,
            show="tree headings",
            height=6,
        )
        self.disk_tree.heading("#0", text=i18n.t("gui.disk_usage_rank"), anchor="w")
        self.disk_tree.heading("size", text=i18n.t("gui.disk_usage_size"), anchor="w")
        self.disk_tree.heading("type", text=i18n.t("gui.disk_usage_type"), anchor="w")
        self.disk_tree.heading("path", text=i18n.t("gui.disk_usage_path"), anchor="w")
        self.disk_tree.column("#0", width=60, anchor="w")
        self.disk_tree.column("size", width=100, anchor="w")
        self.disk_tree.column("type", width=80, anchor="w")
        self.disk_tree.column("path", width=400, anchor="w")
        disk_scroll = ttk.Scrollbar(disk_frame, orient="vertical", command=self.disk_tree.yview)
        self.disk_tree.configure(yscrollcommand=disk_scroll.set)
        self.disk_tree.pack(side="left", fill="both", expand=True)
        disk_scroll.pack(side="right", fill="y")

        self._render_disk_results()

        # -- footer -------------------------------------------------------
        footer = ttk.Frame(self.container)
        footer.pack(fill="x", pady=(12, 0))
        self.save_html_button = ttk.Button(footer, command=lambda: self.save("html"))
        self.save_html_button.pack(side="left")
        self.save_json_button = ttk.Button(footer, command=lambda: self.save("json"))
        self.save_json_button.pack(side="left", padx=(8, 0))
        self.redact_var = tk.BooleanVar(value=True)
        self.redact_check = ttk.Checkbutton(footer, variable=self.redact_var)
        self.redact_check.pack(side="left", padx=(16, 0))

        for severity, colour in (
            ("CRITICAL", "#b42318"),
            ("WARNING", "#9a6700"),
            ("INFO", "#0969da"),
            ("OK", "#1a7f37"),
        ):
            self.tree.tag_configure(severity, foreground=colour)

    # -- language ---------------------------------------------------------

    def _on_language(self, _event: object = None) -> None:
        if self._running or getattr(self, "_disk_scanner", None) is not None:
            # Findings are produced in the language active while the check ran.
            # Refuse a switch mid-run so one report cannot mix languages.
            current = i18n.get_language()
            self.language_box.current(
                LANGUAGE_CHOICES.index(current) if current in LANGUAGE_CHOICES else 0
            )
            self.status_label.configure(text=i18n.t("gui.run_in_progress"))
            return
        code = LANGUAGE_CHOICES[self.language_box.current()]
        i18n.set_language(code)
        self.apply_language()
        if self.results:
            # Findings were produced in the previous language, so re-run them.
            self.start_run()

    def apply_language(self) -> None:
        """Refresh every piece of chrome after a language change."""
        self.root.title(i18n.t("gui.title"))
        self.title_label.configure(text=i18n.t("gui.heading"))
        self.subtitle_label.configure(text=i18n.t("gui.subheading"))
        self.language_label.configure(text=i18n.t("gui.language"))
        self.run_button.configure(text=i18n.t("gui.run"))
        self.overall_title.configure(text=f"{i18n.t('gui.overall')}:")
        self.detail_title.configure(text=i18n.t("gui.details"))
        self.save_html_button.configure(text=i18n.t("gui.save_html"))
        self.save_json_button.configure(text=i18n.t("gui.save_json"))
        self.redact_check.configure(text=i18n.t("gui.redact"))
        self.tree.heading("#0", text=i18n.t("gui.check"))
        self.tree.heading("severity", text=i18n.t("gui.severity"))
        self.disk_button.configure(text=i18n.t("gui.disk_usage"))
        self.disk_top_label.configure(text=i18n.t("gui.disk_usage_top"))
        self.disk_cancel_button.configure(text=i18n.t("gui.disk_usage_cancel"))
        self.disk_tree.heading("#0", text=i18n.t("gui.disk_usage_rank"))
        self.disk_tree.heading("size", text=i18n.t("gui.disk_usage_size"))
        self.disk_tree.heading("type", text=i18n.t("gui.disk_usage_type"))
        self.disk_tree.heading("path", text=i18n.t("gui.disk_usage_path"))
        if self.results:
            self._render_summary()
        else:
            self.overall_value.configure(text="")
            self.summary_value.configure(text="")
            self.status_label.configure(text=i18n.t("gui.ready"))
        self._render_disk_results()

    # -- running ----------------------------------------------------------

    def start_run(self) -> None:
        if self._running or self._disk_scanner is not None:
            return
        self._running = True
        self.results = []
        self._items.clear()
        for item in self.tree.get_children():
            self.tree.delete(item)
        self._set_detail("")
        self.status_label.configure(text=i18n.t("gui.running"))
        self.run_button.state(["disabled"])
        self.language_box.configure(state="disabled")
        self.progress.start(12)
        threading.Thread(target=self._worker, daemon=True).start()
        self.root.after(100, self._poll)

    def _worker(self) -> None:
        checks = get_checks()
        total = len(checks)

        def progress(current: int, _total: int, _check: Check) -> None:
            self._queue.put(("progress", current, total))

        results = run_checks(checks, on_progress=progress)
        self._queue.put(("done", results))

    def _poll(self) -> None:
        try:
            while True:
                message = self._queue.get_nowait()
                if message[0] == "progress":
                    _, current, total = message
                    self.status_label.configure(
                        text=i18n.t("gui.progress", current=current, total=total)
                    )
                elif message[0] == "done":
                    self._finish(message[1])
                    return
        except queue.Empty:
            pass
        self.root.after(100, self._poll)

    def _finish(self, results: list[CheckResult]) -> None:
        self.progress.stop()
        self.run_button.state(["!disabled"])
        self.language_box.configure(state="readonly")
        self._running = False
        self.results = results
        self.status_label.configure(text=i18n.t("gui.done"))
        self.render_results()

    # -- disk usage -------------------------------------------------------

    def start_disk_scan(self) -> None:
        if self._running or self._disk_scanner is not None:
            return
        root_path = self.disk_path_var.get().strip()
        if not root_path:
            root_path = os.path.abspath(os.sep) if os.name == "nt" else os.path.abspath(os.sep)
        root_path = os.path.abspath(root_path)
        try:
            top_n = int(self.disk_top_var.get())
        except ValueError:
            top_n = 100
        self._disk_cancel.clear()
        self.disk_results = []
        self._disk_items.clear()
        for item in self.disk_tree.get_children():
            self.disk_tree.delete(item)
        self._set_disk_status(i18n.t("gui.disk_usage_scanning"))
        self.disk_button.state(["disabled"])
        self.disk_dropdown.configure(state="disabled")
        self.disk_cancel_button.state(["!disabled"])
        self.disk_progress.start(12)
        self._disk_scanner = DiskUsageScanner(root_path, top_n=top_n)
        threading.Thread(target=self._disk_worker, daemon=True).start()
        self.root.after(100, self._disk_poll)

    def cancel_disk_scan(self) -> None:
        if self._disk_scanner is None:
            return
        self._disk_scanner.cancel()
        self.disk_cancel_button.state(["disabled"])

    def _browse_disk_path(self) -> None:
        from tkinter import filedialog

        initial = self.disk_path_var.get().strip() or None
        path = filedialog.askdirectory(
            title=i18n.t("gui.disk_usage_browse"),
            initialdir=initial if initial and os.path.isdir(initial) else None,
        )
        if path:
            self.disk_path_var.set(path)

    def _disk_worker(self) -> None:
        scanner = self._disk_scanner
        if scanner is None:
            return

        def progress(scanned: int, skipped: int) -> None:
            self._queue.put(("disk_progress", scanned, skipped))

        results = scanner.scan(progress=progress)
        if scanner.cancelled():
            self._queue.put(("disk_cancelled", None))
        else:
            self._queue.put(("disk_done", results))

    def _disk_poll(self) -> None:
        try:
            while True:
                message = self._queue.get_nowait()
                if message[0] == "disk_progress":
                    _, scanned, skipped = message
                    self._set_disk_status(
                        i18n.t(
                            "gui.disk_usage_stats",
                            scanned=scanned,
                            skipped=skipped,
                        )
                    )
                elif message[0] == "disk_done":
                    self._finish_disk_scan(message[1])
                    return
                elif message[0] == "disk_cancelled":
                    self._finish_disk_cancelled()
                    return
        except queue.Empty:
            pass
        if self._disk_scanner is not None:
            self.root.after(100, self._disk_poll)

    def _finish_disk_scan(self, results: list[DiskEntry]) -> None:
        self.disk_progress.stop()
        self.disk_button.state(["!disabled"])
        self.disk_dropdown.configure(state="readonly")
        self.disk_cancel_button.state(["disabled"])
        self._disk_scanner = None
        self.disk_results = results
        self._render_disk_results()
        self._set_disk_status(i18n.t("gui.disk_usage_done"))

    def _finish_disk_cancelled(self) -> None:
        self.disk_progress.stop()
        self.disk_button.state(["!disabled"])
        self.disk_dropdown.configure(state="readonly")
        self.disk_cancel_button.state(["disabled"])
        self._disk_scanner = None
        self._render_disk_results()
        self._set_disk_status(i18n.t("gui.disk_usage_cancelled"))

    def _render_disk_results(self) -> None:
        self._disk_items.clear()
        for item in self.disk_tree.get_children():
            self.disk_tree.delete(item)

        for entry in self.disk_results:
            item = self.disk_tree.insert(
                "",
                "end",
                text=str(entry.rank),
                values=(
                    entry.size_human(),
                    i18n.t(
                        "gui.disk_usage_file"
                        if entry.entry_type == "file"
                        else "gui.disk_usage_folder"
                    ),
                    entry.path,
                ),
                tags=(entry.entry_type,),
            )
            self._disk_items[item] = entry

        if not self.disk_results and self._disk_scanner is None:
            self._set_disk_status(i18n.t("gui.disk_usage_no_results"))

    def _set_disk_status(self, text: str) -> None:
        self.disk_status.configure(text=text)

    # -- results ----------------------------------------------------------

    def render_results(self) -> None:
        self._items.clear()
        for item in self.tree.get_children():
            self.tree.delete(item)

        for result in self.results:
            severity = result.highest_severity.value
            parent = self.tree.insert(
                "",
                "end",
                text=result.title,
                values=(i18n.severity_label(severity),),
                tags=(severity,),
                open=result.highest_severity in (Severity.CRITICAL, Severity.WARNING),
            )
            self._items[parent] = (result, None)
            for finding in result.findings:
                item = self.tree.insert(
                    parent,
                    "end",
                    text=finding.title,
                    values=(i18n.severity_label(finding.severity.value),),
                    tags=(finding.severity.value,),
                )
                self._items[item] = (result, finding)

        self._render_summary()
        children = self.tree.get_children()
        if children:
            self.tree.selection_set(children[0])
            self.tree.focus(children[0])

    def _render_summary(self) -> None:
        overall = overall_text(overall_severity(self.results))
        self.overall_value.configure(text=overall)
        self.summary_value.configure(text=summary_line(self.results))

    def _on_select(self, _event: object = None) -> None:
        selection = self.tree.selection()
        if not selection:
            return
        result, finding = self._items.get(selection[0], (None, None))
        if result is None:
            return
        self._set_detail(_detail_text(result, finding))

    def _set_detail(self, text: str) -> None:
        self.detail.configure(state="normal")
        self.detail.delete("1.0", "end")
        self.detail.insert("1.0", text)
        self.detail.configure(state="disabled")

    # -- export -----------------------------------------------------------

    def save(self, fmt: str) -> None:
        if not self.results:
            self.status_label.configure(text=i18n.t("gui.no_results"))
            return
        from tkinter import filedialog

        if fmt == "json":
            title = i18n.t("gui.save_json_title")
            filetypes = [(i18n.t("gui.json_files"), "*.json")]
            extension = ".json"
        else:
            title = i18n.t("gui.save_html_title")
            filetypes = [(i18n.t("gui.html_files"), "*.html")]
            extension = ".html"

        path = filedialog.asksaveasfilename(
            title=title,
            defaultextension=extension,
            initialfile=default_filename(fmt),
            filetypes=filetypes,
        )
        if not path:
            return
        try:
            destination = write_report(
                export_report(self.results, fmt, redact=self.redact_var.get()),
                path,
            )
        except OSError as exc:
            self.status_label.configure(text=i18n.t("gui.export_failed", error=exc))
            return
        self.status_label.configure(text=i18n.t("gui.saved", path=destination))


def run_gui(language: str | None = None) -> int:
    """Open the app window and return a process exit code."""
    i18n.set_language(language or i18n.system_language())
    try:
        import tkinter as tk
    except ImportError as exc:
        print(i18n.t("gui.tk_missing", error=exc))
        return 2

    try:
        root = tk.Tk()
    except Exception as exc:  # no display, broken Tk install, and similar
        print(i18n.t("gui.display_missing", error=exc))
        return 2

    PreflightGUI(root)
    root.mainloop()
    return 0
