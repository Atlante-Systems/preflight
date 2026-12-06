"""Entry point for the frozen Windows and Linux builds.

Running the packaged executable with no arguments is the "double-click"
experience: open the Tkinter graphical interface. Passing arguments forwards them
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

from preflight import i18n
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


def _console_window() -> int | None:
    """The current console handle on a frozen Windows build, if any."""
    if not (_is_frozen() and sys.platform == "win32"):
        return None
    try:
        import ctypes

        return int(ctypes.windll.kernel32.GetConsoleWindow()) or None
    except (AttributeError, OSError):
        return None


def _show_console(visible: bool) -> None:
    window = _console_window()
    if window is None:
        return
    try:
        import ctypes

        ctypes.windll.user32.ShowWindow(window, 5 if visible else 0)
    except (AttributeError, OSError):
        pass


def _run_gui() -> int | None:
    """Open the GUI, or return ``None`` when Tk or a display is unavailable."""
    try:
        from preflight.gui import run_gui
    except ImportError:
        return None
    # A double-clicked build should show the window, not a terminal behind it.
    _show_console(False)
    code = run_gui()
    if code == 2:
        # Tk or the display is missing: restore the console for the fallback.
        _show_console(True)
        return None
    return code


def _run_report_fallback() -> int:
    report = _default_report_path()
    code = main(["check", "-o", str(report)])
    print(i18n.t("launcher.report_saved", path=report))

    if report.exists():
        _open_report(report)

    if _is_frozen() and sys.platform == "win32" and os.environ.get("PREFLIGHT_NO_PAUSE") != "1":
        try:
            input(i18n.t("launcher.press_enter"))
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
