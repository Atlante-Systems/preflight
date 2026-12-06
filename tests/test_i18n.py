import os
import re
import unittest
from pathlib import Path
from unittest.mock import patch

from preflight import i18n
from preflight.i18n import CATALOGS, LanguageError, placeholder_names
from preflight.registry import CHECKS

PACKAGE_ROOT = Path(__file__).resolve().parents[1] / "preflight"
KEY_PATTERN = re.compile(r"(?:i18n\.)?\bt\(\s*[\"']([^\"']+)[\"']")
DYNAMIC_PREFIXES = ("severity.", "diff.kind.", "redact.")


class CatalogTests(unittest.TestCase):
    def test_catalogs_have_the_same_keys(self):
        english = set(CATALOGS["en"])
        spanish = set(CATALOGS["es"])
        self.assertEqual(english - spanish, set())
        self.assertEqual(spanish - english, set())

    def test_placeholders_match_between_languages(self):
        english = CATALOGS["en"]
        spanish = CATALOGS["es"]
        mismatches = [
            key
            for key in english
            if placeholder_names(english[key]) != placeholder_names(spanish[key])
        ]
        self.assertEqual(mismatches, [])

    def test_every_static_lookup_has_an_english_key(self):
        missing: list[str] = []
        for path in PACKAGE_ROOT.rglob("*.py"):
            if path.name == "i18n.py":
                continue
            text = path.read_text(encoding="utf-8")
            for key in KEY_PATTERN.findall(text):
                if key.startswith(DYNAMIC_PREFIXES):
                    continue
                if key not in CATALOGS["en"]:
                    missing.append(f"{path.name}: {key}")
        self.assertEqual(missing, [])


class TranslationTests(unittest.TestCase):
    def tearDown(self):
        i18n.set_language("en")

    def test_english_is_the_default(self):
        self.assertEqual(i18n.get_language(), "en")
        self.assertEqual(i18n.t("report.title"), "Preflight report")
        self.assertEqual(i18n.severity_label("CRITICAL"), "CRITICAL")

    def test_spanish_translates_chrome_and_severities(self):
        i18n.set_language("es")
        self.assertEqual(i18n.t("report.title"), "Informe de Preflight")
        self.assertEqual(i18n.severity_label("CRITICAL"), "CRÍTICO")
        self.assertEqual(i18n.t("overall.needs_attention"), "NECESITA ATENCIÓN")

    def test_placeholders_are_filled(self):
        i18n.set_language("es")
        self.assertEqual(
            i18n.t("os.windows.10_title"),
            "Windows 10 ya no tiene soporte",
        )
        self.assertIn("10", i18n.t("update.windows.pending_title", count=10))

    def test_unknown_key_falls_back_to_the_key(self):
        self.assertEqual(i18n.t("not.a.real.key"), "not.a.real.key")

    def test_unknown_language_is_rejected(self):
        with self.assertRaises(LanguageError):
            i18n.set_language("fr")

    def test_language_codes_are_normalised(self):
        self.assertEqual(i18n.set_language("es-MX"), "es")
        self.assertEqual(i18n.set_language("EN_us"), "en")

    def test_preflight_lang_environment_variable_wins(self):
        with patch.dict(os.environ, {"PREFLIGHT_LANG": "es"}):
            self.assertEqual(i18n.system_language(), "es")

    def test_every_check_title_and_description_is_translated(self):
        i18n.set_language("en")
        english = [(check.title, check.description) for check in CHECKS]
        i18n.set_language("es")
        spanish = [(check.title, check.description) for check in CHECKS]
        for (en_title, en_description), (es_title, es_description) in zip(english, spanish):
            self.assertNotEqual(en_title, es_title)
            self.assertNotEqual(en_description, es_description)


if __name__ == "__main__":
    unittest.main()
