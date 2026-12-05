import unittest

from preflight.diff import build_diff, render_diff_json, render_diff_markdown, render_diff_text
from preflight.fleet import build_fleet, render_fleet_json, render_fleet_markdown, render_fleet_text
from preflight.models import CheckResult, Finding, Severity
from preflight.snapshot import build_snapshot


def snapshot(host, results):
    return build_snapshot(
        results,
        generated_at="2026-12-05T12:00:00Z",
        host=host,
        platform="Windows 11 (build 26100)",
    )


def disk_result(space_severity, space_detail="10 GB free", extra=None):
    findings = [
        Finding("Disk space is low", space_detail, space_severity),
    ]
    if extra:
        findings.append(extra)
    return [CheckResult("disk_health", "Disk health", findings)]


class DiffTests(unittest.TestCase):
    def test_new_resolved_and_worsened_findings_are_reported(self):
        before = snapshot(
            "DESKTOP-ONE",
            disk_result(
                Severity.INFO,
                "12 GB free",
                Finding("Old startup entry", "An old app starts at login.", Severity.INFO),
            ),
        )
        after = snapshot(
            "DESKTOP-ONE",
            disk_result(
                Severity.CRITICAL,
                "2 GB free",
                Finding("New startup entry", "A new app starts at login.", Severity.WARNING),
            ),
        )

        diff = build_diff(before, after)
        self.assertEqual(diff["summary"]["worsened"], 1)
        self.assertEqual(diff["summary"]["new"], 1)
        self.assertEqual(diff["summary"]["resolved"], 1)

        markdown = render_diff_markdown(diff)
        self.assertIn("## Worsened", markdown)
        self.assertIn("## New", markdown)
        self.assertIn("## Resolved", markdown)
        self.assertIn("Disk space is low", markdown)

    def test_no_changes_is_clear(self):
        report = snapshot("DESKTOP-ONE", disk_result(Severity.OK, "100 GB free"))
        diff = build_diff(report, report)
        self.assertEqual(sum(diff["summary"].values()), 0)
        self.assertIn("No changes found.", render_diff_markdown(diff))

    def test_diff_json_is_serializable(self):
        report = snapshot("DESKTOP-ONE", disk_result(Severity.OK, "100 GB free"))
        text = render_diff_json(build_diff(report, report))
        self.assertIn('"summary"', text)
        self.assertIn('"changes"', text)

    def test_diff_text_has_summary_and_change_groups(self):
        before = snapshot("DESKTOP-ONE", disk_result(Severity.OK, "100 GB free"))
        after = snapshot("DESKTOP-ONE", disk_result(Severity.WARNING, "8 GB free"))
        text = render_diff_text(build_diff(before, after))
        self.assertIn("PREFLIGHT DIFF", text)
        self.assertIn("WORSENED", text)
        self.assertIn("Disk space is low", text)


class FleetTests(unittest.TestCase):
    def test_fleet_combines_machines_and_redacts_hosts(self):
        first = snapshot("OFFICE-PC", disk_result(Severity.WARNING, "8 GB free"))
        second = snapshot("LAPTOP", disk_result(Severity.CRITICAL, "2 GB free"))

        fleet = build_fleet([first, second])
        self.assertEqual(fleet["summary"]["machines"], 2)
        self.assertEqual(fleet["summary"]["overall"], "CRITICAL")
        self.assertEqual([machine["host"] for machine in fleet["machines"]], ["machine-1", "machine-2"])
        self.assertEqual(fleet["findings"][0]["machines"], 2)

        markdown = render_fleet_markdown(fleet)
        self.assertIn("# Preflight fleet summary", markdown)
        self.assertIn("machine-1", markdown)
        self.assertNotIn("OFFICE-PC", markdown)
        self.assertNotIn("LAPTOP", markdown)

    def test_fleet_can_keep_real_hosts_when_requested(self):
        report = snapshot("OFFICE-PC", disk_result(Severity.OK, "100 GB free"))
        fleet = build_fleet([report], redact=False)
        self.assertEqual(fleet["machines"][0]["host"], "OFFICE-PC")

    def test_fleet_text_and_json_outputs(self):
        report = snapshot("OFFICE-PC", disk_result(Severity.OK, "100 GB free"))
        fleet = build_fleet([report])
        text = render_fleet_text(fleet)
        self.assertIn("PREFLIGHT FLEET SUMMARY", text)
        self.assertIn("machine-1", text)
        self.assertNotIn("OFFICE-PC", text)

        json_text = render_fleet_json(fleet)
        self.assertIn('"machines": 1', json_text)
        self.assertIn('"host": "machine-1"', json_text)


if __name__ == "__main__":
    unittest.main()
