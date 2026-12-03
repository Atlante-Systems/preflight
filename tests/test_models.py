import unittest

from preflight.models import CheckResult, Finding, SEVERITY_ORDER, Severity


class SeverityTests(unittest.TestCase):
    def test_order_is_worst_last(self):
        self.assertEqual(SEVERITY_ORDER[Severity.OK], 0)
        self.assertGreater(SEVERITY_ORDER[Severity.CRITICAL], SEVERITY_ORDER[Severity.WARNING])


class CheckResultTests(unittest.TestCase):
    def test_highest_severity_uses_worst_finding(self):
        result = CheckResult(
            "demo",
            "Demo",
            [
                Finding("fine", "All good", Severity.OK),
                Finding("bad", "Not good", Severity.CRITICAL),
            ],
        )
        self.assertEqual(result.highest_severity, Severity.CRITICAL)

    def test_error_becomes_warning(self):
        result = CheckResult("demo", "Demo", [], error="boom")
        self.assertEqual(result.highest_severity, Severity.WARNING)

    def test_empty_result_is_info(self):
        self.assertEqual(CheckResult("demo", "Demo").highest_severity, Severity.INFO)


if __name__ == "__main__":
    unittest.main()
