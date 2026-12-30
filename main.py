"""
Main orchestrator (`main.py`).

Coordinates the three Gemini agents starting from a user-provided photograph:
  1. Gianni -> observes the photo and invents a Gianni Rodari-style fairy tale (max 200 words)
  2. Wilson -> translates the fairy tale into English
  3. Pablo  -> replaces common object nouns with small icons and builds HTML + PDF

Usage examples:
  python main.py input_test/immagine_test.jpeg
  python main.py input_test/immagine_test.jpeg --immagini ai
  python main.py input_test/immagine_test.jpeg --lingua-libro it

For an offline demonstration (no API key required), see `demo.py` instead.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from rich.panel import Panel

from agents import GianniAgent, PabloAgent, WilsonAgent, console, create_gemini_client
from utils.i18n import available_languages, configure_language_from_cli, set_language, t


def parse_arguments() -> argparse.Namespace:
    initial_language = configure_language_from_cli()
    languages = list(available_languages())

    parser = argparse.ArgumentParser(
        description=t("cli_description")
    )
    parser.add_argument(
        "photo",
        metavar="foto",
        help=t("foto_help"),
    )
    parser.add_argument(
        "--immagini",
        dest="images",
        choices=["icone", "ai"],
        default="icone",
        help=t("immagini_help"),
    )
    parser.add_argument(
        "--lingua-libro",
        dest="book_language",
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
        dest="fast",
        action="store_true",
        help=t("veloce_help"),
    )
    parser.add_argument(
        "--lang",
        type=str.lower,
        choices=languages,
        default=None,
        help=t("lang_help", langs=", ".join(languages)),
    )
    args = parser.parse_args()
    set_language(args.lang or initial_language)
    return args


def main() -> int:
    args = parse_arguments()
    photo_path = Path(args.photo)
    output_dir = Path(args.output)
    pause = 0.0 if args.fast else 0.45

    console.print(
        Panel(
            f"[bold yellow]{t('app_title')}[/bold yellow]\n"
            f"{t('app_subtitle')}",
            border_style="yellow",
            expand=False,
        )
    )

    try:
        client = create_gemini_client()
    except RuntimeError as err:
        console.print(Panel(str(err), title=t("config_required"), border_style="red"))
        return 1

    # Create and introduce the 3 agents
    gianni = GianniAgent(client=client, narrative_pause=pause)
    wilson = WilsonAgent(client=client, narrative_pause=pause)
    pablo = PabloAgent(client=client, image_mode=args.images, narrative_pause=pause)

    console.print(f"\n[bold]{t('intro')}[/bold]")
    gianni.introduce()
    wilson.introduce()
    pablo.introduce()

    # 1. Gianni invents a Rodari-style fairy tale from the photo
    story_it = gianni.write_story(photo_path, max_words=200)

    # 2. Wilson translates the fairy tale into English
    story_en = wilson.translate_to_english(story_it)

    # 3. Pablo replaces common object nouns with illustrations and builds HTML + PDF
    sections = []
    if args.book_language in ("bilingue", "it"):
        sections.append((t("italian_version"), story_it))
    if args.book_language in ("bilingue", "en"):
        sections.append((t("english_version"), story_en))

    html_path, pdf_path = pablo.create_illustrated_book(
        stories=sections,
        output_dir=output_dir,
        photo_path=photo_path,
    )

    console.print()
    console.print(
        Panel(
            f"[bold green]{t('completed')}[/bold green]\n\n"
            f"• {t('pdf_path')} : [bold]{pdf_path.resolve()}[/bold]\n"
            f"• {t('html_path')} : [bold]{html_path.resolve()}[/bold]",
            title=t("end_story"),
            border_style="green",
            expand=False,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
