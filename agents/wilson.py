"""
Passo 4: L'Agente Wilson (Traduttore creativo italiano -> inglese).

Wilson dimostra il principio di "chaining" (catena di agenti):
riceve l'output di Gianni e lo trasforma in inglese conservando il tono fiabesco.
"""

from __future__ import annotations

from typing import Optional

from google import genai
from google.genai import types

from .base import AgenteBase
from .gianni import Storia, _separa_titolo_e_testo


ISTRUZIONI_WILSON = """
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


class AgenteWilson(AgenteBase):
    """Agente traduttore che porta la favola in lingua inglese."""

    def __init__(
        self,
        client: Optional[genai.Client] = None,
        modello: Optional[str] = None,
        pausa_narrativa: float = 0.4,
    ) -> None:
        super().__init__(
            nome="Wilson",
            ruolo="Traduttore creativo italiano -> inglese",
            colore="green",
            icona="🌍",
            client=client,
            modello=modello,
            pausa_narrativa=pausa_narrativa,
        )

    def traduci_in_inglese(self, storia_it: Storia) -> Storia:
        """Traduce in inglese la storia ricevuta in ingresso."""
        self.annuncia_inizio("tradurre la favola in inglese preservandone la fantasia e il ritmo.")
        self.racconta(f"ha ricevuto il racconto '{storia_it.titolo}' dall'agente Gianni...")

        if self.client is None:
            raise RuntimeError("Client Gemini non configurato per l'agente Wilson.")

        self.racconta(
            "sta eseguendo con coraggio la traduzione in inglese, scegliendo le parole più musicali..."
        )

        risposta = self.client.models.generate_content(
            model=self.modello,
            contents=(
                "Traduci in inglese questa breve favola per bambini:\n\n"
                f"{storia_it.titolo}\n\n{storia_it.testo}"
            ),
            config=types.GenerateContentConfig(
                system_instruction=ISTRUZIONI_WILSON,
                temperature=0.4,
            ),
        )

        titolo_en, testo_en = _separa_titolo_e_testo(
            risposta.text or "",
            titolo_default="A Sudden Fairy Tale",
        )
        storia_en = Storia(titolo=titolo_en, testo=testo_en, lingua="en")

        self.racconta(
            f"ha completato la traduzione con successo! Nuovo titolo: '{storia_en.titolo}'."
        )
        self.annuncia_risultato(
            f"Traduzione di Wilson ({storia_en.conteggio_parole} parole)",
            f"[bold]{storia_en.titolo}[/bold]\n\n{storia_en.testo}",
        )
        return storia_en
