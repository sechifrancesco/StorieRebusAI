"""
Shared orchestration pipeline for both CLI and Web App.

Provides:
  - Built-in offline demo stories, annotations, agents, and sample postcard generator
  - `run_story_pipeline(...)` to execute Gianni -> Wilson -> Pablo in either live Gemini
    mode or offline demo mode, emitting structured `AgentEvent` notifications.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

from PIL import Image, ImageDraw

from agents import AgentEvent, GianniAgent, PabloAgent, WilsonAgent, create_gemini_client
from agents.gianni import Story
from agents.pablo import AnnotatedText, ExtractedObject
from utils.i18n import t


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


@dataclass(frozen=True)
class PipelineResult:
    """Artifacts and generated stories produced by a complete pipeline run."""

    html_path: Path
    pdf_path: Path
    photo_path: Path
    story_it: Story
    story_en: Story


def run_story_pipeline(
    output_dir: Path,
    photo_path: Optional[Path] = None,
    demo_mode: bool = False,
    image_mode: str = "icone",
    book_language: str = "bilingue",
    api_key: Optional[str] = None,
    narrative_pause: float = 0.0,
    on_event: Optional[Callable[[AgentEvent], None]] = None,
    emit_console: bool = False,
    embed_html_images: bool = True,
) -> PipelineResult:
    """
    Execute the Gianni -> Wilson -> Pablo collaboration pipeline.

    Works in both real Gemini mode and offline demo mode without duplicating
    agent orchestration between CLI and Web.
    """
    resolved_output = Path(output_dir)
    resolved_output.mkdir(parents=True, exist_ok=True)

    if demo_mode:
        resolved_photo = (
            Path(photo_path)
            if photo_path and Path(photo_path).exists()
            else create_sample_photo(resolved_output / "foto_esempio.png")
        )
        gianni: GianniAgent = DemoGianniAgent(
            narrative_pause=narrative_pause,
            on_event=on_event,
            emit_console=emit_console,
        )
        wilson: WilsonAgent = DemoWilsonAgent(
            narrative_pause=narrative_pause,
            on_event=on_event,
            emit_console=emit_console,
        )
        pablo: PabloAgent = DemoPabloAgent(
            image_mode=image_mode,
            narrative_pause=narrative_pause,
            on_event=on_event,
            emit_console=emit_console,
        )
        allow_network = False
    else:
        if photo_path is None:
            raise FileNotFoundError(t("photo_missing", path=""))
        resolved_photo = Path(photo_path)
        client = create_gemini_client(api_key=api_key)
        gianni = GianniAgent(
            client=client,
            narrative_pause=narrative_pause,
            on_event=on_event,
            emit_console=emit_console,
        )
        wilson = WilsonAgent(
            client=client,
            narrative_pause=narrative_pause,
            on_event=on_event,
            emit_console=emit_console,
        )
        pablo = PabloAgent(
            client=client,
            image_mode=image_mode,
            narrative_pause=narrative_pause,
            on_event=on_event,
            emit_console=emit_console,
        )
        allow_network = True

    gianni.introduce()
    wilson.introduce()
    pablo.introduce()

    story_it = gianni.write_story(resolved_photo, max_words=200)
    story_en = wilson.translate_to_english(story_it)

    sections = []
    if book_language in ("bilingue", "it"):
        sections.append((t("italian_version"), story_it))
    if book_language in ("bilingue", "en"):
        sections.append((t("english_version"), story_en))

    html_path, pdf_path = pablo.create_illustrated_book(
        stories=sections,
        output_dir=resolved_output,
        photo_path=resolved_photo,
        allow_network=allow_network,
        embed_html_images=embed_html_images,
    )

    return PipelineResult(
        html_path=html_path,
        pdf_path=pdf_path,
        photo_path=resolved_photo,
        story_it=story_it,
        story_en=story_en,
    )
