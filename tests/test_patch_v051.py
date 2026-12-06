import contextlib
import io
import json
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import preflight_launcher
from preflight import i18n
from preflight.cli import _language_from_argv, main
from preflight.diff import build_diff
from preflight.gui import PreflightGUI, collect_results, default_filename, export_report
from preflight.models import CheckResult, Finding, Severity
from preflight.platform_utils import run_command
from preflight.registry import Check
from preflight.report import _display_time, render_csv, render_json
from preflight.snapshot import (
    MAX_SNAPSHOT_BYTES,
    Redactor,
    SnapshotError,
    build_snapshot,
    load_snapshot,
)


def sample_results():
    return [
        CheckResult(
            "disk_health",
            "Disk health",
            [Finding("Low free space on C:\\", "7 GB free on C:\\", Severity.WARNING)],
        )
    ]


def snapshot(host, results):
    return build_snapshot(
        results,
        generated_at="2026-12-05T12:00:00Z",
        host=host,
        platform="Test platform",
    )


class SnapshotRobustnessTests(unittest.TestCase):
    def test_utf8_bom_is_accepted(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "report.json"
            path.write_text("\ufeff" + render_json(sample_results()), encoding="utf-8")
            data = load_snapshot(path)
        self.assertEqual(data["checks"][0]["id"], "disk_health")

    def test_malformed_finding_is_rejected(self):
        payload = {
            "schema_version": 1,
            "checks": [{"id": "demo", "findings": ["oops"]}],
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "report.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaises(SnapshotError):
                load_snapshot(path)

    def test_oversized_snapshot_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "report.json"
            path.write_text(render_json(sample_results()), encoding="utf-8")
            with patch("preflight.snapshot.MAX_SNAPSHOT_BYTES", 10):
                with self.assertRaises(SnapshotError):
                    load_snapshot(path)
        self.assertGreater(MAX_SNAPSHOT_BYTES, 10)

    def test_fleet_reports_a_readable_error_for_malformed_input(self):
        payload = {
            "schema_version": 1,
            "checks": [{"id": "demo", "findings": ["oops"]}],
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "report.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                code = main(["fleet", str(path)])
        self.assertEqual(code, 2)
        self.assertIn("preflight:", stderr.getvalue())
        self.assertNotIn("Traceback", stderr.getvalue())

    def test_finding_key_round_trips(self):
        results = [CheckResult("demo", "Demo", [Finding("Title", "Detail", key="demo.key")])]
        data = json.loads(render_json(results))
        self.assertEqual(data["checks"][0]["findings"][0]["key"], "demo.key")


class RedactorTests(unittest.TestCase):
    def test_bare_drive_and_windows_path(self):
        redactor = Redactor("DESKTOP-SECRET")
        self.assertEqual(redactor.text("C:"), "[drive 1]")
        self.assertEqual(redactor.text("C:\\Users\\alice\\x"), "[drive 1]\\Users\\alice\\x")
        self.assertEqual(redactor.text("D:\\"), "[drive 2]\\")

    def test_unc_path(self):
        redactor = Redactor("DESKTOP-SECRET")
        self.assertEqual(redactor.text("\\\\server\\share\\file.txt"), "[share 1]")

    def test_common_posix_mounts(self):
        for value in (
            "/Users/alice/Documents/x",
            "/srv/data/db",
            "/opt/app",
            "/var/log/syslog",
        ):
            with self.subTest(value=value):
                self.assertTrue(Redactor("host").text(value).startswith("[mount "))

    def test_urls_and_times_are_not_mistaken_for_drives(self):
        redactor = Redactor("")
        self.assertEqual(redactor.text("https://example.com"), "https://example.com")
        self.assertEqual(redactor.text("12:00"), "12:00")


class DiffPatchTests(unittest.TestCase):
    def test_duplicate_titles_do_not_collapse(self):
        before = snapshot(
            "PC",
            [
                CheckResult(
                    "demo",
                    "Demo",
                    [
                        Finding("Same title", "first", Severity.OK),
                        Finding("Same title", "second", Severity.OK),
                    ],
                )
            ],
        )
        after = snapshot(
            "PC",
            [CheckResult("demo", "Demo", [Finding("Same title", "first", Severity.OK)])],
        )
        diff = build_diff(before, after)
        self.assertEqual(diff["summary"]["resolved"], 1)
        self.assertEqual(diff["summary"]["new"], 0)

    def test_stable_key_survives_a_language_change(self):
        before = snapshot(
            "PC",
            [
                CheckResult(
                    "disk_health",
                    "Disk health",
                    [Finding("Low disk space", "2 GB free", Severity.WARNING, key="disk.low")],
                )
            ],
        )
        after = snapshot(
            "PC",
            [
                CheckResult(
                    "disk_health",
                    "Estado del disco",
                    [Finding("Poco espacio", "2 GB libres", Severity.WARNING, key="disk.low")],
                )
            ],
        )
        diff = build_diff(before, after)
        self.assertEqual(sum(diff["summary"].values()), 0)

    def test_translated_findings_get_matching_keys(self):
        i18n.set_language("en")
        before = snapshot(
            "PC",
            [
                CheckResult(
                    "demo",
                    i18n.t("check.disk_health.title"),
                    [Finding(i18n.t("check.disk_health.title"), "english", Severity.OK)],
                )
            ],
        )
        i18n.set_language("es")
        try:
            after = snapshot(
                "PC",
                [
                    CheckResult(
                        "demo",
                        i18n.t("check.disk_health.title"),
                        [Finding(i18n.t("check.disk_health.title"), "español", Severity.OK)],
                    )
                ],
            )
        finally:
            i18n.set_language("en")
        self.assertEqual(
            before["checks"][0]["findings"][0]["key"],
            after["checks"][0]["findings"][0]["key"],
        )
        self.assertEqual(sum(build_diff(before, after)["summary"].values()), 0)

    def test_repeated_translated_findings_are_numbered(self):
        i18n.set_language("en")
        data = snapshot(
            "PC",
            [
                CheckResult(
                    "demo",
                    "Demo",
                    [
                        Finding(i18n.t("check.disk_health.title"), "one", Severity.OK),
                        Finding(i18n.t("check.disk_health.title"), "two", Severity.OK),
                    ],
                )
            ],
        )
        keys = [finding["key"] for finding in data["checks"][0]["findings"]]
        self.assertEqual(keys[0], "check.disk_health.title")
        self.assertEqual(keys[1], "check.disk_health.title:1")


class CliPatchTests(unittest.TestCase):
    def tearDown(self):
        i18n.set_language("en")

    def test_language_flag_does_not_swallow_the_next_flag(self):
        self.assertIsNone(_language_from_argv(["--language", "--help"]))
        self.assertEqual(_language_from_argv(["--language=es", "list"]), "es")

    def test_spanish_argparse_error(self):
        completed = subprocess.run(
            [sys.executable, "-m", "preflight", "--language", "es", "check", "--format", "bogus"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        self.assertEqual(completed.returncode, 2)
        self.assertIn("opción no válida", completed.stderr)

    def test_spanish_missing_command_error(self):
        completed = subprocess.run(
            [sys.executable, "-m", "preflight", "--language", "es"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        self.assertEqual(completed.returncode, 2)
        self.assertIn("faltan los siguientes argumentos", completed.stderr)

    def test_language_followed_by_help_is_a_normal_usage_error(self):
        completed = subprocess.run(
            [sys.executable, "-m", "preflight", "--language", "--help"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        self.assertEqual(completed.returncode, 2)
        self.assertNotIn("unsupported language", completed.stderr)

    def test_unknown_skip_id_is_rejected(self):
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            code = main(["check", "--only", "os_support", "--skip", "does_not_exist"])
        self.assertEqual(code, 2)
        self.assertIn("does_not_exist", stderr.getvalue())

    def test_csv_headers_are_localized(self):
        i18n.set_language("es")
        text = render_csv(sample_results())
        self.assertIn("id_comprobacion", text.splitlines()[0])


class EncodingTests(unittest.TestCase):
    def test_run_command_decodes_utf8_output(self):
        code, out, err = run_command(
            [
                sys.executable,
                "-c",
                "import sys; sys.stdout.buffer.write('café'.encode('utf-8'))",
            ]
        )
        self.assertEqual(code, 0)
        self.assertEqual(out, "café")
        self.assertEqual(err, "")


class LauncherPatchTests(unittest.TestCase):
    def test_gui_returning_two_falls_back(self):
        with patch("preflight.gui.run_gui", return_value=2):
            self.assertIsNone(preflight_launcher._run_gui())


class GuiPatchTests(unittest.TestCase):
    def test_export_can_redact(self):
        with patch("preflight.snapshot.hostname", return_value="SECRET-PC"):
            text = export_report(sample_results(), "json", redact=True)
        self.assertNotIn("SECRET-PC", text)
        self.assertNotIn("C:\\\\", text)
        self.assertIn("[redacted host]", text)
        self.assertIn("[drive 1]", text)

    def test_default_filename_is_descriptive(self):
        name = default_filename("html")
        self.assertTrue(name.startswith("preflight-"))
        self.assertTrue(name.endswith(".html"))

    def test_results_follow_input_order_when_checks_run_concurrently(self):
        def slow():
            time.sleep(0.05)
            return [Finding("slow", "slow", Severity.OK)]

        def fast():
            return [Finding("fast", "fast", Severity.OK)]

        checks = [
            Check("slow", "Slow", "Slow check", slow),
            Check("fast", "Fast", "Fast check", fast),
        ]
        results = collect_results(checks)
        self.assertEqual([result.check_id for result in results], ["slow", "fast"])

    def test_language_change_is_refused_while_running(self):
        gui = object.__new__(PreflightGUI)

        class Box:
            def __init__(self) -> None:
                self.index = 1

            def current(self, index: int | None = None) -> int:
                if index is not None:
                    self.index = index
                return self.index

        class Label:
            def __init__(self) -> None:
                self.text = ""

            def configure(self, **kwargs: object) -> None:
                self.text = str(kwargs.get("text", ""))

        gui._running = True
        gui.language_box = Box()
        gui.status_label = Label()
        gui.results = [object()]
        try:
            with patch.object(PreflightGUI, "start_run") as start:
                gui._on_language()
            start.assert_not_called()
            self.assertEqual(i18n.get_language(), "en")
            self.assertEqual(gui.language_box.current(), 0)
            self.assertEqual(gui.status_label.text, i18n.t("gui.run_in_progress"))
        finally:
            i18n.set_language("en")

    def test_language_change_reruns_existing_results(self):
        gui = object.__new__(PreflightGUI)

        class Box:
            def current(self) -> int:
                return 1

        gui._running = False
        gui.language_box = Box()
        gui.results = [object()]
        try:
            with patch.object(PreflightGUI, "apply_language") as apply:
                with patch.object(PreflightGUI, "start_run") as start:
                    gui._on_language()
            apply.assert_called_once_with()
            start.assert_called_once_with()
            self.assertEqual(i18n.get_language(), "es")
        finally:
            i18n.set_language("en")


class RegistryLazyTests(unittest.TestCase):
    def test_importing_the_registry_does_not_load_checks(self):
        completed = subprocess.run(
            [
                sys.executable,
                "-c",
                "import preflight.registry as r; print(r._checks is None)",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        self.assertEqual(completed.stdout.strip(), "True")


class TimeFormatTests(unittest.TestCase):
    def test_only_the_trailing_z_is_replaced(self):
        self.assertEqual(_display_time("2026-12-05T12:00:00Z"), "2026-12-05 12:00:00 UTC")
        self.assertEqual(
            _display_time("2026-12-05T12:00:00+00:00"),
            "2026-12-05 12:00:00+00:00",
        )


if __name__ == "__main__":
    unittest.main()
