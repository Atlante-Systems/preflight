import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import mock_open, patch

from preflight.checks import disk_health, os_support
from preflight.models import Severity


class OsSupportTests(unittest.TestCase):
    def test_parse_os_release(self):
        content = 'NAME="Linux Mint"\nVERSION_ID="22"\nPRETTY_NAME="Linux Mint 22"\n# comment\n\n'
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "os-release"
            path.write_text(content, encoding="utf-8")
            info = os_support._parse_os_release(str(path))
        self.assertEqual(info["NAME"], "Linux Mint")
        self.assertEqual(info["VERSION_ID"], "22")
        self.assertNotIn("# comment", info)

    def test_windows_11_is_supported_by_build_number(self):
        with patch.object(os_support.platform, "version", return_value="10.0.26100"):
            finding = os_support._windows_finding()
        self.assertEqual(finding.severity, Severity.OK)
        self.assertIn("Windows 11", finding.title)

    def test_windows_10_is_critical(self):
        with patch.object(os_support.platform, "version", return_value="10.0.19045"):
            finding = os_support._windows_finding()
        self.assertEqual(finding.severity, Severity.CRITICAL)
        self.assertIn("Windows 10", finding.title)


class WindowsSmartTests(unittest.TestCase):
    def test_linux_smart_failure_with_zero_exit_is_critical(self):
        responses = [
            (0, "/dev/sda -d ata\n", ""),
            (0, "", "SMART overall-health self-assessment test result: FAILED"),
        ]
        with patch.object(disk_health.shutil, "which", return_value="/usr/sbin/smartctl"), patch.object(
            disk_health, "run_command", side_effect=responses
        ):
            findings = disk_health._smart_findings_linux()
        self.assertTrue(findings)
        self.assertEqual(findings[0].severity, Severity.CRITICAL)

    def test_physical_disk_json_is_parsed(self):
        sample = '[{"FriendlyName":"Samsung SSD","HealthStatus":"Healthy"}]'
        with patch.object(
            disk_health, "powershell_json", return_value=json.loads(sample)
        ):
            findings = disk_health._smart_findings_windows()
        self.assertEqual(findings[0].severity, Severity.OK)
        self.assertIn("Samsung SSD", findings[0].title)

    def test_unhealthy_disk_is_critical(self):
        sample = '[{"FriendlyName":"Old HDD","HealthStatus":"Unhealthy"}]'
        with patch.object(
            disk_health, "powershell_json", return_value=json.loads(sample)
        ):
            findings = disk_health._smart_findings_windows()
        self.assertEqual(findings[0].severity, Severity.CRITICAL)


class DiskSpaceTests(unittest.TestCase):
    def test_linux_disks_keep_equal_sized_devices(self):
        mounts = (
            "/dev/sda1 /mnt/one ext4 rw 0 0\n"
            "/dev/sdb1 /mnt/two ext4 rw 0 0\n"
        )
        usage = SimpleNamespace(total=100 * 1024**3, free=50 * 1024**3)
        with patch("builtins.open", mock_open(read_data=mounts)), patch.object(
            disk_health.shutil, "disk_usage", return_value=usage
        ):
            disks = disk_health._linux_disks()
        self.assertEqual(
            {disk.mount for disk in disks},
            {"/mnt/one", "/mnt/two"},
        )

    def test_low_space_is_a_warning(self):
        disk = disk_health.DiskUsage(mount="C:\\", total_gb=100, free_gb=8)
        findings = disk_health._space_findings([disk])
        self.assertEqual(findings[0].severity, Severity.WARNING)

    def test_critical_space(self):
        disk = disk_health.DiskUsage(mount="/", total_gb=100, free_gb=2)
        findings = disk_health._space_findings([disk])
        self.assertEqual(findings[0].severity, Severity.CRITICAL)

    def test_healthy_space(self):
        disk = disk_health.DiskUsage(mount="D:\\", total_gb=1000, free_gb=500)
        findings = disk_health._space_findings([disk])
        self.assertEqual(findings[0].severity, Severity.OK)


if __name__ == "__main__":
    unittest.main()
