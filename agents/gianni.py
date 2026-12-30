"""
Step 3: Agent Gianni (Multimodal: Photo -> Short fairy tale in the style of Gianni Rodari).

Gianni demonstrates two core generative AI concepts with Gemini:
  1. Multimodality: sending an image (`PIL.Image`) together with text.
  2. System Instructions + Validation: enforcing a specific narrative style and
     checking in Python that the 200-word limit is respected.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

from google import genai
from google.genai import types
from PIL import Image

from utils.i18n import t

from .base import AgentEvent, BaseAgent


@dataclass
class Story:
    """Represents a story with title, body text, language, and word count."""

    title: str
    text: str
    language: str = "it"

    @property
    def word_count(self) -> int:
        return len(self.text.split())


GIANNI_INSTRUCTIONS = """
Sei Gianni, un narratore per bambini ispirato allo stile inconfondibile di Gianni Rodari
(come nelle 'Favole al telefono' e nella 'Grammatica della fantasia').

Regole ferree per scrivere la storia:
1. Osserva con attenzione la fotografia fornita dall'utente e usa elementi reali
   che vedi nella foto come scintilla fantastica della storia.
2. Scrivi in italiano, con tono allegro, poetico, giocoso, leggero e pieno di meraviglia.
3. Usa volentieri nomi comuni concreti di oggetti, animali o elementi visibili
   (es. mela, cappello, treno, gatto, luna, chiave, bicicletta, nuvola...), perché il tuo
   collega Pablo li trasformerà in piccole figurine illustrate!
4. Lunghezza MASSIMA RIGOROSA: 180 parole (mai superare le 200 parole totali).
5. Formato dell'output (solo testo puro, nessun asterisco o formattazione Markdown):
   Prima riga: il titolo della favola.
   Seconda riga: vuota.
   Dalla terza riga in poi: il testo della storia in 2 o 3 brevi paragrafi.
""".strip()


def split_title_and_body(
    raw_response: str,
    default_title: str = "Una favola improvvisa",
) -> tuple[str, str]:
    """Split the first non-empty line (title) from the rest of the story."""
    lines = [line.strip() for line in raw_response.strip().splitlines()]
    non_empty_lines = [line for line in lines if line]
    if not non_empty_lines:
        return default_title, ""
    if len(non_empty_lines) == 1:
        return default_title, non_empty_lines[0]

    title = non_empty_lines[0].lstrip("#").strip(' "*')
    first_idx = next(idx for idx, line in enumerate(lines) if line)
    body = "\n".join(lines[first_idx + 1 :]).strip()
    return title, body


class GianniAgent(BaseAgent):
    """Creative agent that turns a photograph into a Rodari-style fairy tale."""

    def __init__(
        self,
        client: Optional[genai.Client] = None,
        model: Optional[str] = None,
        narrative_pause: float = 0.4,
        on_event: Optional[Callable[[AgentEvent], None]] = None,
        emit_console: bool = True,
    ) -> None:
        super().__init__(
            name="Gianni",
            role=t("gianni_role"),
            color="cyan",
            icon="✒️",
            client=client,
            model=model,
            narrative_pause=narrative_pause,
            on_event=on_event,
            emit_console=emit_console,
        )

    def write_story(
        self,
        photo_path: str | Path,
        max_words: int = 200,
    ) -> Story:
        """Observe the given photograph and invent a short fairy tale (max 200 words)."""
        resolved_photo = Path(photo_path)
        self.announce_start(t("gianni_mission", max=max_words))

        if not resolved_photo.exists():
            raise FileNotFoundError(t("photo_missing", path=resolved_photo))
        if self.client is None:
            raise RuntimeError(t("gianni_client_missing"))

        self.narrate(t("gianni_observing", name=resolved_photo.name))

        with Image.open(resolved_photo) as img:
            image = img.copy()

        self.narrate(t("gianni_writing"))

        response = self.client.models.generate_content(
            model=self.model,
            contents=[
                (
                    "Osserva questa fotografia e inventa una breve favola originale "
                    f"nello stile di Gianni Rodari di massimo {max_words - 20} parole."
                ),
                image,
            ],
            config=types.GenerateContentConfig(
                system_instruction=GIANNI_INSTRUCTIONS,
                temperature=0.9,
            ),
        )

        title, text = split_title_and_body(response.text or "")
        story = Story(title=title, text=text, language="it")

        # Educational check: verify that the word limit is respected
        if story.word_count > max_words:
            self.narrate(
                t("gianni_shortening", count=story.word_count, max=max_words)
            )
            short_response = self.client.models.generate_content(
                model=self.model,
                contents=(
                    f"Riscrivi questa favola mantenendo titolo, stile di Gianni Rodari "
                    f"e oggetti concreti, ma riducendola a MASSIMO {max_words - 20} parole.\n\n"
                    f"{story.title}\n\n{story.text}"
                ),
                config=types.GenerateContentConfig(
                    system_instruction=GIANNI_INSTRUCTIONS,
                    temperature=0.7,
                ),
            )
            title, text = split_title_and_body(short_response.text or "", story.title)
            story = Story(title=title, text=text, language="it")

        self.narrate(
            t("gianni_finished", title=story.title, count=story.word_count)
        )
        self.announce_result(
            t("gianni_result", count=story.word_count),
            f"[bold]{story.title}[/bold]\n\n{story.text}",
        )
        return story
