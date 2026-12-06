import json
import tempfile
import unittest
from pathlib import Path

from preflight import i18n
from preflight.gui import (
    collect_results,
    export_report,
    finding_rows,
    overall_label,
    severity_totals,
    summary_line,
    write_report,
    _detail_text,
)
from preflight.models import CheckResult, Finding, Severity
from preflight.registry import Check


def fake_check(check_id="demo", findings=None, error=None):
    def run():
        if error:
            raise RuntimeError(error)
        return findings or []

    return Check(check_id, "Check title", "Check description", run)


class GuiHelperTests(unittest.TestCase):
    def tearDown(self):
        i18n.set_language("en")

    def test_collect_results_turns_failures_into_errors(self):
        results = collect_results(
            [
                fake_check("ok", [Finding("Fine", "Everything is fine", Severity.OK)]),
                fake_check("broken", error="boom"),
            ]
        )
        self.assertEqual([result.check_id for result in results], ["ok", "broken"])
        self.assertIn("RuntimeError: boom", results[1].error)
        self.assertEqual(results[1].highest_severity, Severity.WARNING)

    def test_severity_helpers_count_and_describe(self):
        results = [
            CheckResult(
                "demo",
                "Demo",
                [
                    Finding("a", "a", Severity.CRITICAL),
                    Finding("b", "b", Severity.WARNING),
                    Finding("c", "c", Severity.OK),
                ],
            )
        ]
        self.assertEqual(
            severity_totals(results),
            {"CRITICAL": 1, "WARNING": 1, "INFO": 0, "OK": 1},
        )
        self.assertEqual(overall_label(results), "NEEDS ATTENTION")
        self.assertIn("CRITICAL 1", summary_line(results))

    def test_finding_rows_are_flat_and_localised(self):
        i18n.set_language("es")
        row = finding_rows([CheckResult("demo", "Demo", [Finding("t", "d", Severity.CRITICAL)])])
        self.assertEqual(row[0][1], "CRÍTICO")

    def test_export_html_and_json(self):
        results = [CheckResult("demo", "Demo", [Finding("t", "d", Severity.OK)])]
        html = export_report(results, "html")
        payload = export_report(results, "json")
        self.assertIn("<!doctype html>", html)
        self.assertEqual(json.loads(payload)["checks"][0]["id"], "demo")

    def test_write_report_creates_parent_directories(self):
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "nested" / "report.html"
            written = write_report("hello", destination)
            self.assertEqual(written, destination)
            self.assertEqual(destination.read_text(encoding="utf-8"), "hello")

    def test_detail_text_includes_fix_and_guide(self):
        finding = Finding(
            "Title",
            "Detail",
            Severity.WARNING,
            fix="Do the thing",
            fix_url="https://example.com",
        )
        text = _detail_text(CheckResult("demo", "Demo", [finding]), finding)
        self.assertIn("Title", text)
        self.assertIn("Do the thing", text)
        self.assertIn("https://example.com", text)

    def test_detail_text_for_check_error(self):
        result = CheckResult("demo", "Demo", [], error="boom")
        self.assertIn("boom", _detail_text(result, None))


if __name__ == "__main__":
    unittest.main()
