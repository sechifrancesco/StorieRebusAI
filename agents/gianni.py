"""
Passo 3: L'Agente Gianni (Multimodale: Foto -> Storia breve stile Gianni Rodari).

Gianni dimostra due concetti fondamentali dell'AI generativa con Gemini:
  1. Multimodalità: inviare insieme un'immagine (PIL.Image) e del testo.
  2. System Instructions + Validazione: dare uno stile narrativo preciso e
     controllare in Python che il vincolo delle 200 parole sia rispettato.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from google import genai
from google.genai import types
from PIL import Image

from utils.i18n import t

from .base import AgenteBase


@dataclass
class Storia:
    """Rappresenta una storia con titolo, testo e conteggio parole."""

    titolo: str
    testo: str
    lingua: str = "it"

    @property
    def conteggio_parole(self) -> int:
        return len(self.testo.split())


ISTRUZIONI_GIANNI = """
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


def _separa_titolo_e_testo(
    risposta_grezza: str,
    titolo_default: str = "Una favola improvvisa",
) -> tuple[str, str]:
    """Divide la prima riga (titolo) dal resto del racconto."""
    righe = [r.strip() for r in risposta_grezza.strip().splitlines()]
    righe_non_vuote = [r for r in righe if r]
    if not righe_non_vuote:
        return titolo_default, ""
    if len(righe_non_vuote) == 1:
        return titolo_default, righe_non_vuote[0]

    titolo = righe_non_vuote[0].lstrip("#").strip().strip('"').strip("*")
    prima_idx = next(i for i, r in enumerate(righe) if r)
    corpo = "\n".join(righe[prima_idx + 1 :]).strip()
    return titolo, corpo


class AgenteGianni(AgenteBase):
    """Agente creativo che trasforma una fotografia in una favola stile Rodari."""

    def __init__(
        self,
        client: Optional[genai.Client] = None,
        modello: Optional[str] = None,
        pausa_narrativa: float = 0.4,
    ) -> None:
        super().__init__(
            nome="Gianni",
            ruolo=t("gianni_role"),
            colore="cyan",
            icona="✒️",
            client=client,
            modello=modello,
            pausa_narrativa=pausa_narrativa,
        )

    def scrivi_storia(
        self,
        percorso_foto: str | Path,
        max_parole: int = 200,
    ) -> Storia:
        """Osserva la foto indicata e inventa una storia breve (max 200 parole)."""
        foto_path = Path(percorso_foto)
        self.annuncia_inizio(
            t("gianni_mission", max=max_parole)
        )

        if not foto_path.exists():
            raise FileNotFoundError(t("photo_missing", path=foto_path))
        if self.client is None:
            raise RuntimeError(t("gianni_client_missing"))

        self.racconta(t("gianni_observing", name=foto_path.name))

        with Image.open(foto_path) as img:
            immagine = img.copy()

        self.racconta(
            t("gianni_writing")
        )

        risposta = self.client.models.generate_content(
            model=self.modello,
            contents=[
                (
                    "Osserva questa fotografia e inventa una breve favola originale "
                    f"nello stile di Gianni Rodari di massimo {max_parole - 20} parole."
                ),
                immagine,
            ],
            config=types.GenerateContentConfig(
                system_instruction=ISTRUZIONI_GIANNI,
                temperature=0.9,
            ),
        )

        titolo, testo = _separa_titolo_e_testo(risposta.text or "")
        storia = Storia(titolo=titolo, testo=testo, lingua="it")

        # Controllo didattico: verifichiamo che il limite di parole sia rispettato
        if storia.conteggio_parole > max_parole:
            self.racconta(
                t("gianni_shortening", count=storia.conteggio_parole, max=max_parole)
            )
            risposta_breve = self.client.models.generate_content(
                model=self.modello,
                contents=(
                    f"Riscrivi questa favola mantenendo titolo, stile di Gianni Rodari "
                    f"e oggetti concreti, ma riducendola a MASSIMO {max_parole - 20} parole.\n\n"
                    f"{storia.titolo}\n\n{storia.testo}"
                ),
                config=types.GenerateContentConfig(
                    system_instruction=ISTRUZIONI_GIANNI,
                    temperature=0.7,
                ),
            )
            titolo, testo = _separa_titolo_e_testo(risposta_breve.text or "", storia.titolo)
            storia = Storia(titolo=titolo, testo=testo, lingua="it")

        self.racconta(
            t("gianni_finished", title=storia.titolo, count=storia.conteggio_parole)
        )
        self.annuncia_risultato(
            t("gianni_result", count=storia.conteggio_parole),
            f"[bold]{storia.titolo}[/bold]\n\n{storia.testo}",
        )
        return storia
