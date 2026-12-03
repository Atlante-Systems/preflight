import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from preflight.checks import (
    backup_status,
    browser_extensions,
    disk_encryption,
    local_admin,
    password_manager,
    router_defaults,
)
from preflight.models import Severity


class BackupStatusTests(unittest.TestCase):
    def test_file_history_configuration_is_detected(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / "Microsoft" / "Windows" / "FileHistory" / "Configuration"
            config.mkdir(parents=True)
            (config / "Config1.xml").write_text("<config />", encoding="utf-8")
            with patch.dict(os.environ, {"LOCALAPPDATA": directory}):
                evidence = backup_status._file_history_configured()
        self.assertIsNotNone(evidence)

    def test_windows_backup_app_is_info_not_ok(self):
        with patch.object(backup_status, "_file_history_configured", return_value=None):
            with patch.object(backup_status, "installed_windows_apps", return_value=["Backblaze"]):
                finding = backup_status._windows_finding()
        self.assertEqual(finding.severity, Severity.INFO)

    def test_linux_configuration_is_ok(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / "timeshift.json"
            config.write_text("{}", encoding="utf-8")
            with patch.object(backup_status, "LINUX_CONFIG_PATHS", (str(config),)):
                finding = backup_status._linux_finding()
        self.assertEqual(finding.severity, Severity.OK)

    def test_time_machine_destination_is_ok(self):
        with patch.object(backup_status, "run_command", return_value=(0, "Name: Time Capsule\nKind: Network", "")):
            finding = backup_status._macos_finding()
        self.assertEqual(finding.severity, Severity.OK)


class DiskEncryptionTests(unittest.TestCase):
    def test_bitlocker_on_is_ok(self):
        payload = json.dumps([{"MountPoint": "C:", "VolumeStatus": "FullyEncrypted", "ProtectionStatus": "On"}])
        with patch.object(disk_encryption, "powershell", return_value=(0, payload, "")):
            findings = disk_encryption._bitlocker_findings()
        self.assertEqual(findings[0].severity, Severity.OK)

    def test_bitlocker_off_is_warning(self):
        payload = json.dumps([{"MountPoint": "C:", "VolumeStatus": "FullyDecrypted", "ProtectionStatus": "Off"}])
        with patch.object(disk_encryption, "powershell", return_value=(0, payload, "")):
            findings = disk_encryption._bitlocker_findings()
        self.assertEqual(findings[0].severity, Severity.WARNING)

    def test_linux_encrypted_root_is_ok(self):
        with patch.object(disk_encryption, "run_command", return_value=(0, "/dev/mapper/cryptroot", "")):
            finding = disk_encryption._linux_finding()
        self.assertEqual(finding.severity, Severity.OK)

    def test_filevault_on_is_ok(self):
        with patch.object(disk_encryption, "run_command", return_value=(0, "FileVault is On.", "")):
            finding = disk_encryption._macos_finding()
        self.assertEqual(finding.severity, Severity.OK)


class LocalAdminTests(unittest.TestCase):
    def test_windows_administrator_sid_is_warning(self):
        output = (
            '"Group Name","Type","SID","Attributes"\n'
            '"BUILTIN\\Administrators","Alias","S-1-5-32-544","Group used for deny only"\n'
        )
        with patch.object(local_admin, "run_command", return_value=(0, output, "")):
            finding = local_admin._windows_finding()
        self.assertEqual(finding.severity, Severity.WARNING)
        self.assertIn("administrator", finding.title.lower())

    def test_windows_no_admin_sid_is_ok(self):
        output = '"Group Name","Type","SID","Attributes"\n"Users","Alias","S-1-5-32-545","Mandatory group"\n'
        with patch.object(local_admin, "run_command", return_value=(0, output, "")):
            finding = local_admin._windows_finding()
        self.assertEqual(finding.severity, Severity.OK)

    def test_posix_sudo_group_is_warning(self):
        with patch.object(local_admin.os, "getuid", return_value=1000, create=True):
            with patch.object(local_admin, "run_command", return_value=(0, "alex sudo users", "")):
                finding = local_admin._posix_finding()
        self.assertEqual(finding.severity, Severity.WARNING)


class BrowserExtensionTests(unittest.TestCase):
    def test_all_urls_is_broad(self):
        broad = browser_extensions._broad_permissions(["storage"], ["<all_urls>"])
        self.assertIn("<all_urls>", broad)

    def test_private_permissions_are_not_broad(self):
        broad = browser_extensions._broad_permissions(["storage", "activeTab"], ["https://example.com/*"])
        self.assertEqual(broad, ())

    def test_chromium_manifest_and_localised_name(self):
        with tempfile.TemporaryDirectory() as directory:
            profile = Path(directory)
            manifest_path = profile / "Extensions" / "abcdef" / "1.0" / "manifest.json"
            manifest_path.parent.mkdir(parents=True)
            manifest_path.write_text(
                json.dumps(
                    {
                        "name": "__MSG_extName__",
                        "default_locale": "en",
                        "permissions": ["storage"],
                        "host_permissions": ["<all_urls>"],
                    }
                ),
                encoding="utf-8",
            )
            messages = manifest_path.parent / "_locales" / "en" / "messages.json"
            messages.parent.mkdir(parents=True)
            messages.write_text(json.dumps({"extName": {"message": "Useful Helper"}}), encoding="utf-8")

            extensions, skipped = browser_extensions._scan_chromium_profile("Chrome", profile)

        self.assertEqual(skipped, 0)
        self.assertEqual(extensions[0].name, "Useful Helper")
        self.assertIn("<all_urls>", extensions[0].broad)

    def test_firefox_only_user_installed_extensions_are_judged(self):
        data = {
            "addons": [
                {
                    "type": "extension",
                    "location": "app-profile",
                    "active": True,
                    "defaultLocale": {"name": "User Addon"},
                    "id": "user@example.com",
                    "userPermissions": {"permissions": ["tabs"], "origins": ["<all_urls>"]},
                },
                {
                    "type": "extension",
                    "location": "app-builtin-addons",
                    "active": True,
                    "defaultLocale": {"name": "Built in"},
                    "id": "builtin@example.com",
                    "userPermissions": {"permissions": ["tabs"], "origins": ["<all_urls>"]},
                },
            ]
        }
        with tempfile.TemporaryDirectory() as directory:
            profile = Path(directory)
            (profile / "extensions.json").write_text(json.dumps(data), encoding="utf-8")
            extensions, skipped = browser_extensions._scan_firefox_profile(profile)

        self.assertEqual(skipped, 0)
        self.assertEqual([extension.name for extension in extensions], ["User Addon"])
        self.assertTrue(extensions[0].broad)


class RouterDefaultsTests(unittest.TestCase):
    def test_windows_gateway(self):
        with patch.object(router_defaults, "powershell", return_value=(0, "192.168.1.1", "")):
            self.assertEqual(router_defaults._windows_gateway(), "192.168.1.1")

    def test_linux_gateway(self):
        with patch.object(
            router_defaults,
            "run_command",
            return_value=(0, "default via 10.0.0.1 dev eth0 proto dhcp", ""),
        ):
            self.assertEqual(router_defaults._linux_gateway(), "10.0.0.1")

    def test_macos_gateway(self):
        with patch.object(
            router_defaults,
            "run_command",
            return_value=(0, "route to: default\ngateway: 192.168.0.1", ""),
        ):
            self.assertEqual(router_defaults._macos_gateway(), "192.168.0.1")


class GuideTests(unittest.TestCase):
    def test_every_new_check_has_a_guide_file(self):
        root = Path(__file__).resolve().parents[1] / "docs" / "guides"
        modules = (
            backup_status,
            disk_encryption,
            browser_extensions,
            local_admin,
            router_defaults,
            password_manager,
        )
        for module in modules:
            slug = module.GUIDE.rsplit("/", 1)[-1]
            self.assertTrue((root / slug).is_file(), f"missing guide for {module.TITLE}")


class PasswordManagerTests(unittest.TestCase):
    def test_windows_detects_bitwarden(self):
        with patch.object(password_manager, "installed_windows_apps", return_value=["Bitwarden"]):
            finding = password_manager._windows_finding()
        self.assertEqual(finding.severity, Severity.OK)

    def test_windows_missing_manager_is_info(self):
        with patch.object(password_manager, "installed_windows_apps", return_value=[]):
            finding = password_manager._windows_finding()
        self.assertEqual(finding.severity, Severity.INFO)

    def test_linux_detects_keepassxc(self):
        with patch.object(password_manager.shutil, "which", return_value="/usr/bin/keepassxc"):
            finding = password_manager._posix_finding()
        self.assertEqual(finding.severity, Severity.OK)


if __name__ == "__main__":
    unittest.main()
