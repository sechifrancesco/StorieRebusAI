"""
Sistema di localizzazione (i18n) basato su cataloghi JSON esterni (`locales/*.json`)
con rilevamento automatico multipiattaforma della lingua del sistema operativo.

Ordine di precedenza per la scelta della lingua dell'interfaccia:
  1. Argomento CLI esplicito (`--lang it` / `--lang en`)
  2. Variabile d'ambiente `APP_LANG` (anche da file `.env`)
  3. Lingua del sistema operativo:
     - variabili POSIX (`LC_ALL`, `LC_MESSAGES`, `LANG`, `LANGUAGE`)
     - API nativa Windows (`GetUserDefaultLocaleName`) su Win32
     - `locale.getlocale()` (multipiattaforma)
     - preferenze macOS (`AppleLanguages`) su Darwin come ultimo tentativo
  4. Lingua di fallback predefinita (`"it"`)
"""

from __future__ import annotations

import argparse
from contextvars import ContextVar
import ctypes
import json
import locale
import os
from pathlib import Path
import re
import subprocess
import sys
from typing import Collection, Dict, List, Mapping, Optional, Sequence, Tuple

from dotenv import load_dotenv


LINGUA_DEFAULT = "it"
LOCALES_DIR = Path(__file__).resolve().parent.parent / "locales"

# Mappa di supporto per i nomi estesi restituiti talvolta da locale.getlocale() su Windows CRT
_NOMI_LINGUA_OS: Dict[str, str] = {
    "italian": "it",
    "english": "en",
    "french": "fr",
    "spanish": "es",
    "german": "de",
    "portuguese": "pt",
    "dutch": "nl",
    "polish": "pl",
    "russian": "ru",
    "chinese": "zh",
    "japanese": "ja",
    "korean": "ko",
}

_LINGUA_ATTIVA: ContextVar[str] = ContextVar("storierebus_lingua", default=LINGUA_DEFAULT)


def normalizza_codice_lingua(valore: Optional[str]) -> Optional[str]:
    """
    Normalizza un identificativo di lingua o locale nel codice ISO 639-1 a 2 lettere.

    Esempi:
      - 'it_IT.UTF-8'      -> 'it'
      - 'en-US'            -> 'en'
      - 'Italian_Italy'    -> 'it'
      - 'English_United States' -> 'en'
      - 'C' / 'POSIX' / '' -> None
    """
    if not valore:
        return None

    pulito = valore.strip()
    if not pulito:
        return None

    # Rimuove encoding (.UTF-8) e modificatori (@euro)
    pulito = pulito.split(".", 1)[0].split("@", 1)[0].strip()
    if not pulito or pulito.upper() in ("C", "POSIX"):
        return None

    primo_token = re.split(r"[-_]", pulito, maxsplit=1)[0].strip().lower()
    if not primo_token:
        return None

    if primo_token in _NOMI_LINGUA_OS:
        return _NOMI_LINGUA_OS[primo_token]

    if len(primo_token) == 2 and primo_token.isalpha():
        return primo_token

    return None


def _locale_nativo_windows() -> Optional[str]:
    """Interroga l'API Win32 GetUserDefaultLocaleName (es. 'it-IT', 'en-US')."""
    if sys.platform != "win32":
        return None
    try:
        # LOCALE_NAME_MAX_LENGTH in winnls.h vale 85
        buffer = ctypes.create_unicode_buffer(85)
        kernel32 = getattr(ctypes, "windll", None)
        if kernel32 is None:
            return None
        lunghezza = kernel32.kernel32.GetUserDefaultLocaleName(buffer, len(buffer))
        if lunghezza > 0 and buffer.value:
            return buffer.value
    except Exception:
        return None
    return None


def _lingue_native_macos() -> List[str]:
    """Legge le lingue preferite di macOS tramite `defaults` se le variabili POSIX sono assenti."""
    if sys.platform != "darwin":
        return []
    try:
        risultato = subprocess.run(
            ["defaults", "read", "-g", "AppleLanguages"],
            capture_output=True,
            text=True,
            timeout=0.5,
            check=False,
        )
        if risultato.returncode == 0 and risultato.stdout:
            return [
                g1 or g2
                for g1, g2 in re.findall(
                    r'"([^"]+)"|([A-Za-z]{2,}(?:[-_][A-Za-z0-9]+)*)',
                    risultato.stdout,
                )
                if g1 or g2
            ]
    except Exception:
        return []
    return []


def _candidati_lingua_sistema(env: Mapping[str, str]) -> List[str]:
    """Raccoglie in ordine di priorità i possibili tag di lingua dall'ambiente e dall'OS."""
    candidati: List[str] = []

    # 1. Variabile dedicata del progetto
    app_lang = env.get("APP_LANG")
    if app_lang:
        candidati.append(app_lang)

    # 2. Variabili POSIX standard (rispettate anche su Git Bash / WSL / macOS / Linux / CI)
    for var in ("LC_ALL", "LC_MESSAGES", "LANG"):
        val = env.get(var)
        if val:
            candidati.append(val)

    language_list = env.get("LANGUAGE")
    if language_list:
        candidati.extend(parte for parte in language_list.split(":") if parte.strip())

    # 3. API nativa Windows (restituisce tag BCP-47 come 'it-IT' o 'en-US')
    win_locale = _locale_nativo_windows()
    if win_locale:
        candidati.append(win_locale)

    # 4. Modulo standard `locale` (multipiattaforma)
    try:
        loc, _ = locale.getlocale()
        if loc:
            candidati.append(loc)
    except Exception:
        pass

    # 5. Fallback macOS per processi lanciati fuori da shell POSIX (es. Finder/IDE)
    if sys.platform == "darwin" and not any(normalizza_codice_lingua(c) for c in candidati):
        candidati.extend(_lingue_native_macos())

    return candidati


class Traduttore:
    """Gestisce il caricamento dei cataloghi JSON e la risoluzione delle traduzioni."""

    def __init__(
        self,
        cartella_locales: Path = LOCALES_DIR,
        lingua_default: str = LINGUA_DEFAULT,
    ) -> None:
        self.cartella_locales = Path(cartella_locales)
        self.lingua_default = lingua_default
        self._cache: Dict[str, Dict[str, str]] = {}

    def lingue_disponibili(self) -> Tuple[str, ...]:
        """Restituisce in ordine alfabetico i codici lingua disponibili nella cartella locales."""
        if not self.cartella_locales.exists():
            return (self.lingua_default,)
        codici = sorted(p.stem.lower() for p in self.cartella_locales.glob("*.json") if p.is_file())
        return tuple(codici) if codici else (self.lingua_default,)

    def carica_catalogo(self, lingua: str) -> Dict[str, str]:
        """Carica e memorizza in cache il dizionario JSON per la lingua richiesta."""
        codice = normalizza_codice_lingua(lingua) or self.lingua_default
        if codice not in self._cache:
            percorso = self.cartella_locales / f"{codice}.json"
            if percorso.exists():
                dati = json.loads(percorso.read_text(encoding="utf-8"))
                self._cache[codice] = {str(k): str(v) for k, v in dati.items()}
            else:
                self._cache[codice] = {}
        return self._cache[codice]

    def traduci(self, chiave: str, lingua: str, **valori: object) -> str:
        """Restituisce la stringa tradotta con fallback su `lingua_default` e poi sulla chiave."""
        catalogo = self.carica_catalogo(lingua)
        testo = catalogo.get(chiave)
        if testo is None:
            testo = self.carica_catalogo(self.lingua_default).get(chiave, chiave)
        return testo.format(**valori) if valori else testo

    def risolvi_lingua(
        self,
        lingua_cli: Optional[str] = None,
        env: Optional[Mapping[str, str]] = None,
    ) -> str:
        """
        Determina la lingua finale tra: CLI > APP_LANG > OS locale > lingua_default.
        """
        disponibili = self.lingue_disponibili()

        # 1. Scelta esplicita da CLI
        codice_cli = normalizza_codice_lingua(lingua_cli)
        if codice_cli and codice_cli in disponibili:
            return codice_cli

        # 2-3. Ambiente e sistema operativo
        ambiente = os.environ if env is None else env
        for candidato in _candidati_lingua_sistema(ambiente):
            codice = normalizza_codice_lingua(candidato)
            if codice and codice in disponibili:
                return codice

        # 4. Fallback predefinito
        if self.lingua_default in disponibili:
            return self.lingua_default
        return disponibili[0]


_TRADUTTORE = Traduttore()


def lingue_disponibili() -> Tuple[str, ...]:
    """Elenco ordinato delle lingue disponibili in `locales/*.json`."""
    return _TRADUTTORE.lingue_disponibili()


def rileva_lingua_sistema(
    disponibili: Optional[Collection[str]] = None,
    env: Optional[Mapping[str, str]] = None,
) -> str:
    """Rileva la lingua del sistema operativo e la mappa su una lingua supportata."""
    supportate = tuple(disponibili) if disponibili is not None else lingue_disponibili()
    ambiente = os.environ if env is None else env
    for candidato in _candidati_lingua_sistema(ambiente):
        codice = normalizza_codice_lingua(candidato)
        if codice and codice in supportate:
            return codice
    return LINGUA_DEFAULT if LINGUA_DEFAULT in supportate else supportate[0]


def risolvi_lingua(
    lingua_cli: Optional[str] = None,
    env: Optional[Mapping[str, str]] = None,
) -> str:
    """Risolve la lingua seguendo la precedenza CLI > APP_LANG > OS > default."""
    return _TRADUTTORE.risolvi_lingua(lingua_cli=lingua_cli, env=env)


def ottieni_lingua() -> str:
    """Restituisce la lingua attiva nel contesto corrente."""
    return _LINGUA_ATTIVA.get()


def imposta_lingua(lingua: Optional[str]) -> str:
    """
    Imposta la lingua attiva nel contesto corrente.
    Se `lingua` è None, rileva automaticamente la lingua dal sistema.
    """
    disponibili = lingue_disponibili()
    if lingua is None:
        scelta = risolvi_lingua()
    else:
        codice = normalizza_codice_lingua(lingua)
        scelta = codice if codice in disponibili else LINGUA_DEFAULT
    _LINGUA_ATTIVA.set(scelta)
    return scelta


def configura_lingua_da_cli(argv: Optional[Sequence[str]] = None) -> str:
    """
    Pre-analizza `--lang` dagli argomenti CLI (senza gestire `--help`),
    carica eventuale `APP_LANG` da `.env`, risolve la lingua e la attiva subito
    così da localizzare anche i messaggi di `argparse`.
    """
    load_dotenv()

    pre_parser = argparse.ArgumentParser(add_help=False)
    pre_parser.add_argument("--lang", default=None)
    args_parziali, _ = pre_parser.parse_known_args(
        sys.argv[1:] if argv is None else list(argv)
    )
    lingua = risolvi_lingua(lingua_cli=args_parziali.lang)
    return imposta_lingua(lingua)


def t(chiave: str, **valori: object) -> str:
    """Traduce `chiave` nella lingua attiva corrente."""
    return _TRADUTTORE.traduci(chiave, ottieni_lingua(), **valori)


def t_per_lingua(chiave: str, lingua: str, **valori: object) -> str:
    """Traduce `chiave` esplicitamente nella lingua indicata (es. per singola sezione libro)."""
    return _TRADUTTORE.traduci(chiave, lingua, **valori)
