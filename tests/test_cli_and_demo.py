"""Offline unit and end-to-end tests for CLI parsing (main.py) and offline demo (demo.py)."""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest
from unittest import mock

from PIL import Image

from agents import base as agents_base
import demo
import main as main_cli
from utils import i18n


class TestCliParsing(unittest.TestCase):
    def test_configure_language_from_cli_handles_flags_and_unknown_args(self) -> None:
        with mock.patch.object(i18n, "load_dotenv"):
            self.assertEqual(
                i18n.configure_language_from_cli(["photo.jpg", "--lang", "en", "--veloce"]),
                "en",
            )
            self.assertEqual(i18n.get_language(), "en")

            self.assertEqual(
                i18n.configure_language_from_cli(["--lang=IT", "--unknown-flag"]),
                "it",
            )
            self.assertEqual(i18n.get_language(), "it")

    def test_main_parse_arguments_defaults_and_overrides(self) -> None:
        with (
            mock.patch.object(i18n, "load_dotenv"),
            mock.patch("sys.argv", ["main.py", "sample.jpg"]),
        ):
            args = main_cli.parse_arguments()
            self.assertEqual(args.photo, "sample.jpg")
            self.assertEqual(args.images, "icone")
            self.assertEqual(args.book_language, "bilingue")
            self.assertEqual(args.output, "output")
            self.assertFalse(args.fast)
            self.assertIsNone(args.lang)

        with (
            mock.patch.object(i18n, "load_dotenv"),
            mock.patch(
                "sys.argv",
                [
                    "main.py",
                    "pic.png",
                    "--immagini",
                    "ai",
                    "--lingua-libro",
                    "en",
                    "--output",
                    "custom_out",
                    "--veloce",
                    "--lang",
                    "EN",
                ],
            ),
        ):
            args = main_cli.parse_arguments()
            self.assertEqual(args.photo, "pic.png")
            self.assertEqual(args.images, "ai")
            self.assertEqual(args.book_language, "en")
            self.assertEqual(args.output, "custom_out")
            self.assertTrue(args.fast)
            self.assertEqual(args.lang, "en")
            self.assertEqual(i18n.get_language(), "en")


class TestOfflineDemo(unittest.TestCase):
    def test_create_sample_photo_dimensions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            photo = demo.create_sample_photo(Path(tmp) / "nested" / "sample.png")
            self.assertTrue(photo.exists())
            with Image.open(photo) as img:
                self.assertEqual(img.size, (640, 360))
                self.assertEqual(img.format, "PNG")

    def test_demo_main_end_to_end_italian_and_english(self) -> None:
        for lang, expected_heading in (("it", "Piccolo Libro Illustrato"), ("en", "Little Illustrated Book")):
            with self.subTest(lang=lang):
                with tempfile.TemporaryDirectory() as tmp:
                    out_dir = Path(tmp)
                    with (
                        mock.patch.object(i18n, "load_dotenv"),
                        mock.patch.object(agents_base.console, "print"),
                        mock.patch("sys.argv", ["demo.py", "--veloce", "--lang", lang, "--output", str(out_dir)]),
                    ):
                        exit_code = demo.main()

                    self.assertEqual(exit_code, 0)
                    html_file = out_dir / "libro_illustrato.html"
                    pdf_file = out_dir / "libro_illustrato.pdf"
                    photo_file = out_dir / "foto_esempio.png"
                    cache_dir = out_dir / "cache_icone"

                    self.assertTrue(html_file.exists())
                    self.assertTrue(pdf_file.exists())
                    self.assertTrue(photo_file.exists())
                    self.assertTrue(cache_dir.is_dir())
                    self.assertTrue(pdf_file.read_bytes().startswith(b"%PDF-"))

                    html_content = html_file.read_text(encoding="utf-8")
                    self.assertIn(f'<html lang="{lang}">', html_content)
                    self.assertIn(f"<h1>{expected_heading}</h1>", html_content)
                    self.assertIn("<h3>Legenda delle figurine</h3>", html_content)
                    self.assertIn("<h3>Picture Glossary</h3>", html_content)


if __name__ == "__main__":
    unittest.main()
