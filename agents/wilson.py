"""
Step 4: Agent Wilson (Creative translator Italian -> English).

Wilson demonstrates agent chaining: it receives Gianni's output and translates it
into English while preserving the fairy-tale tone.
"""

from __future__ import annotations

from typing import Callable, Optional

from google import genai
from google.genai import types

from utils.i18n import t

from .base import AgentEvent, BaseAgent
from .gianni import Story, split_title_and_body


WILSON_INSTRUCTIONS = """
Sei Wilson, un traduttore letterario specializzato in libri illustrati per bambini.
Il tuo compito è tradurre una breve favola dall'italiano all'inglese.

Regole:
1. Mantieni il tono allegro, giocoso e fiabesco dello stile di Gianni Rodari.
2. Usa un inglese chiaro, naturale e piacevole da leggere ad alta voce.
3. Conserva tutti i nomi comuni di oggetti concreti (apple, hat, train, cat, moon, key,
   bicycle, umbrella, cloud, book...) in forma semplice e chiara.
4. Formato dell'output (solo testo puro, nessun asterisco o formattazione Markdown):
   Prima riga: il titolo tradotto in inglese.
   Seconda riga: vuota.
   Dalla terza riga in poi: i paragrafi tradotti.
""".strip()


class WilsonAgent(BaseAgent):
    """Translator agent that renders the fairy tale into English."""

    def __init__(
        self,
        client: Optional[genai.Client] = None,
        model: Optional[str] = None,
        narrative_pause: float = 0.4,
        on_event: Optional[Callable[[AgentEvent], None]] = None,
        emit_console: bool = True,
    ) -> None:
        super().__init__(
            name="Wilson",
            role=t("wilson_role"),
            color="green",
            icon="🌍",
            client=client,
            model=model,
            narrative_pause=narrative_pause,
            on_event=on_event,
            emit_console=emit_console,
        )

    def translate_to_english(self, italian_story: Story) -> Story:
        """Translate the incoming Italian story into English."""
        self.announce_start(t("wilson_mission"))
        self.narrate(t("wilson_received", title=italian_story.title))

        if self.client is None:
            raise RuntimeError(t("wilson_client_missing"))

        self.narrate(t("wilson_translating"))

        response = self.client.models.generate_content(
            model=self.model,
            contents=(
                "Traduci in inglese questa breve favola per bambini:\n\n"
                f"{italian_story.title}\n\n{italian_story.text}"
            ),
            config=types.GenerateContentConfig(
                system_instruction=WILSON_INSTRUCTIONS,
                temperature=0.4,
            ),
        )

        title_en, text_en = split_title_and_body(
            response.text or "",
            default_title="A Sudden Fairy Tale",
        )
        english_story = Story(title=title_en, text=text_en, language="en")

        self.narrate(t("wilson_finished", title=english_story.title))
        self.announce_result(
            t("wilson_result", count=english_story.word_count),
            f"[bold]{english_story.title}[/bold]\n\n{english_story.text}",
        )
        return english_story
