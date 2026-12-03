import unittest

from preflight.models import CheckResult, Finding, Severity
from preflight.report import render_markdown, render_text


def sample_results():
    return [
        CheckResult(
            "os_support",
            "Operating system support",
            [Finding("Windows 10 is no longer supported", "Ended 2025-10-14", Severity.CRITICAL,
                     fix="Upgrade.", fix_url="https://example.com/guide")],
        ),
        CheckResult(
            "disk_health",
            "Disk health",
            [Finding("Healthy free space on C:\\", "50 GB free", Severity.OK)],
        ),
    ]


class MarkdownReportTests(unittest.TestCase):
    def test_contains_headings_summary_and_findings(self):
        report = render_markdown(sample_results())
        self.assertIn("# Preflight report", report)
        self.assertIn("## Summary", report)
        self.assertIn("## Checks", report)
        self.assertIn("NEEDS ATTENTION", report)
        self.assertIn("CRITICAL - Windows 10 is no longer supported", report)
        self.assertIn("https://example.com/guide", report)

    def test_escapes_pipes(self):
        result = [CheckResult("x", "Check | name", [Finding("title | here", "detail | here", Severity.INFO)])]
        report = render_markdown(result)
        self.assertIn("Check \\| name", report)
        self.assertIn("title \\| here", report)


class TextReportTests(unittest.TestCase):
    def test_plain_text_has_no_markdown_table(self):
        report = render_text(sample_results())
        self.assertIn("PREFLIGHT REPORT", report)
        self.assertIn("CRITICAL: Windows 10 is no longer supported", report)
        self.assertNotIn("|---|", report)


if __name__ == "__main__":
    unittest.main()
