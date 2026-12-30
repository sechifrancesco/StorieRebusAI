"""
Passo 5: L'Agente Pablo (Illustratore e Impaginatore di libri per bambini).

Pablo dimostra tre concetti utilissimi:
  1. Structured Output (Pydantic + JSON): invece di fare sostituzioni fragili con
     regex, chiediamo a Gemini di restituirci il testo con segnaposto puliti
     `{{oggetto}}` e l'elenco ordinato degli oggetti trovati.
  2. Gestione delle figurine (AI o icone pronte + cache su disco).
  3. Generazione di un vero libricino stampabile (HTML + PDF A4).
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional, Tuple

from google import genai
from google.genai import types
from pydantic import BaseModel, Field

from utils.icone import GestoreIcone
from utils.pdf_builder import SezioneLibro, VoceGlossario, costruisci_libro_html_e_pdf

from .base import AgenteBase
from .gianni import Storia


class OggettoEstratto(BaseModel):
    """Un singolo nome comune di oggetto individuato da Pablo nel testo."""

    chiave: str = Field(
        description=(
            "Identificativo breve in minuscolo, senza spazi o accenti, "
            "usato nel segnaposto {{chiave}} (es. 'treno', 'mela', 'cappello')."
        )
    )
    etichetta: str = Field(
        description="Il nome dell'oggetto nella lingua del testo (es. 'treno' oppure 'train')."
    )
    descrizione_visiva: str = Field(
        description="Breve descrizione in inglese per disegnare la figurina (es. 'a cute little red toy train')."
    )
    emoji: str = Field(
        description="Una singola emoji standard che rappresenta al meglio l'oggetto (es. '🚂', '🍎', '🎩')."
    )


class TestoAnnotato(BaseModel):
    """Risposta strutturata che Gemini restituisce a Pablo."""

    testo_con_segnaposto: str = Field(
        description=(
            "Il testo identico all'originale, ma in cui ogni nome comune concreto di "
            "oggetto/animale/elemento raffigurabile è sostituito dal segnaposto {{chiave}}."
        )
    )
    oggetti: List[OggettoEstratto] = Field(
        description="Lista degli oggetti unici sostituiti nel testo."
    )


ISTRUZIONI_PABLO = """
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
   {{chiave}} (es. 'un piccolo {{treno}} rosso').
5. Usa la stessa chiave in minuscolo senza spazi né accenti se lo stesso oggetto
   compare più volte.
6. Per ogni oggetto unico nella lista 'oggetti', fornisci anche una breve descrizione
   visiva in inglese e la singola emoji più adatta.
""".strip()


class AgentePablo(AgenteBase):
    """Agente illustratore che trasforma i nomi comuni di oggetti in immagini e crea il libro PDF."""

    def __init__(
        self,
        client: Optional[genai.Client] = None,
        modello: Optional[str] = None,
        modalita_immagini: str = "icone",
        pausa_narrativa: float = 0.4,
    ) -> None:
        super().__init__(
            nome="Pablo",
            ruolo="Illustratore di libri per bambini e impaginatore PDF",
            colore="magenta",
            icona="🎨",
            client=client,
            modello=modello,
            pausa_narrativa=pausa_narrativa,
        )
        self.modalita_immagini = modalita_immagini

    def _analizza_oggetti(self, storia: Storia) -> TestoAnnotato:
        """Usa Gemini (Structured Output JSON) per sostituire i nomi comuni con {{chiave}}."""
        etichetta_lingua = "italiano" if storia.lingua == "it" else "inglese"
        self.racconta(
            f"sta cercando con lente d'ingrandimento tutti i nomi comuni di oggetti nel testo {etichetta_lingua}..."
        )

        if self.client is None:
            raise RuntimeError("Client Gemini non configurato per l'agente Pablo.")

        risposta = self.client.models.generate_content(
            model=self.modello,
            contents=(
                f"Analizza questa storia in {etichetta_lingua} e sostituisci i nomi comuni "
                f"concreti di oggetti con segnaposto {{{{chiave}}}}:\n\n{storia.testo}"
            ),
            config=types.GenerateContentConfig(
                system_instruction=ISTRUZIONI_PABLO,
                response_mime_type="application/json",
                response_schema=TestoAnnotato,
                temperature=0.2,
            ),
        )

        return TestoAnnotato.model_validate_json(risposta.text or "{}")

    def crea_libro_illustrato(
        self,
        storie: List[Tuple[str, Storia]],
        cartella_output: Path,
        percorso_foto: Optional[Path] = None,
        consenti_rete: bool = True,
    ) -> Tuple[Path, Path]:
        """
        Prende una o più storie (es. italiana di Gianni e inglese di Wilson),
        sostituisce i nomi comuni di oggetti con piccole immagini e genera
        sia il file HTML didattico sia il PDF stampabile.
        """
        self.annuncia_inizio(
            "sostituire i nomi comuni di oggetti con piccole immagini e impaginare il libro stampabile."
        )

        cartella_output = Path(cartella_output)
        gestore_icone = GestoreIcone(
            cartella_cache=cartella_output / "cache_icone",
            modalita=self.modalita_immagini,
            client=self.client,
        )

        sezioni: List[SezioneLibro] = []
        totale_oggetti = 0

        for etichetta_sezione, storia in storie:
            annotato = self._analizza_oggetti(storia)
            nomi_trovati = ", ".join(o.etichetta for o in annotato.oggetti)
            self.racconta(
                f"ha scovato {len(annotato.oggetti)} oggetti da illustrare ({nomi_trovati})!"
            )

            mappa_icone: Dict[str, Path] = {}
            glossario: List[VoceGlossario] = []

            self.racconta(
                f"sta dipingendo con coraggio le figurine in modalità '{self.modalita_immagini}'..."
            )
            for obj in annotato.oggetti:
                chiave_norm = obj.chiave.lower().strip()
                percorso_png = gestore_icone.ottieni_figurina(
                    chiave=chiave_norm,
                    descrizione_visiva=obj.descrizione_visiva,
                    emoji=obj.emoji,
                    consenti_rete=consenti_rete,
                )
                mappa_icone[chiave_norm] = percorso_png
                glossario.append(
                    VoceGlossario(
                        chiave=chiave_norm,
                        etichetta=obj.etichetta,
                        percorso_immagine=percorso_png,
                    )
                )

            totale_oggetti += len(annotato.oggetti)
            sezioni.append(
                SezioneLibro(
                    etichetta_sezione=etichetta_sezione,
                    titolo=storia.titolo,
                    testo_con_segnaposto=annotato.testo_con_segnaposto,
                    mappa_icone=mappa_icone,
                    glossario=glossario,
                )
            )

        self.racconta(
            "sta impaginando con cura le pagine del libro illustrato in HTML e PDF stampabile..."
        )
        percorso_html, percorso_pdf = costruisci_libro_html_e_pdf(
            cartella_output=cartella_output,
            percorso_foto=percorso_foto,
            sezioni=sezioni,
        )

        self.racconta(
            f"ha firmato l'opera con il pennello! Inserite {totale_oggetti} figurine nel libro stampabile."
        )
        self.annuncia_risultato(
            "Libro Illustrato creato da Pablo",
            f"PDF stampabile : [bold]{percorso_pdf}[/bold]\n"
            f"HTML didattico : [bold]{percorso_html}[/bold]\n"
            f"Figurine cache : {cartella_output / 'cache_icone'}",
        )
        return percorso_html, percorso_pdf
