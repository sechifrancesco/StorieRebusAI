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


def analizza_argomenti() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="I Tre Agenti Gemini (Gianni, Wilson e Pablo): da una foto a un libro illustrato."
    )
    parser.add_argument(
        "foto",
        help="Percorso della fotografia da passare all'agente Gianni.",
    )
    parser.add_argument(
        "--immagini",
        choices=["icone", "ai"],
        default="icone",
        help="Come Pablo procura le figurine: 'icone' (veloci/Twemoji) oppure 'ai' (disegnate da Gemini).",
    )
    parser.add_argument(
        "--lingua-libro",
        choices=["bilingue", "it", "en"],
        default="bilingue",
        help="Quale versione impaginare nel libro illustrato (default: bilingue).",
    )
    parser.add_argument(
        "--output",
        default="output",
        help="Cartella in cui salvare il libro HTML, il PDF e le figurine (default: output).",
    )
    parser.add_argument(
        "--veloce",
        action="store_true",
        help="Disattiva le brevi pause narrative tra un messaggio e l'altro.",
    )
    return parser.parse_args()


def main() -> int:
    args = analizza_argomenti()
    percorso_foto = Path(args.foto)
    cartella_output = Path(args.output)
    pausa = 0.0 if args.veloce else 0.45

    console.print(
        Panel(
            "[bold yellow]I Tre Agenti Gemini: Gianni, Wilson e Pablo[/bold yellow]\n"
            "Un piccolo laboratorio didattico di collaborazione multi-agente in Python.",
            border_style="yellow",
            expand=False,
        )
    )

    try:
        client = crea_client_gemini()
    except RuntimeError as err:
        console.print(Panel(str(err), title="Configurazione richiesta", border_style="red"))
        return 1

    # Creazione e presentazione dei 3 agenti
    gianni = AgenteGianni(client=client, pausa_narrativa=pausa)
    wilson = AgenteWilson(client=client, pausa_narrativa=pausa)
    pablo = AgentePablo(client=client, modalita_immagini=args.immagini, pausa_narrativa=pausa)

    console.print("\n[bold]I nostri protagonisti entrano in scena:[/bold]")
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
        sezioni.append(("Versione Italiana — scritta da Gianni", storia_it))
    if args.lingua_libro in ("bilingue", "en"):
        sezioni.append(("English Version — translated by Wilson", storia_en))

    percorso_html, percorso_pdf = pablo.crea_libro_illustrato(
        storie=sezioni,
        cartella_output=cartella_output,
        percorso_foto=percorso_foto,
    )

    console.print()
    console.print(
        Panel(
            "[bold green]Avventura completata con successo![/bold green]\n\n"
            f"• Libro PDF stampabile : [bold]{percorso_pdf.resolve()}[/bold]\n"
            f"• Versione HTML        : [bold]{percorso_html.resolve()}[/bold]",
            title="Fine della storia",
            border_style="green",
            expand=False,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
