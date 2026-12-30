"""Offline unit tests for HTML and PDF book generation (utils/pdf_builder.py)."""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from PIL import Image

from utils import i18n
from utils.pdf_builder import (
    BookSection,
    GlossaryEntry,
    _proportional_size_pt,
    _replace_placeholders_for_html,
    _replace_placeholders_for_reportlab,
    build_html_and_pdf_book,
)


class TestPdfBuilderHelpers(unittest.TestCase):
    def test_proportional_size_pt_wide_tall_and_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            wide_path = Path(tmp) / "wide.png"
            tall_path = Path(tmp) / "tall.png"
            Image.new("RGBA", (200, 100), "#ef4444").save(wide_path)
            Image.new("RGBA", (50, 200), "#3b82f6").save(tall_path)

            # Wide image (2:1) at height 34pt would be 68pt wide -> clamped to max_width 46pt
            self.assertEqual(_proportional_size_pt(wide_path, 34.0, 46.0), (46.0, 23.0))
            # Tall image (1:4) at height 34pt -> width 8.5pt, height 34.0pt
            self.assertEqual(_proportional_size_pt(tall_path, 34.0, 46.0), (8.5, 34.0))
            # Missing file -> safe square fallback
            self.assertEqual(_proportional_size_pt(Path(tmp) / "missing.png", 34.0, 46.0), (34.0, 34.0))

    def test_replace_placeholders_for_html_escaping_and_posix_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            icon_dir = base / "cache_icone"
            icon_dir.mkdir()
            icon_path = icon_dir / "icona_treno.png"
            Image.new("RGBA", (64, 64), "#ef4444").save(icon_path)

            result = _replace_placeholders_for_html(
                'A <script> & "red" {{ treno }} meets {{ missing }}!',
                icon_map={"treno": icon_path},
                html_dir=base,
            )

            self.assertIn("&lt;script&gt;", result)
            self.assertIn("&amp;", result)
            self.assertIn("&quot;red&quot;", result)
            self.assertIn('<img class="figurina" src="cache_icone/icona_treno.png" alt="treno" title="treno" />', result)
            self.assertIn("meets missing!", result)

    def test_replace_placeholders_for_reportlab_escapes_xml(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            icon_path = Path(tmp) / "cat.png"
            Image.new("RGBA", (100, 100), "#f59e0b").save(icon_path)

            result = _replace_placeholders_for_reportlab(
                "Tom & Jerry <3 {{ cat }} > {{ unknown }}",
                icon_map={"cat": icon_path},
                height_pt=34.0,
                max_width_pt=46.0,
            )

            self.assertIn("Tom &amp; Jerry &lt;3 ", result)
            self.assertIn('width="34.0" height="34.0" valign="middle"/>', result)
            self.assertIn("&gt; unknown", result)


class TestBuildHtmlAndPdfBook(unittest.TestCase):
    def test_build_book_with_cover_photo_and_multi_row_glossary(self) -> None:
        i18n.set_language("it")
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            photo_path = out_dir / "cover.png"
            Image.new("RGB", (320, 180), "#dbeafe").save(photo_path)

            icon_map = {}
            glossary = []
            # 4 entries test multi-row 3-column table padding in ReportLab
            for name in ("treno", "mela", "gatto", "stella"):
                icon = out_dir / f"{name}.png"
                Image.new("RGBA", (64, 64), "#22c55e").save(icon)
                icon_map[name] = icon
                glossary.append(GlossaryEntry(key=name, label=name, image_path=icon))

            sections = [
                BookSection(
                    section_label="Versione Italiana",
                    title="Favola & Meraviglia <test>",
                    annotated_text="Un {{treno}} con {{mela}}, {{gatto}} e {{stella}}.",
                    icon_map=icon_map,
                    glossary=glossary,
                    language="it",
                )
            ]

            html_path, pdf_path = build_html_and_pdf_book(
                output_dir=out_dir,
                photo_path=photo_path,
                sections=sections,
            )

            self.assertTrue(html_path.exists())
            self.assertTrue(pdf_path.exists())
            self.assertTrue(pdf_path.read_bytes().startswith(b"%PDF-"))

            html_content = html_path.read_text(encoding="utf-8")
            self.assertIn('<figure class="copertina">', html_content)
            self.assertIn('src="cover.png"', html_content)
            self.assertIn("Favola &amp; Meraviglia &lt;test&gt;", html_content)
            self.assertIn("<h3>Legenda delle figurine</h3>", html_content)


if __name__ == "__main__":
    unittest.main()
