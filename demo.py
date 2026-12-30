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

from PIL import Image, ImageDraw
from rich.panel import Panel

from agents import GianniAgent, PabloAgent, WilsonAgent, console
from agents.gianni import Story
from agents.pablo import AnnotatedText, ExtractedObject
from utils.i18n import available_languages, configure_language_from_cli, set_language, t


DEMO_STORY_IT = Story(
    title="Il treno che aveva dimenticato il cappello",
    text=(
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
    language="it",
)

DEMO_STORY_EN = Story(
    title="The Train That Forgot Its Hat",
    text=(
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
    language="en",
)

DEMO_ANNOTATION_IT = AnnotatedText(
    annotated_text=(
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
    objects=[
        ExtractedObject(key="treno", label="treno", visual_description="a cute little red toy train", emoji="🚂"),
        ExtractedObject(key="cappello", label="cappello", visual_description="a whimsical purple magician hat", emoji="🎩"),
        ExtractedObject(key="casa", label="casa", visual_description="a cozy yellow house with red roof", emoji="🏠"),
        ExtractedObject(key="gatto", label="gatto", visual_description="a friendly orange cat face", emoji="🐱"),
        ExtractedObject(key="sedia", label="sedia", visual_description="a small wooden chair", emoji="🪑"),
        ExtractedObject(key="chiave", label="chiave", visual_description="a shiny golden key", emoji="🔑"),
        ExtractedObject(key="mela", label="mela", visual_description="a bright red apple with green leaf", emoji="🍎"),
        ExtractedObject(key="bicicletta", label="bicicletta", visual_description="a light blue bicycle", emoji="🚲"),
        ExtractedObject(key="ombrello", label="ombrello", visual_description="a colorful open umbrella", emoji="☂️"),
        ExtractedObject(key="nuvola", label="nuvola", visual_description="a fluffy smiling blue cloud", emoji="☁️"),
        ExtractedObject(key="stella", label="stella", visual_description="a bright golden five-pointed star", emoji="⭐"),
        ExtractedObject(key="luna", label="luna", visual_description="a cheerful yellow crescent moon", emoji="🌙"),
        ExtractedObject(key="libro", label="libro", visual_description="an open fairy tale storybook", emoji="📖"),
    ],
)

DEMO_ANNOTATION_EN = AnnotatedText(
    annotated_text=(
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
    objects=[
        ExtractedObject(key="train", label="train", visual_description="a cute little red toy train", emoji="🚂"),
        ExtractedObject(key="hat", label="hat", visual_description="a whimsical purple magician hat", emoji="🎩"),
        ExtractedObject(key="house", label="house", visual_description="a cozy yellow house with red roof", emoji="🏠"),
        ExtractedObject(key="cat", label="cat", visual_description="a friendly orange cat face", emoji="🐱"),
        ExtractedObject(key="chair", label="chair", visual_description="a small wooden chair", emoji="🪑"),
        ExtractedObject(key="key", label="key", visual_description="a shiny golden key", emoji="🔑"),
        ExtractedObject(key="apple", label="apple", visual_description="a bright red apple with green leaf", emoji="🍎"),
        ExtractedObject(key="bicycle", label="bicycle", visual_description="a light blue bicycle", emoji="🚲"),
        ExtractedObject(key="umbrella", label="umbrella", visual_description="a colorful open umbrella", emoji="☂️"),
        ExtractedObject(key="cloud", label="cloud", visual_description="a fluffy smiling blue cloud", emoji="☁️"),
        ExtractedObject(key="star", label="star", visual_description="a bright golden five-pointed star", emoji="⭐"),
        ExtractedObject(key="moon", label="moon", visual_description="a cheerful yellow crescent moon", emoji="🌙"),
        ExtractedObject(key="book", label="book", visual_description="an open fairy tale storybook", emoji="📖"),
    ],
)


class DemoGianniAgent(GianniAgent):
    """Offline version of Gianni using a built-in sample fairy tale."""

    def write_story(self, photo_path: str | Path, max_words: int = 200) -> Story:
        resolved_photo = Path(photo_path)
        self.announce_start(t("gianni_mission", max=max_words))
        self.narrate(t("gianni_observing", name=resolved_photo.name))
        self.narrate(t("demo_gianni_imagining"))
        self.narrate(
            t("gianni_finished", title=DEMO_STORY_IT.title, count=DEMO_STORY_IT.word_count)
        )
        self.announce_result(
            t("gianni_result", count=DEMO_STORY_IT.word_count),
            f"[bold]{DEMO_STORY_IT.title}[/bold]\n\n{DEMO_STORY_IT.text}",
        )
        return DEMO_STORY_IT


class DemoWilsonAgent(WilsonAgent):
    """Offline version of Wilson using a built-in sample translation."""

    def translate_to_english(self, italian_story: Story) -> Story:
        self.announce_start(t("wilson_mission"))
        self.narrate(t("wilson_received", title=italian_story.title))
        self.narrate(t("demo_wilson_bridge"))
        self.narrate(t("wilson_finished", title=DEMO_STORY_EN.title))
        self.announce_result(
            t("wilson_result", count=DEMO_STORY_EN.word_count),
            f"[bold]{DEMO_STORY_EN.title}[/bold]\n\n{DEMO_STORY_EN.text}",
        )
        return DEMO_STORY_EN


class DemoPabloAgent(PabloAgent):
    """Offline version of Pablo using precompiled object annotations."""

    def _extract_objects(self, story: Story) -> AnnotatedText:
        language_label = t("italian") if story.language == "it" else t("english")
        self.narrate(t("pablo_searching", lang=language_label))
        return DEMO_ANNOTATION_IT if story.language == "it" else DEMO_ANNOTATION_EN


def create_sample_photo(destination: Path) -> Path:
    """Create a simple local illustrated postcard for the offline demo."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", (640, 360), "#dbeafe")
    draw = ImageDraw.Draw(img)

    draw.rectangle((0, 240, 640, 360), fill="#86efac")
    draw.ellipse((500, 36, 588, 124), fill="#fde047", outline="#eab308", width=4)
    draw.ellipse((90, 50, 165, 105), fill="#ffffff")
    draw.ellipse((135, 36, 215, 100), fill="#ffffff")
    draw.ellipse((185, 55, 250, 105), fill="#ffffff")
    draw.rectangle((80, 155, 200, 255), fill="#fef08a", outline="#a16207", width=4)
    draw.polygon([(65, 160), (140, 95), (215, 160)], fill="#ef4444", outline="#991b1b")
    draw.rectangle((124, 200, 156, 255), fill="#92400e")
    draw.rounded_rectangle((310, 185, 490, 245), radius=12, fill="#ef4444", outline="#7f1d1d", width=4)
    draw.rounded_rectangle((415, 145, 480, 188), radius=8, fill="#f87171", outline="#7f1d1d", width=4)
    draw.rectangle((332, 150, 356, 185), fill="#334155")
    for x in (345, 405, 460):
        draw.ellipse((x - 18, 228, x + 18, 264), fill="#1e293b", outline="#0f172a", width=3)

    img.save(destination, format="PNG")
    return destination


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
