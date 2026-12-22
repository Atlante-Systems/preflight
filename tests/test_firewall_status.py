import unittest
from unittest.mock import patch

from preflight.checks import firewall_status
from preflight.models import Severity


class WindowsTests(unittest.TestCase):
    def _finding(self, rows):
        with patch.object(firewall_status, "powershell_json", return_value=rows):
            return firewall_status._windows_finding()

    def test_all_profiles_enabled_is_ok(self):
        rows = [{"Name": "Domain", "Enabled": True}, {"Name": "Public", "Enabled": 1}]
        self.assertEqual(self._finding(rows).severity, Severity.OK)

    def test_disabled_profile_is_warning_and_named(self):
        rows = [{"Name": "Domain", "Enabled": True}, {"Name": "Public", "Enabled": False}]
        finding = self._finding(rows)
        self.assertEqual(finding.severity, Severity.WARNING)
        self.assertIn("Public", finding.detail)

    def test_unreadable_is_info(self):
        self.assertEqual(self._finding([]).severity, Severity.INFO)


class LinuxTests(unittest.TestCase):
    def _finding(self, tools, responses):
        def fake_run(args, timeout=15):
            return responses[args[0]]

        with patch.object(firewall_status.shutil, "which", side_effect=lambda n: n if n in tools else None):
            with patch.object(firewall_status, "run_command", side_effect=fake_run):
                return firewall_status._linux_finding()

    def test_ufw_active_is_ok(self):
        finding = self._finding({"ufw"}, {"ufw": (0, "Status: active\n", "")})
        self.assertEqual(finding.severity, Severity.OK)

    def test_ufw_inactive_is_warning(self):
        finding = self._finding({"ufw"}, {"ufw": (0, "Status: inactive\n", "")})
        self.assertEqual(finding.severity, Severity.WARNING)

    def test_ufw_needing_root_falls_back_to_firewalld(self):
        finding = self._finding(
            {"ufw", "firewall-cmd"},
            {"ufw": (1, "", "ERROR: You need to be root to run this script"), "firewall-cmd": (0, "running\n", "")},
        )
        self.assertEqual(finding.severity, Severity.OK)
        self.assertIn("firewalld", finding.detail)

    def test_firewalld_not_running_is_warning(self):
        finding = self._finding({"firewall-cmd"}, {"firewall-cmd": (252, "not running\n", "")})
        self.assertEqual(finding.severity, Severity.WARNING)

    def test_no_tools_is_info(self):
        self.assertEqual(self._finding(set(), {}).severity, Severity.INFO)


class MacTests(unittest.TestCase):
    def _finding(self, out):
        with patch.object(firewall_status, "run_command", return_value=(0, out, "")):
            return firewall_status._macos_finding()

    def test_enabled_is_ok(self):
        self.assertEqual(self._finding("Firewall is enabled. (State = 1)").severity, Severity.OK)

    def test_disabled_is_warning(self):
        self.assertEqual(self._finding("Firewall is disabled. (State = 0)").severity, Severity.WARNING)

    def test_unknown_output_is_info(self):
        self.assertEqual(self._finding("").severity, Severity.INFO)


class RunTests(unittest.TestCase):
    def test_unsupported_platform_is_info(self):
        with patch.object(firewall_status, "IS_WINDOWS", False), patch.object(
            firewall_status, "IS_LINUX", False
        ), patch.object(firewall_status, "IS_MACOS", False):
            findings = firewall_status.run()
        self.assertEqual([f.severity for f in findings], [Severity.INFO])


if __name__ == "__main__":
    unittest.main()
