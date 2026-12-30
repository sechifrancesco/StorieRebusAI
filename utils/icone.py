"""
Gestore delle piccole immagini (figurine) usate dall'Agente Pablo.

Supporta 3 strategie (modalità ibrida didattica) con cache automatica su disco:
  1. Modalità "ai": chiede a Gemini di disegnare una figurina in stile libro
     per bambini, ritaglia automaticamente i margini bianchi in eccesso e rende
     trasparente lo sfondo esterno per la massima leggibilità in stampa.
  2. Modalità "icone": scarica un'icona PNG ad alta risoluzione da Twemoji
     partendo dall'emoji associata all'oggetto (velocissima e gratuita!).
  3. Fallback locale (Pillow): se sei offline o un'icona non è disponibile,
     disegna in locale una piccola figurina colorata per garantire che il libro
     non resti mai con immagini rotte.
"""

from __future__ import annotations

from collections import deque
import hashlib
import io
import os
import re
from pathlib import Path
from typing import Optional

import httpx
from google import genai
from google.genai import types
from PIL import Image, ImageChops, ImageDraw, ImageFont


TWEMOJI_CDN = "https://cdn.jsdelivr.net/gh/twitter/twemoji@14.0.2/assets/72x72/{codepoint}.png"


def _pulisci_slug(testo: str) -> str:
    """Converte una parola in un nome file sicuro (es. 'cappello rosso' -> 'cappello_rosso')."""
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", testo.lower().strip()).strip("_")
    return slug or "oggetto"


def _emoji_a_codepoint(emoji: str) -> Optional[str]:
    """Converte un carattere emoji (es. '🍎') nel codice esadecimale Twemoji ('1f34e')."""
    if not emoji:
        return None
    caratteri = [ord(c) for c in emoji.strip() if ord(c) != 0xFE0F]
    if not caratteri:
        return None
    return "-".join(f"{cp:x}" for cp in caratteri)


def _ritaglia_e_pulisci_sfondo(img: Image.Image, altezza_max: int = 256) -> Image.Image:
    """
    Ritaglia automaticamente lo spazio bianco attorno al soggetto disegnato dall'AI,
    rende trasparente solo lo sfondo bianco esterno (flood-fill dai bordi, preservando
    il bianco interno a nuvole, occhi o finestre) e ridimensiona ad alta definizione.
    """
    rgba = img.convert("RGBA")

    # 1. Trova il rettangolo minimo che contiene il soggetto (escludendo i bordi bianchi)
    rgb = rgba.convert("RGB")
    bianco = Image.new("RGB", rgb.size, (255, 255, 255))
    diff = ImageChops.difference(rgb, bianco).convert("L")
    maschera = diff.point(lambda v: 255 if v > 16 else 0)
    bbox = maschera.getbbox()

    if bbox:
        x0, y0, x1, y1 = bbox
        margine = max(4, int(max(x1 - x0, y1 - y0) * 0.04))
        x0 = max(0, x0 - margine)
        y0 = max(0, y0 - margine)
        x1 = min(rgba.width, x1 + margine)
        y1 = min(rgba.height, y1 + margine)
        rgba = rgba.crop((x0, y0, x1, y1))

    # 2. Ridimensiona ad alta risoluzione mantenendo le proporzioni originali
    scala = min(altezza_max / max(1, rgba.height), int(altezza_max * 1.35) / max(1, rgba.width))
    nuova_w = max(1, int(round(rgba.width * scala)))
    nuova_h = max(1, int(round(rgba.height * scala)))
    rgba = rgba.resize((nuova_w, nuova_h), Image.Resampling.LANCZOS)

    # 3. Flood-fill dai 4 bordi per rimuovere solo lo sfondo bianco esterno
    pix = rgba.load()
    w, h = rgba.size
    visitati = bytearray(w * h)
    coda: deque[tuple[int, int]] = deque()

    def _e_sfondo_chiaro(r: int, g: int, b: int, a: int) -> bool:
        return a < 20 or (r >= 238 and g >= 238 and b >= 238)

    for x in range(w):
        coda.append((x, 0))
        coda.append((x, h - 1))
    for y in range(h):
        coda.append((0, y))
        coda.append((w - 1, y))

    while coda:
        x, y = coda.popleft()
        idx = y * w + x
        if visitati[idx]:
            continue
        visitati[idx] = 1
        r, g, b, a = pix[x, y]
        if _e_sfondo_chiaro(r, g, b, a):
            pix[x, y] = (255, 255, 255, 0)
            if x > 0 and not visitati[idx - 1]:
                coda.append((x - 1, y))
            if x + 1 < w and not visitati[idx + 1]:
                coda.append((x + 1, y))
            if y > 0 and not visitati[idx - w]:
                coda.append((x, y - 1))
            if y + 1 < h and not visitati[idx + w]:
                coda.append((x, y + 1))

    return rgba


class GestoreIcone:
    """Crea, scarica e salva in cache le figurine per l'agente Pablo."""

    def __init__(
        self,
        cartella_cache: Path,
        modalita: str = "icone",
        client: Optional[genai.Client] = None,
        modello_immagini: Optional[str] = None,
    ) -> None:
        self.cartella_cache = Path(cartella_cache)
        self.cartella_cache.mkdir(parents=True, exist_ok=True)
        self.modalita = modalita  # "icone" oppure "ai"
        self.client = client
        self.modello_immagini = modello_immagini or os.getenv(
            "GEMINI_IMAGE_MODEL", "gemini-3.1-flash-image"
        )

    def ottieni_figurina(
        self,
        chiave: str,
        descrizione_visiva: str,
        emoji: str = "",
        consenti_rete: bool = True,
    ) -> Path:
        """
        Restituisce il percorso locale di una figurina PNG ad alta definizione
        pronta per HTML/PDF. Se esiste già nella cache, la riutilizza subito.
        """
        slug = _pulisci_slug(chiave)
        prefisso = "ai_hd" if self.modalita == "ai" else "icona"
        percorso = self.cartella_cache / f"{prefisso}_{slug}.png"

        if percorso.exists():
            return percorso

        # 1. Tentativo con Gemini AI (se richiesta modalità "ai")
        if self.modalita == "ai" and self.client is not None and consenti_rete:
            if self._genera_con_gemini(descrizione_visiva, percorso):
                return percorso

        # 2. Tentativo con Twemoji PNG ad alta risoluzione (se disponibile l'emoji)
        if consenti_rete and emoji:
            if self._scarica_twemoji(emoji, percorso):
                return percorso

        # 3. Fallback locale sempre funzionante (disegno vettoriale con Pillow)
        self._disegna_figurina_locale(slug, percorso)
        return percorso

    def _genera_con_gemini(self, descrizione_visiva: str, destinazione: Path) -> bool:
        """Genera una figurina nitida e grande in stile libro illustrato tramite Gemini."""
        prompt = (
            f"A single bold, large, easy-to-read children's picture-book spot illustration of "
            f"{descrizione_visiva}. The object MUST fill 85-90% of the frame with very little "
            "margin around it. Thick clean dark ink outlines, vibrant cheerful watercolor colors, "
            "centered on a flat pure white background, no ground shadow, no text, no letters, "
            "no border, crisp simple silhouette very legible when printed inline in a storybook."
        )
        try:
            risposta = self.client.models.generate_content(
                model=self.modello_immagini,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_modalities=["IMAGE"],
                ),
            )
            for candidate in getattr(risposta, "candidates", []) or []:
                for part in getattr(candidate.content, "parts", []) or []:
                    inline = getattr(part, "inline_data", None)
                    if inline and getattr(inline, "data", None):
                        with Image.open(io.BytesIO(inline.data)) as img:
                            rifinita = _ritaglia_e_pulisci_sfondo(img, altezza_max=256)
                            rifinita.save(destinazione, format="PNG")
                            return True
        except Exception:
            # In caso di errore di quota/modello, ricadiamo con grazia su Twemoji o fallback locale
            return False
        return False

    def _scarica_twemoji(self, emoji: str, destinazione: Path) -> bool:
        """Scarica l'icona PNG ufficiale Twemoji (72x72) per l'emoji indicata."""
        codepoint = _emoji_a_codepoint(emoji)
        if not codepoint:
            return False
        url = TWEMOJI_CDN.format(codepoint=codepoint)
        try:
            with httpx.Client(timeout=6.0) as http:
                r = http.get(url)
                if r.status_code == 200 and r.content:
                    with Image.open(io.BytesIO(r.content)) as img:
                        img = img.convert("RGBA").resize((128, 128), Image.Resampling.LANCZOS)
                        img.save(destinazione, format="PNG")
                        return True
        except Exception:
            return False
        return False

    def _disegna_figurina_locale(self, slug: str, destinazione: Path) -> None:
        """
        Disegna in locale (100% offline con Pillow) una piccola illustrazione colorata.
        Include forme dedicate per molti oggetti tipici delle favole e un medaglione
        pastello per qualsiasi altro oggetto.
        """
        img = Image.new("RGBA", (128, 128), (255, 255, 255, 0))
        d = ImageDraw.Draw(img)

        chiave = slug.lower()

        if chiave in ("mela", "apple"):
            d.ellipse((24, 34, 104, 114), fill="#ef4444", outline="#991b1b", width=5)
            d.line((64, 36, 72, 16), fill="#78350f", width=6)
            d.ellipse((68, 16, 100, 34), fill="#22c55e", outline="#166534", width=3)
        elif chiave in ("treno", "train"):
            d.rounded_rectangle((14, 44, 108, 92), radius=10, fill="#3b82f6", outline="#1e3a8a", width=5)
            d.rounded_rectangle((64, 20, 102, 46), radius=6, fill="#60a5fa", outline="#1e3a8a", width=4)
            d.rectangle((26, 24, 42, 46), fill="#ef4444", outline="#7f1d1d", width=4)
            d.ellipse((24, 82, 50, 108), fill="#334155", outline="#0f172a", width=4)
            d.ellipse((74, 82, 100, 108), fill="#334155", outline="#0f172a", width=4)
        elif chiave in ("cappello", "hat"):
            d.ellipse((10, 82, 118, 108), fill="#7c3aed", outline="#4c1d95", width=5)
            d.polygon([(34, 88), (44, 28), (84, 28), (94, 88)], fill="#a78bfa", outline="#4c1d95")
            d.line([(34, 88), (44, 28), (84, 28), (94, 88)], fill="#4c1d95", width=5)
            d.rectangle((36, 70, 92, 82), fill="#fbbf24")
        elif chiave in ("gatto", "cat"):
            d.polygon([(26, 56), (34, 18), (56, 40)], fill="#f59e0b", outline="#92400e")
            d.polygon([(102, 56), (94, 18), (72, 40)], fill="#f59e0b", outline="#92400e")
            d.ellipse((22, 34, 106, 112), fill="#f59e0b", outline="#92400e", width=5)
            d.ellipse((44, 58, 56, 70), fill="#1f2937")
            d.ellipse((72, 58, 84, 70), fill="#1f2937")
            d.polygon([(58, 76), (70, 76), (64, 86)], fill="#ec4899")
        elif chiave in ("casa", "house"):
            d.rectangle((26, 56, 102, 112), fill="#fde047", outline="#a16207", width=5)
            d.polygon([(14, 60), (64, 16), (114, 60)], fill="#ef4444", outline="#991b1b")
            d.rectangle((54, 78, 74, 112), fill="#92400e")
            d.rectangle((36, 66, 50, 80), fill="#38bdf8", outline="#0369a1", width=3)
            d.rectangle((78, 66, 92, 80), fill="#38bdf8", outline="#0369a1", width=3)
        elif chiave in ("sedia", "chair"):
            d.rectangle((34, 18, 46, 110), fill="#b45309", outline="#78350f", width=3)
            d.rectangle((34, 62, 94, 74), fill="#d97706", outline="#78350f", width=3)
            d.rectangle((82, 74, 94, 110), fill="#b45309", outline="#78350f", width=3)
            d.rectangle((34, 24, 90, 46), fill="#f59e0b", outline="#78350f", width=3)
        elif chiave in ("chiave", "key"):
            d.ellipse((16, 40, 62, 86), fill="#facc15", outline="#a16207", width=5)
            d.ellipse((30, 54, 48, 72), fill=(255, 255, 255, 0), outline="#a16207", width=4)
            d.rectangle((58, 58, 112, 70), fill="#facc15", outline="#a16207", width=4)
            d.rectangle((88, 70, 98, 86), fill="#facc15", outline="#a16207", width=4)
            d.rectangle((102, 70, 112, 82), fill="#facc15", outline="#a16207", width=4)
        elif chiave in ("bicicletta", "bicycle", "bici"):
            d.ellipse((12, 66, 54, 108), outline="#1e293b", width=6)
            d.ellipse((74, 66, 116, 108), outline="#1e293b", width=6)
            d.line([(33, 87), (60, 54), (95, 87), (58, 87), (33, 87)], fill="#0284c7", width=6)
            d.line([(60, 54), (58, 87)], fill="#0284c7", width=5)
            d.line([(82, 42), (95, 87)], fill="#0284c7", width=5)
            d.line([(74, 42), (92, 42)], fill="#ef4444", width=6)
        elif chiave in ("ombrello", "umbrella"):
            d.pieslice((14, 18, 114, 114), start=180, end=360, fill="#ec4899", outline="#9d174d", width=5)
            d.line([(64, 66), (64, 104)], fill="#78350f", width=6)
            d.arc((64, 92, 86, 114), start=0, end=180, fill="#78350f", width=6)
        elif chiave in ("nuvola", "cloud"):
            d.ellipse((20, 54, 66, 96), fill="#bae6fd", outline="#0284c7", width=4)
            d.ellipse((44, 34, 92, 86), fill="#e0f2fe", outline="#0284c7", width=4)
            d.ellipse((68, 52, 112, 96), fill="#bae6fd", outline="#0284c7", width=4)
            d.rectangle((36, 70, 96, 96), fill="#e0f2fe")
            d.line([(34, 96), (96, 96)], fill="#0284c7", width=4)
        elif chiave in ("stella", "star"):
            punti = [
                (64, 12), (78, 46), (114, 48), (86, 72), (96, 108),
                (64, 88), (32, 108), (42, 72), (14, 48), (50, 46),
            ]
            d.polygon(punti, fill="#fde047", outline="#ca8a04")
            d.line(punti + [punti[0]], fill="#ca8a04", width=4)
        elif chiave in ("luna", "moon"):
            d.ellipse((24, 18, 108, 108), fill="#fde047", outline="#ca8a04", width=5)
            d.ellipse((54, 14, 118, 92), fill=(255, 255, 255, 0))
            d.arc((24, 18, 108, 108), start=65, end=295, fill="#ca8a04", width=5)
        elif chiave in ("libro", "book"):
            d.rounded_rectangle((18, 28, 64, 102), radius=6, fill="#fef3c7", outline="#92400e", width=5)
            d.rounded_rectangle((64, 28, 110, 102), radius=6, fill="#fef3c7", outline="#92400e", width=5)
            for y in (46, 62, 78):
                d.line((28, y, 54, y), fill="#b45309", width=3)
                d.line((74, y, 100, y), fill="#b45309", width=3)
        else:
            palette = ["#f97316", "#06b6d4", "#8b5cf6", "#10b981", "#ec4899", "#eab308"]
            indice = int(hashlib.md5(chiave.encode("utf-8")).hexdigest(), 16) % len(palette)
            colore = palette[indice]
            d.rounded_rectangle((12, 18, 116, 110), radius=24, fill=colore, outline="#1e293b", width=5)
            iniziale = chiave[:2].upper()
            font = ImageFont.load_default()
            d.text((48, 52), iniziale, fill="#ffffff", font=font)

        img.save(destinazione, format="PNG")
