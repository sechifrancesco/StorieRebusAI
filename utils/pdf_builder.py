"""
Costruttore del libro illustrato stampabile in doppio formato:
  1. HTML + CSS (`libro_illustrato.html`): trasparente e didattico, permette di
     aprire la pagina nel browser e vedere i tag <img> inseriti al posto delle parole.
  2. PDF stampabile (`libro_illustrato.pdf`): impaginato con ReportLab usando
     `<img valign="middle"/>` in linea con il testo, proporzioni naturali,
     foto di copertina e glossario illustrato finale, pronto per la stampa!
"""

from __future__ import annotations

import html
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


SEGNAPOSTO_RE = re.compile(r"\{\{\s*([^{}]+?)\s*\}\}")


@dataclass
class VoceGlossario:
    """Coppia (parola, percorso immagine) per il piccolo glossario illustrato."""

    chiave: str
    etichetta: str
    percorso_immagine: Path


@dataclass
class SezioneLibro:
    """Una versione della storia (es. Italiana di Gianni o Inglese di Wilson)."""

    etichetta_sezione: str
    titolo: str
    testo_con_segnaposto: str
    mappa_icone: Dict[str, Path]
    glossario: List[VoceGlossario]


def _dimensioni_proporzionali_pt(
    percorso: Path,
    altezza_pt: float,
    larghezza_max_pt: float,
) -> Tuple[float, float]:
    """
    Calcola larghezza e altezza in punti PDF rispettando le proporzioni reali
    dell'immagine (così una scala verticale o una casa larga restano sempre leggibili).
    """
    try:
        with PILImage.open(percorso) as img:
            w, h = img.size
        if w <= 0 or h <= 0:
            return altezza_pt, altezza_pt
        rapporto = w / h
        largh = altezza_pt * rapporto
        alt = altezza_pt
        if largh > larghezza_max_pt:
            scala = larghezza_max_pt / largh
            largh = larghezza_max_pt
            alt = alt * scala
        return round(largh, 1), round(alt, 1)
    except Exception:
        return altezza_pt, altezza_pt


def _sostituisci_per_html(
    paragrafo: str,
    mappa_icone: Dict[str, Path],
    cartella_html: Path,
) -> str:
    """Trasforma i segnaposto {{oggetto}} in tag <img> HTML allineati col testo."""
    parti: List[str] = []
    pos = 0
    for match in SEGNAPOSTO_RE.finditer(paragrafo):
        parti.append(html.escape(paragrafo[pos : match.start()]))
        chiave = match.group(1).strip().lower()
        percorso = mappa_icone.get(chiave)
        if percorso and percorso.exists():
            rel = os.path.relpath(percorso, start=cartella_html).replace("\\", "/")
            alt = html.escape(chiave)
            parti.append(
                f'<img class="figurina" src="{rel}" alt="{alt}" title="{alt}" />'
            )
        else:
            parti.append(html.escape(chiave))
        pos = match.end()
    parti.append(html.escape(paragrafo[pos:]))
    return "".join(parti)


def _sostituisci_per_reportlab(
    paragrafo: str,
    mappa_icone: Dict[str, Path],
    altezza_pt: float = 34.0,
    larghezza_max_pt: float = 46.0,
) -> str:
    """Trasforma i segnaposto {{oggetto}} in tag <img valign="middle"/> per ReportLab."""
    parti: List[str] = []
    pos = 0
    for match in SEGNAPOSTO_RE.finditer(paragrafo):
        parti.append(xml_escape(paragrafo[pos : match.start()]))
        chiave = match.group(1).strip().lower()
        percorso = mappa_icone.get(chiave)
        if percorso and percorso.exists():
            src = xml_escape(str(percorso.resolve()))
            w_pt, h_pt = _dimensioni_proporzionali_pt(percorso, altezza_pt, larghezza_max_pt)
            parti.append(
                f'<img src="{src}" width="{w_pt}" height="{h_pt}" valign="middle"/>'
            )
        else:
            parti.append(xml_escape(chiave))
        pos = match.end()
    parti.append(xml_escape(paragrafo[pos:]))
    return "".join(parti)


def _genera_html(
    percorso_html: Path,
    percorso_foto: Optional[Path],
    sezioni: List[SezioneLibro],
) -> None:
    """Crea la pagina HTML stampabile con stile da libro per bambini."""
    cartella_html = percorso_html.parent

    blocco_foto = ""
    if percorso_foto and percorso_foto.exists():
        rel_foto = os.path.relpath(percorso_foto, start=cartella_html).replace("\\", "/")
        blocco_foto = f"""
        <figure class="copertina">
          <img src="{rel_foto}" alt="Fotografia di partenza" />
          <figcaption>La fotografia che ha ispirato la favola di Gianni</figcaption>
        </figure>
        """

    blocchi_sezioni: List[str] = []
    for sezione in sezioni:
        paragrafi_html = []
        for p in [r.strip() for r in sezione.testo_con_segnaposto.split("\n") if r.strip()]:
            contenuto = _sostituisci_per_html(p, sezione.mappa_icone, cartella_html)
            paragrafi_html.append(f"<p>{contenuto}</p>")

        voci_html = []
        for voce in sezione.glossario:
            rel = os.path.relpath(voce.percorso_immagine, start=cartella_html).replace("\\", "/")
            voci_html.append(
                f'<div class="voce-glossario">'
                f'<img src="{rel}" alt="{html.escape(voce.etichetta)}" />'
                f'<span>{html.escape(voce.etichetta)}</span>'
                f"</div>"
            )

        titolo_legenda = (
            "Picture Glossary"
            if sezione.etichetta_sezione.lower().startswith("english")
            else "Legenda delle figurine"
        )
        blocchi_sezioni.append(
            f"""
            <section class="pagina-libro">
              <div class="etichetta">{html.escape(sezione.etichetta_sezione)}</div>
              <h2>{html.escape(sezione.titolo)}</h2>
              <div class="testo-favola">
                {"".join(paragrafi_html)}
              </div>
              <div class="glossario">
                <h3>{titolo_legenda}</h3>
                <div class="griglia-glossario">{"".join(voci_html)}</div>
              </div>
            </section>
            """
        )

    documento = f"""<!DOCTYPE html>
<html lang="it">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Il Libro Illustrato di Gianni, Wilson e Pablo</title>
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
      <h1>Piccolo Libro Illustrato</h1>
      <p>Scritto da Gianni · Tradotto da Wilson · Illustrato da Pablo</p>
    </header>
    {blocco_foto}
    {"".join(blocchi_sezioni)}
  </main>
</body>
</html>
"""
    percorso_html.write_text(documento, encoding="utf-8")


def _genera_pdf(
    percorso_pdf: Path,
    percorso_foto: Optional[Path],
    sezioni: List[SezioneLibro],
) -> None:
    """Crea il PDF stampabile (formato A4) con ReportLab e figurine grandi e leggibili."""
    doc = SimpleDocTemplate(
        str(percorso_pdf),
        pagesize=A4,
        leftMargin=2.0 * cm,
        rightMargin=2.0 * cm,
        topMargin=1.8 * cm,
        bottomMargin=1.8 * cm,
        title="Il Libro Illustrato di Gianni, Wilson e Pablo",
        author="Agenti Gemini (Gianni, Wilson, Pablo)",
    )

    stili = getSampleStyleSheet()
    stile_sottotitolo = ParagraphStyle(
        "Sottotitolo",
        parent=stili["Normal"],
        fontName="Helvetica-Oblique",
        fontSize=10,
        textColor=colors.HexColor("#6b5b4d"),
        alignment=TA_CENTER,
        spaceAfter=8,
    )
    stile_etichetta = ParagraphStyle(
        "Etichetta",
        parent=stili["Normal"],
        fontName="Helvetica-Bold",
        fontSize=9,
        textColor=colors.HexColor("#9a3412"),
        alignment=TA_CENTER,
        spaceAfter=6,
    )
    stile_titolo = ParagraphStyle(
        "TitoloFavola",
        parent=stili["Heading1"],
        fontName="Times-Bold",
        fontSize=20,
        leading=24,
        textColor=colors.HexColor("#1e293b"),
        alignment=TA_CENTER,
        spaceAfter=14,
    )
    stile_testo = ParagraphStyle(
        "TestoFavola",
        parent=stili["Normal"],
        fontName="Times-Roman",
        fontSize=14,
        leading=44,  # Interlinea ampia per ospitare figurine grandi da 34pt senza sovrapposizioni
        textColor=colors.HexColor("#2b241d"),
        alignment=TA_JUSTIFY,
        spaceAfter=14,
    )
    stile_glossario_titolo = ParagraphStyle(
        "GlossarioTitolo",
        parent=stili["Normal"],
        fontName="Helvetica-Bold",
        fontSize=10,
        textColor=colors.HexColor("#6b5b4d"),
        spaceBefore=10,
        spaceAfter=8,
        keepWithNext=True,
    )
    stile_glossario_voce = ParagraphStyle(
        "GlossarioVoce",
        parent=stili["Normal"],
        fontName="Helvetica",
        fontSize=10,
        leading=32,
        textColor=colors.HexColor("#334155"),
    )

    elementi = []

    for idx, sezione in enumerate(sezioni):
        if idx > 0:
            elementi.append(PageBreak())

        elementi.append(
            Paragraph(
                "Scritto da Gianni · Tradotto da Wilson · Illustrato da Pablo",
                stile_sottotitolo,
            )
        )

        # Inseriamo la foto originale come illustrazione di apertura nella prima pagina
        if idx == 0 and percorso_foto and percorso_foto.exists():
            with PILImage.open(percorso_foto) as img_pil:
                w, h = img_pil.size
            max_w = 11.0 * cm
            max_h = 5.4 * cm
            scala = min(max_w / w, max_h / h)
            foto_rl = RLImage(str(percorso_foto.resolve()), width=w * scala, height=h * scala)
            foto_rl.hAlign = "CENTER"
            elementi.append(foto_rl)
            elementi.append(Spacer(1, 0.4 * cm))

        elementi.append(Paragraph(xml_escape(sezione.etichetta_sezione.upper()), stile_etichetta))
        elementi.append(Paragraph(xml_escape(sezione.titolo), stile_titolo))

        for paragrafo in [r.strip() for r in sezione.testo_con_segnaposto.split("\n") if r.strip()]:
            markup = _sostituisci_per_reportlab(
                paragrafo,
                sezione.mappa_icone,
                altezza_pt=34.0,
                larghezza_max_pt=46.0,
            )
            elementi.append(Paragraph(markup, stile_testo))

        # Piccolo glossario illustrato in fondo alla pagina (3 colonne con figurine ben leggibili)
        if sezione.glossario:
            titolo_legenda = (
                "Picture Glossary"
                if sezione.etichetta_sezione.lower().startswith("english")
                else "Legenda delle figurine"
            )
            elementi.append(Paragraph(titolo_legenda, stile_glossario_titolo))
            righe_tabella = []
            riga_corrente = []
            for voce in sezione.glossario:
                src = xml_escape(str(voce.percorso_immagine.resolve()))
                w_pt, h_pt = _dimensioni_proporzionali_pt(voce.percorso_immagine, 28.0, 38.0)
                cella = Paragraph(
                    f'<img src="{src}" width="{w_pt}" height="{h_pt}" valign="middle"/>  '
                    f'{xml_escape(voce.etichetta)}',
                    stile_glossario_voce,
                )
                riga_corrente.append(cella)
                if len(riga_corrente) == 3:
                    righe_tabella.append(riga_corrente)
                    riga_corrente = []
            if riga_corrente:
                while len(riga_corrente) < 3:
                    riga_corrente.append("")
                righe_tabella.append(riga_corrente)

            tabella = Table(righe_tabella, colWidths=[5.6 * cm, 5.6 * cm, 5.6 * cm])
            tabella.setStyle(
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
            elementi.append(tabella)

    doc.build(elementi)


def costruisci_libro_html_e_pdf(
    cartella_output: Path,
    percorso_foto: Optional[Path],
    sezioni: List[SezioneLibro],
    nome_base: str = "libro_illustrato",
) -> Tuple[Path, Path]:
    """
    Genera entrambi i file stampabili:
      - `<nome_base>.html` (facile da ispezionare e stampare dal browser)
      - `<nome_base>.pdf`  (pronto da stampare subito in formato A4)
    """
    cartella_output = Path(cartella_output)
    cartella_output.mkdir(parents=True, exist_ok=True)

    percorso_html = cartella_output / f"{nome_base}.html"
    percorso_pdf = cartella_output / f"{nome_base}.pdf"

    _genera_html(percorso_html, percorso_foto, sezioni)
    _genera_pdf(percorso_pdf, percorso_foto, sezioni)

    return percorso_html, percorso_pdf
