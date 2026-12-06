import contextlib
import io
import json
import unittest

from preflight import i18n
from preflight.cli import main


class SpanishCliTests(unittest.TestCase):
    def tearDown(self):
        i18n.set_language("en")

    def test_list_shows_spanish_titles(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(main(["--language", "es", "list"]), 0)
        text = out.getvalue()
        self.assertIn("comprobaciones disponibles", text)
        self.assertIn("Estado del disco", text)

    def test_check_text_report_is_spanish(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = main(["--language", "es", "check", "--only", "os_support", "--format", "txt"])
        self.assertEqual(code, 0)
        text = out.getvalue()
        self.assertIn("INFORME DE PREFLIGHT", text)
        self.assertIn("Compatibilidad del sistema operativo", text)
        self.assertNotIn("PREFLIGHT REPORT", text)

    def test_json_report_stores_spanish_overall_text(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(
                main(["--language", "es", "check", "--only", "os_support", "--format", "json"]),
                0,
            )
        snapshot = json.loads(out.getvalue())
        self.assertIn(snapshot["overall_text"], {"SE VE BIEN", "NECESITA ATENCIÓN"})

    def test_language_can_follow_the_command(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(
                main(["check", "--language", "es", "--only", "os_support", "--format", "txt"]),
                0,
            )
        self.assertIn("INFORME DE PREFLIGHT", out.getvalue())

    def test_unsupported_language_exits_with_usage_error(self):
        err = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            self.assertEqual(main(["--language", "fr", "list"]), 2)
        self.assertIn("unsupported language", err.getvalue())


if __name__ == "__main__":
    unittest.main()
