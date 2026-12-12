import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from preflight.cli import _parse_ids, _select_checks, _write_output, main


class SelectionTests(unittest.TestCase):
    def test_parse_ids(self):
        self.assertEqual(_parse_ids("os_support, disk_health"), {"os_support", "disk_health"})
        self.assertIsNone(_parse_ids(""))

    def test_only_and_skip(self):
        selected = _select_checks("os_support,disk_health", "disk_health")
        self.assertEqual([check.check_id for check in selected], ["os_support"])

    def test_unknown_id_is_rejected(self):
        with self.assertRaises(ValueError):
            _select_checks("does_not_exist", None)


class CommandTests(unittest.TestCase):
    def test_output_error_is_readable_and_not_a_traceback(self):
        stderr = io.StringIO()
        with tempfile.TemporaryDirectory() as directory, contextlib.redirect_stderr(stderr):
            success = _write_output("report", directory)
        self.assertFalse(success)
        self.assertIn("could not write", stderr.getvalue())
        self.assertNotIn("Traceback", stderr.getvalue())

    def test_list_command(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = main(["list"])
        self.assertEqual(code, 0)
        self.assertIn("os_support", out.getvalue())

    def test_check_command_runs_a_single_check(self):
        out = io.StringIO()
        stderr = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(stderr):
            code = main(["check", "--only", "os_support", "--format", "txt"])
        self.assertEqual(code, 0)
        self.assertIn("PREFLIGHT REPORT", out.getvalue())
        self.assertIn("Operating system support", out.getvalue())

    def test_verbose_progress_goes_to_stderr(self):
        stderr = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(stderr):
            main(["check", "--only", "os_support"])
        self.assertIn("running os_support", stderr.getvalue())

    def test_baseline_and_diff_commands_round_trip(self):
        with tempfile.TemporaryDirectory() as directory:
            baseline = Path(directory) / "baseline.json"
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(
                    main(["baseline", "--only", "os_support", "-o", str(baseline)]),
                    0,
                )
            self.assertTrue(baseline.is_file())

            out = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                code = main(["diff", str(baseline), str(baseline), "--format", "json"])
            self.assertEqual(code, 0)
            self.assertIn('"summary"', out.getvalue())

    def test_check_html_format(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = main(["check", "--only", "os_support", "--format", "html"])
        self.assertEqual(code, 0)
        self.assertIn("<!doctype html>", out.getvalue())

    def test_check_csv_and_fleet_command(self):
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / "report.json"
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(
                    main(["check", "--only", "os_support", "--format", "json", "-o", str(report)]),
                    0,
                )

            csv_out = io.StringIO()
            with contextlib.redirect_stdout(csv_out), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(main(["check", "--only", "os_support", "--format", "csv"]), 0)
            self.assertIn("check_id,check_title", csv_out.getvalue())

            fleet_out = io.StringIO()
            with contextlib.redirect_stdout(fleet_out), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(main(["fleet", str(report)]), 0)
            self.assertIn("# Preflight fleet summary", fleet_out.getvalue())
            self.assertIn("machine-1", fleet_out.getvalue())


if __name__ == "__main__":
    unittest.main()
