"""
Orchestratore principale (`main.py`).

Coordina i tre agenti Gemini su una fotografia fornita dall'utente:
  1. Gianni -> osserva la foto e inventa una favola stile Gianni Rodari (max 200 parole)
  2. Wilson -> traduce la favola in inglese
  3. Pablo  -> sostituisce i nomi comuni di oggetti con piccole immagini e crea HTML + PDF

Esempi d'uso:
  python main.py input_test/immagine_test.jpeg
  python main.py input_test/immagine_test.jpeg --immagini ai
  python main.py input_test/immagine_test.jpeg --lingua-libro it

Per una dimostrazione offline (senza API key), vedi invece `demo.py`.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from rich.panel import Panel

from agents import AgenteGianni, AgentePablo, AgenteWilson, console, crea_client_gemini
from utils.i18n import imposta_lingua, t


def analizza_argomenti() -> argparse.Namespace:
    lingua_preliminare = "it"
    for indice, argomento in enumerate(sys.argv[1:]):
        if argomento == "--lang" and indice + 2 < len(sys.argv):
            lingua_preliminare = sys.argv[indice + 2]
        elif argomento.startswith("--lang="):
            lingua_preliminare = argomento.split("=", 1)[1]
    imposta_lingua(lingua_preliminare)

    parser = argparse.ArgumentParser(
        description=t("cli_description")
    )
    parser.add_argument(
        "foto",
        help=t("foto_help"),
    )
    parser.add_argument(
        "--immagini",
        choices=["icone", "ai"],
        default="icone",
        help=t("immagini_help"),
    )
    parser.add_argument(
        "--lingua-libro",
        choices=["bilingue", "it", "en"],
        default="bilingue",
        help=t("libro_help"),
    )
    parser.add_argument(
        "--output",
        default="output",
        help=t("output_help"),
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
    return args


def main() -> int:
    args = analizza_argomenti()
    percorso_foto = Path(args.foto)
    cartella_output = Path(args.output)
    pausa = 0.0 if args.veloce else 0.45

    console.print(
        Panel(
            f"[bold yellow]{t('app_title')}[/bold yellow]\n"
            f"{t('app_subtitle')}",
            border_style="yellow",
            expand=False,
        )
    )

    try:
        client = crea_client_gemini()
    except RuntimeError as err:
        console.print(Panel(str(err), title=t("config_required"), border_style="red"))
        return 1

    # Creazione e presentazione dei 3 agenti
    gianni = AgenteGianni(client=client, pausa_narrativa=pausa)
    wilson = AgenteWilson(client=client, pausa_narrativa=pausa)
    pablo = AgentePablo(client=client, modalita_immagini=args.immagini, pausa_narrativa=pausa)

    console.print(f"\n[bold]{t('intro')}[/bold]")
    gianni.presentati()
    wilson.presentati()
    pablo.presentati()

    # 1. Gianni inventa la favola in stile Rodari dalla foto
    storia_it = gianni.scrivi_storia(percorso_foto, max_parole=200)

    # 2. Wilson traduce la favola in inglese
    storia_en = wilson.traduci_in_inglese(storia_it)

    # 3. Pablo sostituisce i nomi comuni di oggetti con figurine e crea HTML + PDF
    sezioni = []
    if args.lingua_libro in ("bilingue", "it"):
        sezioni.append((t("italian_version"), storia_it))
    if args.lingua_libro in ("bilingue", "en"):
        sezioni.append((t("english_version"), storia_en))

    percorso_html, percorso_pdf = pablo.crea_libro_illustrato(
        storie=sezioni,
        cartella_output=cartella_output,
        percorso_foto=percorso_foto,
    )

    console.print()
    console.print(
        Panel(
            f"[bold green]{t('completed')}[/bold green]\n\n"
            f"• {t('pdf_path')} : [bold]{percorso_pdf.resolve()}[/bold]\n"
            f"• {t('html_path')} : [bold]{percorso_html.resolve()}[/bold]",
            title=t("end_story"),
            border_style="green",
            expand=False,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
