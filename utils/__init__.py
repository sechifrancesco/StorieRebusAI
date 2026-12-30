"""
Moduli di supporto per la generazione delle figurine e l'impaginazione HTML/PDF.
"""

from .icone import GestoreIcone
from .pdf_builder import SezioneLibro, costruisci_libro_html_e_pdf

__all__ = ["GestoreIcone", "SezioneLibro", "costruisci_libro_html_e_pdf"]
