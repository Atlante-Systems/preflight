"""Entry point for the frozen Windows and Linux builds.

Running the packaged executable with no arguments is the "double-click"
experience: open the Tkinter desktop interface. Passing arguments forwards them
to the normal CLI, so the same binary behaves like ``preflight check --only
os_support`` when used from a terminal.

If Tk is unavailable, the no-argument path falls back to the old behaviour: run
every check, write a Markdown report next to the executable, and print where it
is. That keeps minimal Linux builds usable.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from preflight.cli import main


def _is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def _default_report_path() -> Path:
    base = Path(sys.executable).resolve().parent if _is_frozen() else Path.cwd()
    return base / "preflight-report.md"


def _open_report(path: Path) -> None:
    if os.environ.get("PREFLIGHT_NO_OPEN") == "1":
        return
    try:
        if sys.platform == "win32":
            os.startfile(path)  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.run(["open", str(path)], check=False, capture_output=True)
        else:
            subprocess.run(["xdg-open", str(path)], check=False, capture_output=True)
    except OSError:
        pass


def _run_gui() -> int | None:
    """Open the GUI, or return ``None`` when Tk is not available."""
    try:
        from preflight.gui import run_gui
    except ImportError:
        return None
    return run_gui()


def _run_report_fallback() -> int:
    report = _default_report_path()
    code = main(["check", "-o", str(report)])
    print(f"\nReport saved to: {report}")

    if report.exists():
        _open_report(report)

    if _is_frozen() and sys.platform == "win32" and os.environ.get("PREFLIGHT_NO_PAUSE") != "1":
        try:
            input("\nPress Enter to close this window...")
        except (EOFError, KeyboardInterrupt):
            pass
    return code


def run() -> int:
    arguments = sys.argv[1:]
    if arguments:
        return main(arguments)

    gui_code = _run_gui()
    if gui_code is not None:
        return gui_code
    return _run_report_fallback()


if __name__ == "__main__":
    raise SystemExit(run())
