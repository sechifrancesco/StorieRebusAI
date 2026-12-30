"""
Offline demonstration of the three agents (`demo.py`).

Kept separate from `main.py` to keep the production pipeline clean and readable.
Lets you preview the on-screen narrative flow and illustrated HTML + PDF book
generation without an API key or internet connection.

Usage:
  python demo.py
  python demo.py --veloce
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from rich.panel import Panel

from agents import console
from core.pipeline import (
    DEMO_ANNOTATION_EN,
    DEMO_ANNOTATION_IT,
    DEMO_STORY_EN,
    DEMO_STORY_IT,
    DemoGianniAgent,
    DemoPabloAgent,
    DemoWilsonAgent,
    create_sample_photo,
)
from utils.i18n import available_languages, configure_language_from_cli, set_language, t

__all__ = [
    "DEMO_STORY_IT",
    "DEMO_STORY_EN",
    "DEMO_ANNOTATION_IT",
    "DEMO_ANNOTATION_EN",
    "DemoGianniAgent",
    "DemoWilsonAgent",
    "DemoPabloAgent",
    "create_sample_photo",
    "main",
]


def main() -> int:
    initial_language = configure_language_from_cli()
    languages = list(available_languages())

    parser = argparse.ArgumentParser(description=t("demo_description"))
    parser.add_argument(
        "--output",
        default="output_demo",
        help=t("demo_output_help"),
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

    output_dir = Path(args.output)
    pause = 0.0 if args.fast else 0.45

    console.print(
        Panel(
            f"[bold yellow]{t('demo_title')}[/bold yellow]\n"
            f"{t('demo_subtitle')}",
            border_style="yellow",
            expand=False,
        )
    )

    photo_path = create_sample_photo(output_dir / "foto_esempio.png")

    gianni = DemoGianniAgent(narrative_pause=pause)
    wilson = DemoWilsonAgent(narrative_pause=pause)
    pablo = DemoPabloAgent(narrative_pause=pause)

    console.print(f"\n[bold]{t('intro')}[/bold]")
    gianni.introduce()
    wilson.introduce()
    pablo.introduce()

    story_it = gianni.write_story(photo_path)
    story_en = wilson.translate_to_english(story_it)
    html_path, pdf_path = pablo.create_illustrated_book(
        stories=[
            (t("italian_version"), story_it),
            (t("english_version"), story_en),
        ],
        output_dir=output_dir,
        photo_path=photo_path,
        allow_network=False,
    )

    console.print()
    console.print(
        Panel(
            f"[bold green]{t('demo_completed')}[/bold green]\n\n"
            f"• {t('demo_pdf')} : [bold]{pdf_path.resolve()}[/bold]\n"
            f"• {t('html_path')} : [bold]{html_path.resolve()}[/bold]",
            title=t("demo_end"),
            border_style="green",
            expand=False,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
