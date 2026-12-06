import unittest
from pathlib import Path
from unittest.mock import patch

import preflight_launcher


class LauncherTests(unittest.TestCase):
    def test_arguments_are_forwarded_to_the_cli(self):
        with patch.object(preflight_launcher, "main", return_value=7) as mocked:
            with patch.object(preflight_launcher.sys, "argv", ["preflight", "--version"]):
                self.assertEqual(preflight_launcher.run(), 7)
        mocked.assert_called_once_with(["--version"])

    def test_default_report_path_when_not_frozen(self):
        path = preflight_launcher._default_report_path()
        self.assertEqual(path.name, "preflight-report.md")
        self.assertEqual(path.parent, Path.cwd())

    def test_no_arguments_opens_the_gui(self):
        with patch.object(preflight_launcher, "_run_gui", return_value=5) as gui:
            with patch.object(preflight_launcher.sys, "argv", ["preflight"]):
                self.assertEqual(preflight_launcher.run(), 5)
        gui.assert_called_once_with()

    def test_no_arguments_falls_back_when_tk_is_missing(self):
        with patch.object(preflight_launcher, "_run_gui", return_value=None):
            with patch.object(
                preflight_launcher, "_run_report_fallback", return_value=3
            ) as fallback:
                with patch.object(preflight_launcher.sys, "argv", ["preflight"]):
                    self.assertEqual(preflight_launcher.run(), 3)
        fallback.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
