"""Integrity tests for JSON locale catalogs and cross-platform language detection."""

from __future__ import annotations

import json
from pathlib import Path
from string import Formatter
import tempfile
import unittest
from unittest import mock

from utils import i18n
from utils.pdf_builder import BookSection, build_html_and_pdf_book


def _extract_placeholders(text: str) -> set[str]:
    return {
        field
        for _, field, _, _ in Formatter().parse(text)
        if field is not None
    }


class TestJsonCatalogs(unittest.TestCase):
    def test_all_catalogs_share_same_keys_and_placeholders(self) -> None:
        locale_files = sorted(i18n.LOCALES_DIR.glob("*.json"))
        self.assertGreaterEqual(len(locale_files), 2, "Expected at least it.json and en.json")

        catalogs = {
            path.stem: json.loads(path.read_text(encoding="utf-8"))
            for path in locale_files
        }
        self.assertIn("it", catalogs)
        self.assertIn("en", catalogs)

        reference = catalogs["it"]
        for code, data in catalogs.items():
            self.assertEqual(
                set(data.keys()),
                set(reference.keys()),
                f"Mismatched keys between 'it' and '{code}'",
            )
            for key, value in data.items():
                self.assertIsInstance(value, str)
                self.assertTrue(value.strip(), f"Empty value for {code}.{key}")
                self.assertEqual(
                    _extract_placeholders(value),
                    _extract_placeholders(reference[key]),
                    f"Mismatched placeholders for '{key}' in '{code}'",
                )


class TestLanguageDetection(unittest.TestCase):
    def test_normalize_language_code(self) -> None:
        cases = {
            "it": "it",
            "IT": "it",
            "it_IT.UTF-8": "it",
            "en-US": "en",
            "en_GB@euro": "en",
            "Italian_Italy": "it",
            "English_United States": "en",
            "French_France": "fr",
            "C": None,
            "POSIX": None,
            "": None,
            None: None,
        }
        for raw_value, expected in cases.items():
            with self.subTest(raw_value=raw_value):
                self.assertEqual(i18n.normalize_language_code(raw_value), expected)

    def test_cli_precedence_over_env_and_os(self) -> None:
        env = {"APP_LANG": "it", "LC_ALL": "it_IT.UTF-8"}
        self.assertEqual(i18n.resolve_language(cli_language="EN", env=env), "en")

    def test_app_lang_precedence_over_posix(self) -> None:
        env = {"APP_LANG": "en", "LC_ALL": "it_IT.UTF-8", "LANG": "it_IT.UTF-8"}
        self.assertEqual(i18n.resolve_language(env=env), "en")

    def test_language_env_fallback_list(self) -> None:
        env = {"LANGUAGE": "fr_FR:de_DE:en_GB:it_IT"}
        self.assertEqual(i18n.resolve_language(env=env), "en")

    def test_windows_native_locale_detection(self) -> None:
        with (
            mock.patch.object(i18n, "_get_windows_native_locale", return_value="en-US"),
            mock.patch("locale.getlocale", return_value=(None, None)),
        ):
            self.assertEqual(i18n.resolve_language(env={}), "en")

    def test_windows_crt_getlocale_detection(self) -> None:
        with (
            mock.patch.object(i18n, "_get_windows_native_locale", return_value=None),
            mock.patch("locale.getlocale", return_value=("English_United States", "1252")),
        ):
            self.assertEqual(i18n.resolve_language(env={}), "en")

    def test_macos_apple_languages_detection(self) -> None:
        with (
            mock.patch.object(i18n.sys, "platform", "darwin"),
            mock.patch.object(i18n, "_get_windows_native_locale", return_value=None),
            mock.patch("locale.getlocale", return_value=(None, None)),
            mock.patch.object(i18n, "_get_macos_native_languages", return_value=["ja-JP", "en-US"]),
        ):
            self.assertEqual(i18n.resolve_language(env={"LANG": "C"}), "en")

    def test_fallback_to_default_for_unsupported_language(self) -> None:
        with (
            mock.patch.object(i18n, "_get_windows_native_locale", return_value="ja-JP"),
            mock.patch("locale.getlocale", return_value=("Japanese_Japan", "932")),
        ):
            self.assertEqual(i18n.resolve_language(env={"LANG": "fr_FR.UTF-8"}), "it")

    def test_translate_and_translate_for_language(self) -> None:
        i18n.set_language("en")
        self.assertEqual(i18n.t("picture_glossary"), "Picture Glossary")
        self.assertEqual(i18n.t_for_language("picture_glossary", "it"), "Legenda delle figurine")
        self.assertEqual(i18n.t("nonexistent_key"), "nonexistent_key")


class TestBookLocalizationOutput(unittest.TestCase):
    def test_localized_html_and_per_section_glossaries(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output_dir = Path(tmp)
            i18n.set_language("en")
            sections = [
                BookSection(
                    section_label=i18n.t("italian_version"),
                    title="Storia IT",
                    annotated_text="Un piccolo treno.",
                    icon_map={},
                    glossary=[],
                    language="it",
                ),
                BookSection(
                    section_label=i18n.t("english_version"),
                    title="Story EN",
                    annotated_text="A little train.",
                    icon_map={},
                    glossary=[],
                    language="en",
                ),
            ]
            html_path, pdf_path = build_html_and_pdf_book(
                output_dir=output_dir,
                photo_path=None,
                sections=sections,
            )
            html_content = html_path.read_text(encoding="utf-8")
            self.assertTrue(pdf_path.exists())
            self.assertIn('<html lang="en">', html_content)
            self.assertIn("<title>Gianni, Wilson and Pablo&#x27;s Illustrated Book</title>", html_content)
            self.assertIn("<h1>Little Illustrated Book</h1>", html_content)
            self.assertIn("Written by Gianni · Translated by Wilson · Illustrated by Pablo", html_content)
            self.assertIn('<section class="pagina-libro" lang="it">', html_content)
            self.assertIn("<h3>Legenda delle figurine</h3>", html_content)
            self.assertIn('<section class="pagina-libro" lang="en">', html_content)
            self.assertIn("<h3>Picture Glossary</h3>", html_content)


if __name__ == "__main__":
    unittest.main()
