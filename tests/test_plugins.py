import unittest

from preflight.models import Finding, Severity
from preflight.registry import Check, load_plugin_checks


class FakeEntryPoint:
    def __init__(self, name, value=None, error=None):
        self.name = name
        self._value = value
        self._error = error

    def load(self):
        if self._error:
            raise self._error
        return self._value


def plugin_run():
    return [Finding("Plugin finding", "From a plugin", Severity.INFO)]


class PluginTests(unittest.TestCase):
    def test_entry_point_returning_a_check(self):
        plugin = Check("plugin", "Plugin", "Plugin check", plugin_run, source="plugin")
        checks, errors = load_plugin_checks([FakeEntryPoint("demo", plugin)])
        self.assertEqual([check.check_id for check in checks], ["plugin"])
        self.assertEqual(errors, [])

    def test_entry_point_returning_a_list_of_dicts(self):
        value = [
            {
                "check_id": "dict-check",
                "title": "Dict check",
                "description": "From a mapping",
                "run": plugin_run,
            }
        ]
        checks, errors = load_plugin_checks([FakeEntryPoint("demo", value)])
        self.assertEqual([check.check_id for check in checks], ["dict-check"])
        self.assertEqual(errors, [])

    def test_entry_point_returning_a_module_with_checks(self):
        class Module:
            CHECKS = [Check("mod", "Mod", "Module check", plugin_run)]

        checks, errors = load_plugin_checks([FakeEntryPoint("demo", Module)])
        self.assertEqual([check.check_id for check in checks], ["mod"])
        self.assertEqual(errors, [])

    def test_entry_point_pointing_at_a_run_function(self):
        calls = []

        def run():
            calls.append(True)
            return [Finding("Plugin finding", "From a plugin", Severity.INFO)]

        checks, errors = load_plugin_checks([FakeEntryPoint("inline", run)])
        self.assertEqual(errors, [])
        self.assertEqual([check.check_id for check in checks], ["inline"])
        self.assertEqual(calls, [])
        checks[0].run()
        self.assertEqual(calls, [True])

    def test_broken_entry_point_is_reported_not_raised(self):
        checks, errors = load_plugin_checks(
            [FakeEntryPoint("broken", error=RuntimeError("nope"))]
        )
        self.assertEqual(checks, [])
        self.assertEqual(len(errors), 1)
        self.assertIn("broken", errors[0])

    def test_bad_shape_is_reported(self):
        checks, errors = load_plugin_checks([FakeEntryPoint("odd", object())])
        self.assertEqual(checks, [])
        self.assertEqual(len(errors), 1)


if __name__ == "__main__":
    unittest.main()
