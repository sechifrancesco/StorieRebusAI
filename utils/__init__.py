"""
Support modules for generating illustrations and laying out HTML/PDF books.
"""

from .icone import IconManager
from .pdf_builder import BookSection, GlossaryEntry, build_html_and_pdf_book

__all__ = [
    "IconManager",
    "BookSection",
    "GlossaryEntry",
    "build_html_and_pdf_book",
]
