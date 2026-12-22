import unittest

from preflight.registry import BY_ID, CHECKS


class RegistryTests(unittest.TestCase):
    def test_expected_checks_are_registered(self):
        self.assertEqual(
            {check.check_id for check in CHECKS},
            {
                "os_support",
                "disk_health",
                "disk_encryption",
                "backup_status",
                "startup_load",
                "firewall_status",
                "update_posture",
                "local_admin",
                "browser_extensions",
                "password_manager",
                "router_defaults",
            },
        )

    def test_ids_are_unique(self):
        ids = [check.check_id for check in CHECKS]
        self.assertEqual(len(ids), len(set(ids)))

    def test_by_id_index_matches(self):
        for check in CHECKS:
            self.assertIs(BY_ID[check.check_id], check)
            self.assertTrue(callable(check.run))
            self.assertTrue(check.title)
            self.assertTrue(check.description)


if __name__ == "__main__":
    unittest.main()
