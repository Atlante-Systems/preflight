import csv
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from preflight.models import CheckResult, Finding, Severity
from preflight.report import render_csv, render_html, render_json
from preflight.snapshot import SnapshotError, load_snapshot, redact_snapshot


def sample_results():
    return [
        CheckResult(
            "disk_health",
            "Disk health",
            [
                Finding(
                    "Low free space on C:\\",
                    "7.4 GB free of 256.0 GB on C:\\.",
                    Severity.WARNING,
                    fix="Free up space.",
                    fix_url="https://example.com/guide",
                )
            ],
        )
    ]


class JsonReportTests(unittest.TestCase):
    def test_json_has_versioned_schema_and_findings(self):
        data = json.loads(render_json(sample_results()))
        self.assertEqual(data["schema_version"], 1)
        self.assertEqual(data["generator"]["name"], "Preflight")
        self.assertEqual(data["checks"][0]["id"], "disk_health")
        self.assertEqual(data["checks"][0]["findings"][0]["severity"], "WARNING")
        self.assertIn("generated_at", data)
        self.assertEqual(data["summary"]["WARNING"], 1)

    def test_redaction_replaces_host_and_drive_labels(self):
        with patch("preflight.snapshot.hostname", return_value="DESKTOP-ABC"):
            data = json.loads(render_json(sample_results(), redact=True))
        text = json.dumps(data)
        self.assertNotIn("DESKTOP-ABC", text)
        self.assertNotIn("C:\\\\", text)
        self.assertIn("[redacted host]", text)
        self.assertIn("[drive 1]", text)

    def test_redact_snapshot_is_a_copy(self):
        original = json.loads(render_json(sample_results()))
        redacted = redact_snapshot(original)
        self.assertIsNot(original, redacted)
        self.assertEqual(original["checks"][0]["findings"][0]["title"], "Low free space on C:\\")
        self.assertNotEqual(redacted["checks"][0]["findings"][0]["title"], original["checks"][0]["findings"][0]["title"])


class CsvReportTests(unittest.TestCase):
    def test_csv_has_one_row_per_finding(self):
        rows = list(csv.DictReader(io.StringIO(render_csv(sample_results()))))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["check_id"], "disk_health")
        self.assertEqual(rows[0]["finding_severity"], "WARNING")
        self.assertIn("Low free space", rows[0]["finding_title"])

    def test_csv_neutralizes_formula_cells(self):
        results = [
            CheckResult(
                "demo",
                "Demo",
                [Finding("=cmd|calc", "@SUM(1)", Severity.INFO)],
            )
        ]
        rows = list(csv.DictReader(io.StringIO(render_csv(results))))
        self.assertEqual(rows[0]["finding_title"], "'=cmd|calc")
        self.assertEqual(rows[0]["finding_detail"], "'@SUM(1)")


class HtmlReportTests(unittest.TestCase):
    def test_html_is_self_contained_and_print_friendly(self):
        document = render_html(sample_results())
        self.assertIn("<!doctype html>", document)
        self.assertIn("@media print", document)
        self.assertIn("finding-warning", document)
        self.assertIn("Low free space", document)
        self.assertNotIn("<link rel=", document)
        self.assertNotIn("<script", document)

    def test_html_escapes_finding_text(self):
        results = [
            CheckResult(
                "demo",
                "Demo",
                [Finding("<script>alert(1)</script>", "A & B", Severity.CRITICAL)],
            )
        ]
        document = render_html(results)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", document)
        self.assertIn("A &amp; B", document)
        self.assertNotIn("<script>alert(1)</script>", document)


class SnapshotFileTests(unittest.TestCase):
    def test_load_snapshot_round_trip(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "report.json"
            path.write_text(render_json(sample_results()), encoding="utf-8")
            data = load_snapshot(path)
        self.assertEqual(data["checks"][0]["id"], "disk_health")

    def test_invalid_schema_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "report.json"
            path.write_text('{"schema_version": 999, "checks": []}', encoding="utf-8")
            with self.assertRaises(SnapshotError):
                load_snapshot(path)


if __name__ == "__main__":
    unittest.main()
