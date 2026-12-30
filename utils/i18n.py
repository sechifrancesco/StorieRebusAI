"""
Localization (i18n) system based on external JSON catalogs (`locales/*.json`)
with cross-platform automatic operating system language detection.

Precedence order for selecting the UI language:
  1. Explicit CLI argument (`--lang it` / `--lang en`)
  2. `APP_LANG` environment variable (also supported via `.env`)
  3. Operating system language:
     - POSIX variables (`LC_ALL`, `LC_MESSAGES`, `LANG`, `LANGUAGE`)
     - Native Windows API (`GetUserDefaultLocaleName`) on Win32
     - `locale.getlocale()` (cross-platform)
     - macOS preferences (`AppleLanguages`) on Darwin as a last resort
  4. Default fallback language (`"it"`)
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


DEFAULT_LANGUAGE = "it"
LOCALES_DIR = Path(__file__).resolve().parent.parent / "locales"

# Fallback mapping for full English language names sometimes returned by locale.getlocale() on Windows CRT
_OS_LANGUAGE_NAMES: Dict[str, str] = {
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

_ACTIVE_LANGUAGE: ContextVar[str] = ContextVar("storierebus_language", default=DEFAULT_LANGUAGE)


def normalize_language_code(value: Optional[str]) -> Optional[str]:
    """
    Normalize a language or locale identifier to a 2-letter ISO 639-1 code.

    Examples:
      - 'it_IT.UTF-8'           -> 'it'
      - 'en-US'                 -> 'en'
      - 'Italian_Italy'         -> 'it'
      - 'English_United States' -> 'en'
      - 'C' / 'POSIX' / ''      -> None
    """
    if not value:
        return None

    cleaned = value.strip()
    if not cleaned:
        return None

    # Strip encoding (.UTF-8) and modifiers (@euro)
    cleaned = cleaned.split(".", 1)[0].split("@", 1)[0].strip()
    if not cleaned or cleaned.upper() in ("C", "POSIX"):
        return None

    first_token = re.split(r"[-_]", cleaned, maxsplit=1)[0].strip().lower()
    if not first_token:
        return None

    if first_token in _OS_LANGUAGE_NAMES:
        return _OS_LANGUAGE_NAMES[first_token]

    if len(first_token) == 2 and first_token.isalpha():
        return first_token

    return None


def _get_windows_native_locale() -> Optional[str]:
    """Query the Win32 GetUserDefaultLocaleName API (e.g. 'it-IT', 'en-US')."""
    if sys.platform != "win32":
        return None
    try:
        # LOCALE_NAME_MAX_LENGTH in winnls.h is 85
        buffer = ctypes.create_unicode_buffer(85)
        windll = getattr(ctypes, "windll", None)
        if windll is None:
            return None
        length = windll.kernel32.GetUserDefaultLocaleName(buffer, len(buffer))
        if length > 0 and buffer.value:
            return buffer.value
    except Exception:
        return None
    return None


def _get_macos_native_languages() -> List[str]:
    """Read macOS preferred languages via `defaults` when POSIX variables are absent."""
    if sys.platform != "darwin":
        return []
    try:
        result = subprocess.run(
            ["defaults", "read", "-g", "AppleLanguages"],
            capture_output=True,
            text=True,
            timeout=0.5,
            check=False,
        )
        if result.returncode == 0 and result.stdout:
            return [
                g1 or g2
                for g1, g2 in re.findall(
                    r'"([^"]+)"|([A-Za-z]{2,}(?:[-_][A-Za-z0-9]+)*)',
                    result.stdout,
                )
                if g1 or g2
            ]
    except Exception:
        return []
    return []


def _collect_system_language_candidates(env: Mapping[str, str]) -> List[str]:
    """Collect candidate language tags from the environment and OS in priority order."""
    candidates: List[str] = []

    # 1. Project-specific override variable
    app_lang = env.get("APP_LANG")
    if app_lang:
        candidates.append(app_lang)

    # 2. Standard POSIX variables (also respected on Git Bash / WSL / macOS / Linux / CI)
    for env_var in ("LC_ALL", "LC_MESSAGES", "LANG"):
        env_value = env.get(env_var)
        if env_value:
            candidates.append(env_value)

    language_list = env.get("LANGUAGE")
    if language_list:
        candidates.extend(part for part in language_list.split(":") if part.strip())

    # 3. Native Windows API (returns BCP-47 tags such as 'it-IT' or 'en-US')
    win_locale = _get_windows_native_locale()
    if win_locale:
        candidates.append(win_locale)

    # 4. Standard `locale` module (cross-platform)
    try:
        loc, _ = locale.getlocale()
        if loc:
            candidates.append(loc)
    except Exception:
        pass

    # 5. macOS fallback for processes launched outside a POSIX shell (e.g. Finder/IDE)
    if sys.platform == "darwin" and not any(normalize_language_code(c) for c in candidates):
        candidates.extend(_get_macos_native_languages())

    return candidates


class Translator:
    """Manages loading JSON catalogs and resolving localized strings."""

    def __init__(
        self,
        locales_dir: Path = LOCALES_DIR,
        default_language: str = DEFAULT_LANGUAGE,
    ) -> None:
        self.locales_dir = Path(locales_dir)
        self.default_language = default_language
        self._cache: Dict[str, Dict[str, str]] = {}

    def available_languages(self) -> Tuple[str, ...]:
        """Return sorted language codes available in the locales directory."""
        if not self.locales_dir.exists():
            return (self.default_language,)
        codes = sorted(p.stem.lower() for p in self.locales_dir.glob("*.json") if p.is_file())
        return tuple(codes) if codes else (self.default_language,)

    def load_catalog(self, language: str) -> Dict[str, str]:
        """Load and cache the JSON dictionary for the requested language."""
        code = normalize_language_code(language) or self.default_language
        if code not in self._cache:
            path = self.locales_dir / f"{code}.json"
            if path.exists():
                data = json.loads(path.read_text(encoding="utf-8"))
                self._cache[code] = {str(k): str(v) for k, v in data.items()}
            else:
                self._cache[code] = {}
        return self._cache[code]

    def translate(self, key: str, language: str, **values: object) -> str:
        """Return the translated string, falling back to `default_language` and then `key`."""
        catalog = self.load_catalog(language)
        text = catalog.get(key)
        if text is None:
            text = self.load_catalog(self.default_language).get(key, key)
        return text.format(**values) if values else text

    def resolve_language(
        self,
        cli_language: Optional[str] = None,
        env: Optional[Mapping[str, str]] = None,
    ) -> str:
        """
        Determine the final language using: CLI > APP_LANG > OS locale > default_language.
        """
        available = self.available_languages()

        # 1. Explicit CLI selection
        cli_code = normalize_language_code(cli_language)
        if cli_code and cli_code in available:
            return cli_code

        # 2-3. Environment and operating system
        environment = os.environ if env is None else env
        for candidate in _collect_system_language_candidates(environment):
            code = normalize_language_code(candidate)
            if code and code in available:
                return code

        # 4. Default fallback
        if self.default_language in available:
            return self.default_language
        return available[0]


_TRANSLATOR = Translator()


def available_languages() -> Tuple[str, ...]:
    """Return the sorted list of languages available in `locales/*.json`."""
    return _TRANSLATOR.available_languages()


def detect_system_language(
    available: Optional[Collection[str]] = None,
    env: Optional[Mapping[str, str]] = None,
) -> str:
    """Detect the operating system language and map it to a supported language."""
    supported = tuple(available) if available is not None else available_languages()
    environment = os.environ if env is None else env
    for candidate in _collect_system_language_candidates(environment):
        code = normalize_language_code(candidate)
        if code and code in supported:
            return code
    return DEFAULT_LANGUAGE if DEFAULT_LANGUAGE in supported else supported[0]


def resolve_language(
    cli_language: Optional[str] = None,
    env: Optional[Mapping[str, str]] = None,
) -> str:
    """Resolve the active language following CLI > APP_LANG > OS > default precedence."""
    return _TRANSLATOR.resolve_language(cli_language=cli_language, env=env)


def get_language() -> str:
    """Return the active language in the current context."""
    return _ACTIVE_LANGUAGE.get()


def set_language(language: Optional[str]) -> str:
    """
    Set the active language in the current context.
    If `language` is None, automatically detect the language from the system.
    """
    available = available_languages()
    if language is None:
        selected = resolve_language()
    else:
        code = normalize_language_code(language)
        selected = code if code in available else DEFAULT_LANGUAGE
    _ACTIVE_LANGUAGE.set(selected)
    return selected


def configure_language_from_cli(argv: Optional[Sequence[str]] = None) -> str:
    """
    Pre-parse `--lang` from CLI arguments (without handling `--help`),
    load optional `APP_LANG` from `.env`, resolve the language, and activate it
    immediately so `argparse` help messages are localized too.
    """
    load_dotenv()

    pre_parser = argparse.ArgumentParser(add_help=False)
    pre_parser.add_argument("--lang", default=None)
    partial_args, _ = pre_parser.parse_known_args(
        sys.argv[1:] if argv is None else list(argv)
    )
    language = resolve_language(cli_language=partial_args.lang)
    return set_language(language)


def t(key: str, **values: object) -> str:
    """Translate `key` into the currently active language."""
    return _TRANSLATOR.translate(key, get_language(), **values)


def t_for_language(key: str, language: str, **values: object) -> str:
    """Translate `key` explicitly into the given language (e.g. per book section)."""
    return _TRANSLATOR.translate(key, language, **values)
