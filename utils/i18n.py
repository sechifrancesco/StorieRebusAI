"""Catalogo centralizzato delle stringhe utente in italiano e inglese."""

from __future__ import annotations

from typing import Dict


_ITALIANO: Dict[str, str] = {
    "app_title": "I Tre Agenti Gemini: Gianni, Wilson e Pablo",
    "app_subtitle": "Un piccolo laboratorio didattico di collaborazione multi-agente in Python.",
    "cli_description": "I Tre Agenti Gemini (Gianni, Wilson e Pablo): da una foto a un libro illustrato.",
    "foto_help": "Percorso della fotografia da passare all'agente Gianni.",
    "immagini_help": "Come Pablo procura le figurine: 'icone' (veloci/Twemoji) oppure 'ai' (disegnate da Gemini).",
    "libro_help": "Quale versione impaginare nel libro illustrato (default: bilingue).",
    "output_help": "Cartella in cui salvare il libro HTML, il PDF e le figurine (default: output).",
    "veloce_help": "Disattiva le brevi pause narrative tra un messaggio e l'altro.",
    "lang_help": "Lingua dell'interfaccia utente: 'it' oppure 'en' (default: it).",
    "config_required": "Configurazione richiesta",
    "intro": "I nostri protagonisti entrano in scena:",
    "completed": "Avventura completata con successo!",
    "end_story": "Fine della storia",
    "pdf_path": "Libro PDF stampabile",
    "html_path": "Versione HTML",
    "demo_description": "Demo offline dei tre agenti (Gianni, Wilson e Pablo).",
    "demo_output_help": "Cartella in cui salvare il libro della demo (default: output_demo).",
    "demo_title": "Modalità Demo Offline — Gianni, Wilson e Pablo",
    "demo_subtitle": "Simula l'intera collaborazione senza chiamare le API di Gemini.",
    "demo_end": "Fine della demo",
    "demo_completed": "Demo completata con successo!",
    "demo_pdf": "Libro PDF demo",
    "demo_italian": "Versione Italiana — scritta da Gianni",
    "demo_english": "English Version — translated by Wilson",
    "agent": "Agente",
    "mission": "Missione",
    "agent_prefix": "L'agente",
    "bow": "si inchina al pubblico: il suo ruolo è '{ruolo}'.",
    "missing_key": (
        "Chiave GEMINI_API_KEY mancante!\n"
        "1. Copia il file '.env.example' in '.env'\n"
        "2. Inserisci la tua chiave API di Google AI Studio "
        "(https://aistudio.google.com/apikey)\n"
        "3. Rilancia il programma (oppure esegui 'python demo.py' per una simulazione offline)."
    ),
    "gianni_role": "Scrittore di favole in stile Gianni Rodari",
    "gianni_mission": "inventare una favola in stile Gianni Rodari (max {max} parole) partendo da una foto.",
    "photo_missing": "Non trovo la fotografia richiesta: {path}",
    "gianni_client_missing": "Client Gemini non configurato per l'agente Gianni.",
    "gianni_observing": "sta osservando con grande curiosità la fotografia '{name}'...",
    "gianni_writing": "sta eseguendo con coraggio l'operazione di scrittura creativa in stile Gianni Rodari...",
    "gianni_shortening": "si accorge di aver scritto {count} parole e sta accorciando con grazia il racconto per restare sotto le {max} parole...",
    "gianni_finished": "ha posato la penna con orgoglio! La favola '{title}' conta {count} parole.",
    "gianni_result": "Favola di Gianni ({count} parole)",
    "wilson_role": "Traduttore creativo italiano -> inglese",
    "wilson_mission": "tradurre la favola in inglese preservandone la fantasia e il ritmo.",
    "wilson_received": "ha ricevuto il racconto '{title}' dall'agente Gianni...",
    "wilson_client_missing": "Client Gemini non configurato per l'agente Wilson.",
    "wilson_translating": "sta eseguendo con coraggio la traduzione in inglese, scegliendo le parole più musicali...",
    "wilson_finished": "ha completato la traduzione con successo! Nuovo titolo: '{title}'.",
    "wilson_result": "Traduzione di Wilson ({count} parole)",
    "pablo_role": "Illustratore di libri per bambini e impaginatore PDF",
    "pablo_mission": "sostituire i nomi comuni di oggetti con piccole immagini e impaginare il libro stampabile.",
    "pablo_client_missing": "Client Gemini non configurato per l'agente Pablo.",
    "pablo_searching": "sta cercando con lente d'ingrandimento tutti i nomi comuni di oggetti nel testo {lang}...",
    "pablo_found": "ha scovato {count} oggetti da illustrare ({names})!",
    "pablo_painting": "sta dipingendo con coraggio le figurine in modalità '{mode}'...",
    "pablo_result": "Libro Illustrato creato da Pablo",
    "pablo_pdf": "PDF stampabile",
    "pablo_html": "HTML didattico",
    "pablo_cache": "Figurine cache",
    "pablo_layout": "sta impaginando con cura le pagine del libro illustrato in HTML e PDF stampabile...",
    "pablo_signed": "ha firmato l'opera con il pennello! Inserite {count} figurine nel libro stampabile.",
    "demo_gianni_imagining": "sta eseguendo con coraggio l'operazione di immaginazione (demo offline)...",
    "demo_wilson_bridge": "sta attraversando con coraggio il ponte delle lingue (demo offline)...",
    "italian": "italiano",
    "english": "inglese",
    "italian_version": "Versione Italiana — scritta da Gianni",
    "english_version": "English Version — translated by Wilson",
    "html_photo_alt": "Fotografia di partenza",
    "html_photo_caption": "La fotografia che ha ispirato la favola di Gianni",
    "picture_glossary": "Legenda delle figurine",
    "pdf_title": "Il Libro Illustrato di Gianni, Wilson e Pablo",
    "pdf_author": "Agenti Gemini (Gianni, Wilson, Pablo)",
    "pdf_credit": "Scritto da Gianni · Tradotto da Wilson · Illustrato da Pablo",
}

_ENGLISH: Dict[str, str] = {
    "app_title": "The Three Gemini Agents: Gianni, Wilson and Pablo",
    "app_subtitle": "A small educational lab for multi-agent collaboration in Python.",
    "cli_description": "The Three Gemini Agents (Gianni, Wilson and Pablo): from a photo to an illustrated book.",
    "foto_help": "Path of the photograph to pass to the Gianni agent.",
    "immagini_help": "How Pablo obtains illustrations: 'icone' (fast/Twemoji) or 'ai' (drawn by Gemini).",
    "libro_help": "Which version to lay out in the illustrated book (default: bilingual).",
    "output_help": "Folder where to save the HTML book, PDF and illustrations (default: output).",
    "veloce_help": "Disable the short narrative pauses between messages.",
    "lang_help": "User interface language: 'it' or 'en' (default: it).",
    "config_required": "Configuration required",
    "intro": "Our protagonists enter the scene:",
    "completed": "Adventure completed successfully!",
    "end_story": "End of the story",
    "pdf_path": "Printable PDF book",
    "html_path": "HTML version",
    "demo_description": "Offline demo of the three agents (Gianni, Wilson and Pablo).",
    "demo_output_help": "Folder where to save the demo book (default: output_demo).",
    "demo_title": "Offline Demo Mode — Gianni, Wilson and Pablo",
    "demo_subtitle": "Simulates the entire collaboration without calling Gemini APIs.",
    "demo_end": "End of demo",
    "demo_completed": "Demo completed successfully!",
    "demo_pdf": "Demo PDF book",
    "demo_italian": "Italian Version — written by Gianni",
    "demo_english": "English Version — translated by Wilson",
    "agent": "Agent",
    "mission": "Mission",
    "agent_prefix": "Agent",
    "bow": "bows to the audience: their role is '{ruolo}'.",
    "missing_key": (
        "Missing GEMINI_API_KEY!\n"
        "1. Copy '.env.example' to '.env'\n"
        "2. Add your Google AI Studio API key "
        "(https://aistudio.google.com/apikey)\n"
        "3. Run the program again (or run 'python demo.py' for an offline simulation)."
    ),
    "gianni_role": "Fairy-tale writer in the style of Gianni Rodari",
    "gianni_mission": "invent a fairy tale in the style of Gianni Rodari (max {max} words) from a photo.",
    "photo_missing": "I cannot find the requested photograph: {path}",
    "gianni_client_missing": "Gemini client is not configured for the Gianni agent.",
    "gianni_observing": "is observing the photograph '{name}' with great curiosity...",
    "gianni_writing": "is bravely performing the creative writing operation in the style of Gianni Rodari...",
    "gianni_shortening": "noticed it wrote {count} words and is gracefully shortening the tale to stay below {max} words...",
    "gianni_finished": "proudly put down the pen! The tale '{title}' has {count} words.",
    "gianni_result": "Gianni's Tale ({count} words)",
    "wilson_role": "Creative translator Italian -> English",
    "wilson_mission": "translate the tale into English while preserving its imagination and rhythm.",
    "wilson_received": "received the tale '{title}' from the Gianni agent...",
    "wilson_client_missing": "Gemini client is not configured for the Wilson agent.",
    "wilson_translating": "is bravely translating into English, choosing the most musical words...",
    "wilson_finished": "completed the translation successfully! New title: '{title}'.",
    "wilson_result": "Wilson's Translation ({count} words)",
    "pablo_role": "Children's book illustrator and PDF layout designer",
    "pablo_mission": "replace common object names with small images and lay out the printable book.",
    "pablo_client_missing": "Gemini client is not configured for the Pablo agent.",
    "pablo_searching": "is searching with a magnifying glass for every common object name in the {lang} text...",
    "pablo_found": "found {count} objects to illustrate ({names})!",
    "pablo_painting": "is bravely painting the illustrations in '{mode}' mode...",
    "pablo_result": "Illustrated Book Created by Pablo",
    "pablo_pdf": "Printable PDF",
    "pablo_html": "Educational HTML",
    "pablo_cache": "Cached illustrations",
    "pablo_layout": "is carefully laying out the illustrated book pages in printable HTML and PDF...",
    "pablo_signed": "signed the work with the brush! Inserted {count} illustrations into the printable book.",
    "demo_gianni_imagining": "is bravely performing the imagination operation (offline demo)...",
    "demo_wilson_bridge": "is bravely crossing the bridge between languages (offline demo)...",
    "italian": "Italian",
    "english": "English",
    "italian_version": "Italian Version — written by Gianni",
    "english_version": "English Version — translated by Wilson",
    "html_photo_alt": "Starting photograph",
    "html_photo_caption": "The photograph that inspired Gianni's tale",
    "picture_glossary": "Picture Glossary",
    "pdf_title": "Gianni, Wilson and Pablo's Illustrated Book",
    "pdf_author": "Gemini Agents (Gianni, Wilson, Pablo)",
    "pdf_credit": "Written by Gianni · Translated by Wilson · Illustrated by Pablo",
}

_LINGUA = "it"


def imposta_lingua(lingua: str) -> None:
    global _LINGUA
    _LINGUA = lingua if lingua in ("it", "en") else "it"


def t(chave: str, **valori: object) -> str:
    catalogo = _ITALIANO if _LINGUA == "it" else _ENGLISH
    testo = catalogo.get(chave, _ITALIANO.get(chave, chave))
    return testo.format(**valori)
