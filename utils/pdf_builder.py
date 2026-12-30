"""
Printable illustrated book builder in dual format:
  1. HTML + CSS (`libro_illustrato.html`): transparent and educational, allowing users
     to open the page in a browser and inspect the inline <img> tags replacing words.
  2. Printable PDF (`libro_illustrato.pdf`): laid out with ReportLab using inline
     `<img valign="middle"/>` tags, natural aspect ratios, cover photo, and an
     illustrated glossary ready to print.
"""

from __future__ import annotations

import base64
import html
import mimetypes
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from xml.sax.saxutils import escape as xml_escape

from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    Image as RLImage,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from utils.i18n import get_language, t, t_for_language


PLACEHOLDER_RE = re.compile(r"\{\{\s*([^{}]+?)\s*\}\}")


@dataclass
class GlossaryEntry:
    """Word and image-path pair for the illustrated picture glossary."""

    key: str
    label: str
    image_path: Path


@dataclass
class BookSection:
    """A single version of the story (e.g. Gianni's Italian tale or Wilson's English translation)."""

    section_label: str
    title: str
    annotated_text: str
    icon_map: Dict[str, Path]
    glossary: List[GlossaryEntry]
    language: str = "it"


def _proportional_size_pt(
    path: Path,
    height_pt: float,
    max_width_pt: float,
) -> Tuple[float, float]:
    """
    Compute width and height in PDF points while preserving the image's natural
    aspect ratio (so tall ladders or wide houses always remain legible).
    """
    try:
        with PILImage.open(path) as img:
            width, height = img.size
        if width <= 0 or height <= 0:
            return height_pt, height_pt
        aspect_ratio = width / height
        target_width = height_pt * aspect_ratio
        target_height = height_pt
        if target_width > max_width_pt:
            scale = max_width_pt / target_width
            target_width = max_width_pt
            target_height = target_height * scale
        return round(target_width, 1), round(target_height, 1)
    except Exception:
        return height_pt, height_pt


def _image_src_for_html(path: Path, html_dir: Path, embed_images: bool) -> str:
    """Return either a base64 data URI or a POSIX relative path for an HTML <img> tag."""
    if embed_images:
        mime_type, _ = mimetypes.guess_type(path.name)
        mime_type = mime_type or "image/png"
        encoded = base64.b64encode(path.read_bytes()).decode("ascii")
        return f"data:{mime_type};base64,{encoded}"
    return os.path.relpath(path, start=html_dir).replace("\\", "/")


def _replace_placeholders_for_html(
    paragraph: str,
    icon_map: Dict[str, Path],
    html_dir: Path,
    embed_images: bool = False,
) -> str:
    """Replace {{object}} placeholders with inline HTML <img> tags."""
    parts: List[str] = []
    pos = 0
    for match in PLACEHOLDER_RE.finditer(paragraph):
        parts.append(html.escape(paragraph[pos : match.start()]))
        key = match.group(1).strip().lower()
        path = icon_map.get(key)
        if path and path.exists():
            src = _image_src_for_html(path, html_dir, embed_images)
            alt = html.escape(key)
            parts.append(
                f'<img class="figurina" src="{src}" alt="{alt}" title="{alt}" />'
            )
        else:
            parts.append(html.escape(key))
        pos = match.end()
    parts.append(html.escape(paragraph[pos:]))
    return "".join(parts)


def _replace_placeholders_for_reportlab(
    paragraph: str,
    icon_map: Dict[str, Path],
    height_pt: float = 34.0,
    max_width_pt: float = 46.0,
) -> str:
    """Replace {{object}} placeholders with ReportLab <img valign="middle"/> tags."""
    parts: List[str] = []
    pos = 0
    for match in PLACEHOLDER_RE.finditer(paragraph):
        parts.append(xml_escape(paragraph[pos : match.start()]))
        key = match.group(1).strip().lower()
        path = icon_map.get(key)
        if path and path.exists():
            src = xml_escape(str(path.resolve()))
            width_pt, scaled_height_pt = _proportional_size_pt(path, height_pt, max_width_pt)
            parts.append(
                f'<img src="{src}" width="{width_pt}" height="{scaled_height_pt}" valign="middle"/>'
            )
        else:
            parts.append(xml_escape(key))
        pos = match.end()
    parts.append(xml_escape(paragraph[pos:]))
    return "".join(parts)


def _generate_html(
    html_path: Path,
    photo_path: Optional[Path],
    sections: List[BookSection],
    embed_images: bool = False,
) -> None:
    """Create the printable HTML page styled like a children's storybook."""
    html_dir = html_path.parent

    photo_block = ""
    if photo_path and photo_path.exists():
        photo_src = _image_src_for_html(photo_path, html_dir, embed_images)
        photo_block = f"""
        <figure class="copertina">
          <img src="{photo_src}" alt="{html.escape(t('html_photo_alt'))}" />
          <figcaption>{html.escape(t('html_photo_caption'))}</figcaption>
        </figure>
        """

    section_blocks: List[str] = []
    for section in sections:
        html_paragraphs = []
        for paragraph in [line.strip() for line in section.annotated_text.split("\n") if line.strip()]:
            content = _replace_placeholders_for_html(
                paragraph,
                section.icon_map,
                html_dir,
                embed_images=embed_images,
            )
            html_paragraphs.append(f"<p>{content}</p>")

        html_entries = []
        for entry in section.glossary:
            entry_src = _image_src_for_html(entry.image_path, html_dir, embed_images)
            html_entries.append(
                f'<div class="voce-glossario">'
                f'<img src="{entry_src}" alt="{html.escape(entry.label)}" />'
                f'<span>{html.escape(entry.label)}</span>'
                f"</div>"
            )

        glossary_title = t_for_language("picture_glossary", section.language)
        section_blocks.append(
            f"""
            <section class="pagina-libro" lang="{html.escape(section.language)}">
              <div class="etichetta">{html.escape(section.section_label)}</div>
              <h2>{html.escape(section.title)}</h2>
              <div class="testo-favola">
                {"".join(html_paragraphs)}
              </div>
              <div class="glossario">
                <h3>{html.escape(glossary_title)}</h3>
                <div class="griglia-glossario">{"".join(html_entries)}</div>
              </div>
            </section>
            """
        )

    document_language = html.escape(get_language())
    document_title = html.escape(t("pdf_title"))
    book_heading = html.escape(t("html_book_heading"))
    book_credits = html.escape(t("pdf_credit"))

    document = f"""<!DOCTYPE html>
<html lang="{document_language}">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{document_title}</title>
  <style>
    @page {{ size: A4; margin: 18mm; }}
    body {{
      font-family: Georgia, "Times New Roman", serif;
      background: #fdf8ee;
      color: #2b241d;
      margin: 0;
      padding: 24px;
      line-height: 2.0;
    }}
    .libro {{
      max-width: 820px;
      margin: 0 auto;
    }}
    header {{
      text-align: center;
      margin-bottom: 24px;
    }}
    header h1 {{
      font-size: 1.9rem;
      color: #7c2d12;
      margin: 0 0 6px 0;
    }}
    header p {{
      margin: 0;
      color: #6b5b4d;
      font-style: italic;
    }}
    .copertina {{
      background: #fffdf8;
      border: 2px solid #e7d8be;
      border-radius: 16px;
      padding: 14px;
      text-align: center;
      margin: 0 0 28px 0;
    }}
    .copertina img {{
      max-width: 100%;
      max-height: 300px;
      border-radius: 10px;
      object-fit: contain;
    }}
    .copertina figcaption {{
      margin-top: 8px;
      font-size: 0.9rem;
      color: #6b5b4d;
    }}
    .pagina-libro {{
      background: #fffdf8;
      border: 2px solid #e7d8be;
      border-radius: 16px;
      padding: 28px 32px;
      margin-bottom: 28px;
      page-break-after: always;
    }}
    .etichetta {{
      display: inline-block;
      font-family: system-ui, sans-serif;
      font-size: 0.78rem;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      color: #9a3412;
      background: #ffedd5;
      padding: 4px 10px;
      border-radius: 999px;
      margin-bottom: 10px;
    }}
    .pagina-libro h2 {{
      margin: 0 0 18px 0;
      font-size: 1.65rem;
      color: #1e293b;
    }}
    .testo-favola p {{
      font-size: 1.25rem;
      line-height: 2.9;
      margin: 0 0 18px 0;
    }}
    img.figurina {{
      height: 2.65em;
      width: auto;
      max-width: 3.6em;
      vertical-align: middle;
      margin: 0 4px;
      display: inline-block;
      object-fit: contain;
    }}
    .glossario {{
      margin-top: 24px;
      padding-top: 16px;
      border-top: 1px dashed #d6c5a9;
    }}
    .glossario h3 {{
      font-family: system-ui, sans-serif;
      font-size: 0.95rem;
      color: #6b5b4d;
      margin: 0 0 12px 0;
    }}
    .griglia-glossario {{
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
    }}
    .voce-glossario {{
      display: inline-flex;
      align-items: center;
      gap: 8px;
      background: #fdf8ee;
      border: 1px solid #e7d8be;
      border-radius: 12px;
      padding: 6px 12px;
      font-family: system-ui, sans-serif;
      font-size: 0.9rem;
    }}
    .voce-glossario img {{
      height: 40px;
      width: auto;
      max-width: 56px;
      object-fit: contain;
    }}
  </style>
</head>
<body>
  <main class="libro">
    <header>
      <h1>{book_heading}</h1>
      <p>{book_credits}</p>
    </header>
    {photo_block}
    {"".join(section_blocks)}
  </main>
</body>
</html>
"""
    html_path.write_text(document, encoding="utf-8")


def _generate_pdf(
    pdf_path: Path,
    photo_path: Optional[Path],
    sections: List[BookSection],
) -> None:
    """Create the printable A4 PDF using ReportLab with large, legible inline icons."""
    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=A4,
        leftMargin=2.0 * cm,
        rightMargin=2.0 * cm,
        topMargin=1.8 * cm,
        bottomMargin=1.8 * cm,
        title=t("pdf_title"),
        author=t("pdf_author"),
    )

    styles = getSampleStyleSheet()
    subtitle_style = ParagraphStyle(
        "Subtitle",
        parent=styles["Normal"],
        fontName="Helvetica-Oblique",
        fontSize=10,
        textColor=colors.HexColor("#6b5b4d"),
        alignment=TA_CENTER,
        spaceAfter=8,
    )
    label_style = ParagraphStyle(
        "Label",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=9,
        textColor=colors.HexColor("#9a3412"),
        alignment=TA_CENTER,
        spaceAfter=6,
    )
    title_style = ParagraphStyle(
        "StoryTitle",
        parent=styles["Heading1"],
        fontName="Times-Bold",
        fontSize=20,
        leading=24,
        textColor=colors.HexColor("#1e293b"),
        alignment=TA_CENTER,
        spaceAfter=14,
    )
    body_style = ParagraphStyle(
        "StoryBody",
        parent=styles["Normal"],
        fontName="Times-Roman",
        fontSize=14,
        leading=44,  # Generous line height to accommodate 34pt icons without overlapping
        textColor=colors.HexColor("#2b241d"),
        alignment=TA_JUSTIFY,
        spaceAfter=14,
    )
    glossary_title_style = ParagraphStyle(
        "GlossaryTitle",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=10,
        textColor=colors.HexColor("#6b5b4d"),
        spaceBefore=10,
        spaceAfter=8,
        keepWithNext=True,
    )
    glossary_entry_style = ParagraphStyle(
        "GlossaryEntry",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=10,
        leading=32,
        textColor=colors.HexColor("#334155"),
    )

    elements = []

    for idx, section in enumerate(sections):
        if idx > 0:
            elements.append(PageBreak())

        elements.append(
            Paragraph(
                t("pdf_credit"),
                subtitle_style,
            )
        )

        # Insert the original photograph as the opening cover illustration on the first page
        if idx == 0 and photo_path and photo_path.exists():
            with PILImage.open(photo_path) as pil_img:
                width, height = pil_img.size
            max_width = 11.0 * cm
            max_height = 5.4 * cm
            scale = min(max_width / width, max_height / height)
            rl_photo = RLImage(str(photo_path.resolve()), width=width * scale, height=height * scale)
            rl_photo.hAlign = "CENTER"
            elements.append(rl_photo)
            elements.append(Spacer(1, 0.4 * cm))

        elements.append(Paragraph(xml_escape(section.section_label.upper()), label_style))
        elements.append(Paragraph(xml_escape(section.title), title_style))

        for paragraph in [line.strip() for line in section.annotated_text.split("\n") if line.strip()]:
            markup = _replace_placeholders_for_reportlab(
                paragraph,
                section.icon_map,
                height_pt=34.0,
                max_width_pt=46.0,
            )
            elements.append(Paragraph(markup, body_style))

        # Compact illustrated glossary at the bottom of the page (3 columns with clear icons)
        if section.glossary:
            glossary_title = t_for_language("picture_glossary", section.language)
            elements.append(Paragraph(xml_escape(glossary_title), glossary_title_style))
            table_rows = []
            current_row = []
            for entry in section.glossary:
                src = xml_escape(str(entry.image_path.resolve()))
                width_pt, height_pt = _proportional_size_pt(entry.image_path, 28.0, 38.0)
                cell = Paragraph(
                    f'<img src="{src}" width="{width_pt}" height="{height_pt}" valign="middle"/>  '
                    f'{xml_escape(entry.label)}',
                    glossary_entry_style,
                )
                current_row.append(cell)
                if len(current_row) == 3:
                    table_rows.append(current_row)
                    current_row = []
            if current_row:
                while len(current_row) < 3:
                    current_row.append("")
                table_rows.append(current_row)

            table = Table(table_rows, colWidths=[5.6 * cm, 5.6 * cm, 5.6 * cm])
            table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#fdf8ee")),
                        ("BOX", (0, 0), (-1, -1), 0.75, colors.HexColor("#e7d8be")),
                        ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#efe5d3")),
                        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                        ("LEFTPADDING", (0, 0), (-1, -1), 8),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                        ("TOPPADDING", (0, 0), (-1, -1), 6),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ]
                )
            )
            elements.append(table)

    doc.build(elements)


def build_html_and_pdf_book(
    output_dir: Path,
    photo_path: Optional[Path],
    sections: List[BookSection],
    base_name: str = "libro_illustrato",
    embed_html_images: bool = False,
) -> Tuple[Path, Path]:
    """
    Generate both printable output files:
      - `<base_name>.html` (easy to inspect and print from a browser; standalone if `embed_html_images=True`)
      - `<base_name>.pdf`  (ready to print immediately in A4 format)
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    html_path = output_dir / f"{base_name}.html"
    pdf_path = output_dir / f"{base_name}.pdf"

    _generate_html(html_path, photo_path, sections, embed_images=embed_html_images)
    _generate_pdf(pdf_path, photo_path, sections)

    return html_path, pdf_path
