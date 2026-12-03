import contextlib
import io
import unittest

from preflight.cli import _parse_ids, _select_checks, main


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


if __name__ == "__main__":
    unittest.main()
