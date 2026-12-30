"""
Passo 2: Classe base condivisa da tutti gli agenti e "Narratore a video".

Ogni agente del nostro progetto (Gianni, Wilson e Pablo) eredita da `AgenteBase`.
In questo modo tutti condividono:
  - un nome, un ruolo, un colore e un'icona distintiva;
  - il metodo `racconta(...)` che mostra a video cosa sta facendo l'agente
    come se fosse il capitolo di una favola;
  - il collegamento al client ufficiale di Google Gemini (`google-genai`).
"""

from __future__ import annotations

import os
import time
from typing import Optional

from dotenv import load_dotenv
from google import genai
from rich.console import Console
from rich.panel import Panel
from rich.text import Text

# Console condivisa da tutto il progetto per stampare testo formattato e leggibile.
console = Console()


def crea_client_gemini() -> genai.Client:
    """Carica il file .env e inizializza il client ufficiale di Google Gemini."""
    load_dotenv()
    api_key = os.getenv("GEMINI_API_KEY", "").strip()

    if not api_key or api_key == "inserisci_qui_la_tua_chiave_api":
        raise RuntimeError(
            "Chiave GEMINI_API_KEY mancante!\n"
            "1. Copia il file '.env.example' in '.env'\n"
            "2. Inserisci la tua chiave API di Google AI Studio "
            "(https://aistudio.google.com/apikey)\n"
            "3. Rilancia il programma (oppure esegui 'python demo.py' per una simulazione offline)."
        )

    return genai.Client(api_key=api_key)


class AgenteBase:
    """Classe base per creare agenti Gemini che raccontano il proprio lavoro."""

    def __init__(
        self,
        nome: str,
        ruolo: str,
        colore: str,
        icona: str,
        client: Optional[genai.Client] = None,
        modello: Optional[str] = None,
        pausa_narrativa: float = 0.4,
    ) -> None:
        self.nome = nome
        self.ruolo = ruolo
        self.colore = colore
        self.icona = icona
        self.client = client
        self.modello = modello or os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
        self.pausa_narrativa = pausa_narrativa

    def racconta(self, azione: str) -> None:
        """
        Stampa a video l'operazione in corso in forma di racconto.
        Esempio:
          "L'agente Gianni sta osservando con coraggio la fotografia..."
        """
        testo = Text()
        testo.append(f"{self.icona} ", style="bold")
        testo.append(f"L'agente {self.nome}", style=f"bold {self.colore}")
        testo.append(f" {azione}", style="white")
        console.print(testo)

        if self.pausa_narrativa > 0:
            time.sleep(self.pausa_narrativa)

    def annuncia_inizio(self, missione: str) -> None:
        """Mostra un riquadro di apertura quando l'agente entra in scena."""
        console.print()
        console.print(
            Panel(
                f"[bold {self.colore}]Agente {self.nome}[/bold {self.colore}] — [italic]{self.ruolo}[/italic]\n"
                f"Missione: {missione}",
                border_style=self.colore,
                expand=False,
            )
        )
        if self.pausa_narrativa > 0:
            time.sleep(self.pausa_narrativa)

    def annuncia_risultato(self, titolo: str, contenuto: str) -> None:
        """Mostra in un riquadro pulito il risultato prodotto dall'agente."""
        console.print(
            Panel(
                contenuto.strip(),
                title=f"{self.icona} {titolo}",
                border_style=self.colore,
                padding=(1, 2),
            )
        )

    def presentati(self) -> None:
        """Utile a scopo didattico per far presentare gli agenti all'avvio."""
        self.racconta(f"si inchina al pubblico: il suo ruolo è '{self.ruolo}'.")
