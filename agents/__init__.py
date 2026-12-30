"""
Pacchetto degli agenti Gemini (Gianni, Wilson e Pablo).
"""

from .base import AgenteBase, crea_client_gemini, console
from .gianni import AgenteGianni
from .wilson import AgenteWilson
from .pablo import AgentePablo

__all__ = [
    "AgenteBase",
    "crea_client_gemini",
    "console",
    "AgenteGianni",
    "AgenteWilson",
    "AgentePablo",
]
