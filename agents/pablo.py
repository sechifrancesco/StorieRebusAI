"""
Step 5: Agent Pablo (Children's book illustrator and PDF layout designer).

Pablo demonstrates three practical concepts:
  1. Structured Output (Pydantic + JSON): instead of fragile regex replacements,
     Gemini returns the text with clean `{{key}}` placeholders and an ordered list
     of extracted objects.
  2. Illustration management (AI-generated or ready-made icons with disk caching).
  3. Generation of a printable picture book (HTML + A4 PDF).
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

from google import genai
from google.genai import types
from pydantic import BaseModel, Field

from utils.i18n import t
from utils.icone import IconManager
from utils.pdf_builder import BookSection, GlossaryEntry, build_html_and_pdf_book

from .base import AgentEvent, BaseAgent
from .gianni import Story


class ExtractedObject(BaseModel):
    """A single concrete common object noun identified by Pablo in the text."""

    key: str = Field(
        description=(
            "Short lowercase identifier without spaces or accents, "
            "used in the {{key}} placeholder (e.g. 'treno', 'mela', 'cappello')."
        )
    )
    label: str = Field(
        description="The object name in the language of the text (e.g. 'treno' or 'train')."
    )
    visual_description: str = Field(
        description="Short English visual description for drawing the illustration (e.g. 'a cute little red toy train')."
    )
    emoji: str = Field(
        description="A single standard emoji that best represents the object (e.g. '🚂', '🍎', '🎩')."
    )


class AnnotatedText(BaseModel):
    """Structured response returned by Gemini to Pablo."""

    annotated_text: str = Field(
        description=(
            "The text identical to the original, with each concrete common object/animal/element "
            "noun replaced by the {{key}} placeholder."
        )
    )
    objects: List[ExtractedObject] = Field(
        description="List of unique objects replaced in the text."
    )


PABLO_INSTRUCTIONS = """
Sei Pablo, un illustratore di libri illustrati per bambini (in stile rebus / lettura facilitata).

Il tuo compito:
1. Leggi attentamente il testo della favola.
2. Individua TUTTI i nomi comuni concreti di oggetti, animali o elementi facilmente
   raffigurabili con una piccola immagine (es. treno, cappello, casa, gatto, sedia,
   chiave, mela, bicicletta, ombrello, nuvola, stella, luna, libro, e i loro equivalenti
   in inglese se il testo è in inglese).
3. NON sostituire concetti astratti (es. 'mattino', 'aiuto', 'fischio', 'favole'),
   aggettivi, verbi o nomi propri.
4. Riscrivi il testo mantenendo esattamente la stessa punteggiatura, gli stessi paragrafi
   e tutte le altre parole identiche, sostituendo ciascun nome comune scelto con
   {{key}} (es. 'un piccolo {{treno}} rosso').
5. Usa la stessa chiave in minuscolo senza spazi né accenti se lo stesso oggetto
   compare più volte.
6. Per ogni oggetto unico nella lista 'objects', fornisci anche una breve descrizione
   visiva in inglese e la singola emoji più adatta.
""".strip()


class PabloAgent(BaseAgent):
    """Illustrator agent that replaces common object nouns with icons and builds the PDF book."""

    def __init__(
        self,
        client: Optional[genai.Client] = None,
        model: Optional[str] = None,
        image_mode: str = "icone",
        narrative_pause: float = 0.4,
        on_event: Optional[Callable[[AgentEvent], None]] = None,
        emit_console: bool = True,
    ) -> None:
        super().__init__(
            name="Pablo",
            role=t("pablo_role"),
            color="magenta",
            icon="🎨",
            client=client,
            model=model,
            narrative_pause=narrative_pause,
            on_event=on_event,
            emit_console=emit_console,
        )
        self.image_mode = image_mode

    def _extract_objects(self, story: Story) -> AnnotatedText:
        """Use Gemini (Structured Output JSON) to replace common nouns with {{key}}."""
        ui_language_label = t("italian") if story.language == "it" else t("english")
        prompt_language_name = "italiano" if story.language == "it" else "inglese"
        self.narrate(t("pablo_searching", lang=ui_language_label))

        if self.client is None:
            raise RuntimeError(t("pablo_client_missing"))

        response = self.client.models.generate_content(
            model=self.model,
            contents=(
                f"Analizza questa storia in {prompt_language_name} e sostituisci i nomi comuni "
                f"concreti di oggetti con segnaposto {{{{key}}}}:\n\n{story.text}"
            ),
            config=types.GenerateContentConfig(
                system_instruction=PABLO_INSTRUCTIONS,
                response_mime_type="application/json",
                response_schema=AnnotatedText,
                temperature=0.2,
            ),
        )

        return AnnotatedText.model_validate_json(response.text or "{}")

    def create_illustrated_book(
        self,
        stories: List[Tuple[str, Story]],
        output_dir: Path,
        photo_path: Optional[Path] = None,
        allow_network: bool = True,
        embed_html_images: bool = False,
    ) -> Tuple[Path, Path]:
        """
        Take one or more stories (e.g. Gianni's Italian tale and Wilson's English
        translation), replace concrete common nouns with small inline illustrations,
        and generate both the educational HTML page and the printable PDF.
        """
        self.announce_start(t("pablo_mission"))

        output_dir = Path(output_dir)
        icon_manager = IconManager(
            cache_dir=output_dir / "cache_icone",
            mode=self.image_mode,
            client=self.client,
        )

        sections: List[BookSection] = []
        total_objects = 0

        for section_label, story in stories:
            annotated = self._extract_objects(story)
            found_names = ", ".join(obj.label for obj in annotated.objects)
            self.narrate(
                t("pablo_found", count=len(annotated.objects), names=found_names)
            )

            icon_map: Dict[str, Path] = {}
            glossary: List[GlossaryEntry] = []

            self.narrate(t("pablo_painting", mode=self.image_mode))

            # Fetch/generate illustrations concurrently (up to 4 workers) while preserving order
            def _fetch_one(obj: ExtractedObject) -> Tuple[str, str, Path]:
                normalized_key = obj.key.lower().strip()
                png_path = icon_manager.get_illustration(
                    key=normalized_key,
                    visual_description=obj.visual_description,
                    emoji=obj.emoji,
                    allow_network=allow_network,
                )
                return normalized_key, obj.label, png_path

            max_workers = 4 if (allow_network and len(annotated.objects) > 1) else 1
            if max_workers > 1:
                with ThreadPoolExecutor(max_workers=max_workers) as pool:
                    fetched = list(pool.map(_fetch_one, annotated.objects))
            else:
                fetched = [_fetch_one(obj) for obj in annotated.objects]

            for normalized_key, label, png_path in fetched:
                icon_map[normalized_key] = png_path
                glossary.append(
                    GlossaryEntry(
                        key=normalized_key,
                        label=label,
                        image_path=png_path,
                    )
                )

            total_objects += len(annotated.objects)
            sections.append(
                BookSection(
                    section_label=section_label,
                    title=story.title,
                    annotated_text=annotated.annotated_text,
                    icon_map=icon_map,
                    glossary=glossary,
                    language=story.language,
                )
            )

        self.narrate(t("pablo_layout"))
        html_path, pdf_path = build_html_and_pdf_book(
            output_dir=output_dir,
            photo_path=photo_path,
            sections=sections,
            embed_html_images=embed_html_images,
        )

        self.narrate(t("pablo_signed", count=total_objects))
        self.announce_result(
            t("pablo_result"),
            f"{t('pablo_pdf')} : [bold]{pdf_path}[/bold]\n"
            f"{t('pablo_html')} : [bold]{html_path}[/bold]\n"
            f"{t('pablo_cache')} : {output_dir / 'cache_icone'}",
        )
        return html_path, pdf_path
