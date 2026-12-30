"""
Dimostrazione offline dei tre agenti (`demo.py`).

Questo file è separato da `main.py` per mantenere il codice reale pulito e leggibile.
Permette di provare il flusso narrativo a video e la generazione del libro illustrato
HTML + PDF anche senza chiave API o connessione internet.

Uso:
  python demo.py
  python demo.py --veloce
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PIL import Image, ImageDraw
from rich.panel import Panel

from agents import AgenteGianni, AgentePablo, AgenteWilson, console
from agents.gianni import Storia
from agents.pablo import OggettoEstratto, TestoAnnotato
from utils.i18n import imposta_lingua, t


STORIA_DEMO_IT = Storia(
    titolo="Il treno che aveva dimenticato il cappello",
    testo=(
        "Un mattino di primavera, un piccolo treno rosso si accorse di aver perso il suo "
        "cappello vicino a una grande casa gialla. Chiese subito aiuto a un gatto curioso "
        "che dormiva sopra una sedia di legno davanti al giardino.\n\n"
        "Il gatto aprì un occhio, prese una chiave dorata e una mela croccante, e saltò "
        "su una bicicletta azzurra. Lungo la strada incontrò un ombrello volante e una "
        "nuvola chiacchierona che aveva visto tutto dall'alto.\n\n"
        "Alla fine il cappello era appeso proprio a una stella distratta vicino alla luna. "
        "Con un fischio allegro, il treno lo rimise in testa e offrì a tutti un bel libro "
        "di favole per festeggiare."
    ),
    lingua="it",
)

STORIA_DEMO_EN = Storia(
    titolo="The Train That Forgot Its Hat",
    testo=(
        "One spring morning, a little red train realized it had lost its hat near a big "
        "yellow house. It immediately asked for help from a curious cat sleeping on a "
        "wooden chair in front of the garden.\n\n"
        "The cat opened one eye, picked up a golden key and a crunchy apple, and hopped "
        "onto a light blue bicycle. Along the road it met a flying umbrella and a chatty "
        "cloud that had seen everything from above.\n\n"
        "In the end, the hat was hanging right on a distracted star next to the moon. "
        "With a cheerful whistle, the train put it back on its head and offered everyone "
        "a lovely book of fairy tales to celebrate."
    ),
    lingua="en",
)

ANNOTAZIONE_DEMO_IT = TestoAnnotato(
    testo_con_segnaposto=(
        "Un mattino di primavera, un piccolo {{treno}} rosso si accorse di aver perso il suo "
        "{{cappello}} vicino a una grande {{casa}} gialla. Chiese subito aiuto a un {{gatto}} curioso "
        "che dormiva sopra una {{sedia}} di legno davanti al giardino.\n\n"
        "Il {{gatto}} aprì un occhio, prese una {{chiave}} dorata e una {{mela}} croccante, e saltò "
        "su una {{bicicletta}} azzurra. Lungo la strada incontrò un {{ombrello}} volante e una "
        "{{nuvola}} chiacchierona che aveva visto tutto dall'alto.\n\n"
        "Alla fine il {{cappello}} era appeso proprio a una {{stella}} distratta vicino alla {{luna}}. "
        "Con un fischio allegro, il {{treno}} lo rimise in testa e offrì a tutti un bel {{libro}} "
        "di favole per festeggiare."
    ),
    oggetti=[
        OggettoEstratto(chiave="treno", etichetta="treno", descrizione_visiva="a cute little red toy train", emoji="🚂"),
        OggettoEstratto(chiave="cappello", etichetta="cappello", descrizione_visiva="a whimsical purple magician hat", emoji="🎩"),
        OggettoEstratto(chiave="casa", etichetta="casa", descrizione_visiva="a cozy yellow house with red roof", emoji="🏠"),
        OggettoEstratto(chiave="gatto", etichetta="gatto", descrizione_visiva="a friendly orange cat face", emoji="🐱"),
        OggettoEstratto(chiave="sedia", etichetta="sedia", descrizione_visiva="a small wooden chair", emoji="🪑"),
        OggettoEstratto(chiave="chiave", etichetta="chiave", descrizione_visiva="a shiny golden key", emoji="🔑"),
        OggettoEstratto(chiave="mela", etichetta="mela", descrizione_visiva="a bright red apple with green leaf", emoji="🍎"),
        OggettoEstratto(chiave="bicicletta", etichetta="bicicletta", descrizione_visiva="a light blue bicycle", emoji="🚲"),
        OggettoEstratto(chiave="ombrello", etichetta="ombrello", descrizione_visiva="a colorful open umbrella", emoji="☂️"),
        OggettoEstratto(chiave="nuvola", etichetta="nuvola", descrizione_visiva="a fluffy smiling blue cloud", emoji="☁️"),
        OggettoEstratto(chiave="stella", etichetta="stella", descrizione_visiva="a bright golden five-pointed star", emoji="⭐"),
        OggettoEstratto(chiave="luna", etichetta="luna", descrizione_visiva="a cheerful yellow crescent moon", emoji="🌙"),
        OggettoEstratto(chiave="libro", etichetta="libro", descrizione_visiva="an open fairy tale storybook", emoji="📖"),
    ],
)

ANNOTAZIONE_DEMO_EN = TestoAnnotato(
    testo_con_segnaposto=(
        "One spring morning, a little red {{train}} realized it had lost its {{hat}} near a big "
        "yellow {{house}}. It immediately asked for help from a curious {{cat}} sleeping on a "
        "wooden {{chair}} in front of the garden.\n\n"
        "The {{cat}} opened one eye, picked up a golden {{key}} and a crunchy {{apple}}, and hopped "
        "onto a light blue {{bicycle}}. Along the road it met a flying {{umbrella}} and a chatty "
        "{{cloud}} that had seen everything from above.\n\n"
        "In the end, the {{hat}} was hanging right on a distracted {{star}} next to the {{moon}}. "
        "With a cheerful whistle, the {{train}} put it back on its head and offered everyone "
        "a lovely {{book}} of fairy tales to celebrate."
    ),
    oggetti=[
        OggettoEstratto(chiave="train", etichetta="train", descrizione_visiva="a cute little red toy train", emoji="🚂"),
        OggettoEstratto(chiave="hat", etichetta="hat", descrizione_visiva="a whimsical purple magician hat", emoji="🎩"),
        OggettoEstratto(chiave="house", etichetta="house", descrizione_visiva="a cozy yellow house with red roof", emoji="🏠"),
        OggettoEstratto(chiave="cat", etichetta="cat", descrizione_visiva="a friendly orange cat face", emoji="🐱"),
        OggettoEstratto(chiave="chair", etichetta="chair", descrizione_visiva="a small wooden chair", emoji="🪑"),
        OggettoEstratto(chiave="key", etichetta="key", descrizione_visiva="a shiny golden key", emoji="🔑"),
        OggettoEstratto(chiave="apple", etichetta="apple", descrizione_visiva="a bright red apple with green leaf", emoji="🍎"),
        OggettoEstratto(chiave="bicycle", etichetta="bicycle", descrizione_visiva="a light blue bicycle", emoji="🚲"),
        OggettoEstratto(chiave="umbrella", etichetta="umbrella", descrizione_visiva="a colorful open umbrella", emoji="☂️"),
        OggettoEstratto(chiave="cloud", etichetta="cloud", descrizione_visiva="a fluffy smiling blue cloud", emoji="☁️"),
        OggettoEstratto(chiave="star", etichetta="star", descrizione_visiva="a bright golden five-pointed star", emoji="⭐"),
        OggettoEstratto(chiave="moon", etichetta="moon", descrizione_visiva="a cheerful yellow crescent moon", emoji="🌙"),
        OggettoEstratto(chiave="book", etichetta="book", descrizione_visiva="an open fairy tale storybook", emoji="📖"),
    ],
)


class AgenteGianniDemo(AgenteGianni):
    """Versione offline di Gianni che usa una favola di esempio."""

    def scrivi_storia(self, percorso_foto: str | Path, max_parole: int = 200) -> Storia:
        foto_path = Path(percorso_foto)
        self.annuncia_inizio(t("gianni_mission", max=max_parole))
        self.racconta(t("gianni_observing", name=foto_path.name))
        self.racconta(t("demo_gianni_imagining"))
        self.racconta(
            t("gianni_finished", title=STORIA_DEMO_IT.titolo, count=STORIA_DEMO_IT.conteggio_parole)
        )
        self.annuncia_risultato(
            t("gianni_result", count=STORIA_DEMO_IT.conteggio_parole),
            f"[bold]{STORIA_DEMO_IT.titolo}[/bold]\n\n{STORIA_DEMO_IT.testo}",
        )
        return STORIA_DEMO_IT


class AgenteWilsonDemo(AgenteWilson):
    """Versione offline di Wilson che usa la traduzione di esempio."""

    def traduci_in_inglese(self, storia_it: Storia) -> Storia:
        self.annuncia_inizio(t("wilson_mission"))
        self.racconta(t("wilson_received", title=storia_it.titolo))
        self.racconta(t("demo_wilson_bridge"))
        self.racconta(
            t("wilson_finished", title=STORIA_DEMO_EN.titolo)
        )
        self.annuncia_risultato(
            t("wilson_result", count=STORIA_DEMO_EN.conteggio_parole),
            f"[bold]{STORIA_DEMO_EN.titolo}[/bold]\n\n{STORIA_DEMO_EN.testo}",
        )
        return STORIA_DEMO_EN


class AgentePabloDemo(AgentePablo):
    """Versione offline di Pablo che usa le annotazioni precompilate."""

    def _analizza_oggetti(self, storia: Storia) -> TestoAnnotato:
        etichetta_lingua = t("italian") if storia.lingua == "it" else t("english")
        self.racconta(
            t("pablo_searching", lang=etichetta_lingua)
        )
        return ANNOTAZIONE_DEMO_IT if storia.lingua == "it" else ANNOTAZIONE_DEMO_EN


def crea_foto_esempio(destinazione: Path) -> Path:
    """Crea una semplice cartolina illustrata locale per la demo offline."""
    destinazione.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", (640, 360), "#dbeafe")
    d = ImageDraw.Draw(img)

    d.rectangle((0, 240, 640, 360), fill="#86efac")
    d.ellipse((500, 36, 588, 124), fill="#fde047", outline="#eab308", width=4)
    d.ellipse((90, 50, 165, 105), fill="#ffffff")
    d.ellipse((135, 36, 215, 100), fill="#ffffff")
    d.ellipse((185, 55, 250, 105), fill="#ffffff")
    d.rectangle((80, 155, 200, 255), fill="#fef08a", outline="#a16207", width=4)
    d.polygon([(65, 160), (140, 95), (215, 160)], fill="#ef4444", outline="#991b1b")
    d.rectangle((124, 200, 156, 255), fill="#92400e")
    d.rounded_rectangle((310, 185, 490, 245), radius=12, fill="#ef4444", outline="#7f1d1d", width=4)
    d.rounded_rectangle((415, 145, 480, 188), radius=8, fill="#f87171", outline="#7f1d1d", width=4)
    d.rectangle((332, 150, 356, 185), fill="#334155")
    for x in (345, 405, 460):
        d.ellipse((x - 18, 228, x + 18, 264), fill="#1e293b", outline="#0f172a", width=3)

    img.save(destinazione, format="PNG")
    return destinazione


def main() -> int:
    lingua_preliminare = "it"
    for indice, argomento in enumerate(sys.argv[1:]):
        if argomento == "--lang" and indice + 2 < len(sys.argv):
            lingua_preliminare = sys.argv[indice + 2]
        elif argomento.startswith("--lang="):
            lingua_preliminare = argomento.split("=", 1)[1]
    imposta_lingua(lingua_preliminare)

    parser = argparse.ArgumentParser(description=t("demo_description"))
    parser.add_argument(
        "--output",
        default="output_demo",
        help=t("demo_output_help"),
    )
    parser.add_argument(
        "--veloce",
        action="store_true",
        help=t("veloce_help"),
    )
    parser.add_argument(
        "--lang",
        choices=["it", "en"],
        default="it",
        help=t("lang_help"),
    )
    args = parser.parse_args()
    imposta_lingua(args.lang)

    cartella_output = Path(args.output)
    pausa = 0.0 if args.veloce else 0.45

    console.print(
        Panel(
            f"[bold yellow]{t('demo_title')}[/bold yellow]\n"
            f"{t('demo_subtitle')}",
            border_style="yellow",
            expand=False,
        )
    )

    percorso_foto = crea_foto_esempio(cartella_output / "foto_esempio.png")

    gianni = AgenteGianniDemo(pausa_narrativa=pausa)
    wilson = AgenteWilsonDemo(pausa_narrativa=pausa)
    pablo = AgentePabloDemo(pausa_narrativa=pausa)

    console.print(f"\n[bold]{t('intro')}[/bold]")
    gianni.presentati()
    wilson.presentati()
    pablo.presentati()

    storia_it = gianni.scrivi_storia(percorso_foto)
    storia_en = wilson.traduci_in_inglese(storia_it)
    percorso_html, percorso_pdf = pablo.crea_libro_illustrato(
        storie=[
            (t("italian_version"), storia_it),
            (t("english_version"), storia_en),
        ],
        cartella_output=cartella_output,
        percorso_foto=percorso_foto,
        consenti_rete=False,
    )

    console.print()
    console.print(
        Panel(
            f"[bold green]{t('demo_completed')}[/bold green]\n\n"
            f"• {t('demo_pdf')} : [bold]{percorso_pdf.resolve()}[/bold]\n"
            f"• {t('html_path')} : [bold]{percorso_html.resolve()}[/bold]",
            title=t("demo_end"),
            border_style="green",
            expand=False,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
