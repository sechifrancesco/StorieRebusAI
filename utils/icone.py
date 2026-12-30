"""
Small illustration (picture icon) manager used by Agent Pablo.

Supports 3 strategies (educational hybrid mode) with automatic disk caching:
  1. "ai" mode: asks Gemini to draw a children's picture-book spot illustration,
     automatically crops excess white margins, and makes the outer background
     transparent for crisp print readability.
  2. "icone" mode: downloads a high-resolution PNG icon from Twemoji based on
     the emoji associated with the object (fast and free).
  3. Local fallback (Pillow): if offline or an icon is unavailable, draws a
     colorful local illustration so the book never has broken images.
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


def _sanitize_slug(text: str) -> str:
    """Convert a word into a filesystem-safe slug (e.g. 'red hat' -> 'red_hat')."""
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", text.lower().strip()).strip("_")
    return slug or "object"


def _emoji_to_codepoint(emoji: str) -> Optional[str]:
    """Convert an emoji character (e.g. '🍎') into its Twemoji hex codepoint ('1f34e')."""
    if not emoji:
        return None
    codepoints = [ord(ch) for ch in emoji.strip() if ord(ch) != 0xFE0F]
    if not codepoints:
        return None
    return "-".join(f"{cp:x}" for cp in codepoints)


def _crop_and_clean_background(img: Image.Image, max_height: int = 256) -> Image.Image:
    """
    Automatically crop whitespace around an AI-drawn subject, make only the outer
    white background transparent (edge flood-fill preserving internal whites such as
    clouds, eyes, or windows), and resize to high resolution.
    """
    rgba = img.convert("RGBA")

    # 1. Find the tight bounding box containing the subject (excluding white borders)
    rgb = rgba.convert("RGB")
    white = Image.new("RGB", rgb.size, (255, 255, 255))
    diff = ImageChops.difference(rgb, white).convert("L")
    mask = diff.point(lambda value: 255 if value > 16 else 0)
    bbox = mask.getbbox()

    if bbox:
        x0, y0, x1, y1 = bbox
        margin = max(4, int(max(x1 - x0, y1 - y0) * 0.04))
        x0 = max(0, x0 - margin)
        y0 = max(0, y0 - margin)
        x1 = min(rgba.width, x1 + margin)
        y1 = min(rgba.height, y1 + margin)
        rgba = rgba.crop((x0, y0, x1, y1))

    # 2. Resize to high resolution while preserving the original aspect ratio
    scale = min(max_height / max(1, rgba.height), int(max_height * 1.35) / max(1, rgba.width))
    new_width = max(1, int(round(rgba.width * scale)))
    new_height = max(1, int(round(rgba.height * scale)))
    rgba = rgba.resize((new_width, new_height), Image.Resampling.LANCZOS)

    # 3. Flood-fill from all 4 borders to remove only the outer white background
    pixels = rgba.load()
    width, height = rgba.size
    visited = bytearray(width * height)
    queue: deque[tuple[int, int]] = deque()

    def _is_light_background(r: int, g: int, b: int, a: int) -> bool:
        return a < 20 or (r >= 238 and g >= 238 and b >= 238)

    for x in range(width):
        queue.append((x, 0))
        queue.append((x, height - 1))
    for y in range(height):
        queue.append((0, y))
        queue.append((width - 1, y))

    while queue:
        x, y = queue.popleft()
        idx = y * width + x
        if visited[idx]:
            continue
        visited[idx] = 1
        r, g, b, a = pixels[x, y]
        if _is_light_background(r, g, b, a):
            pixels[x, y] = (255, 255, 255, 0)
            if x > 0 and not visited[idx - 1]:
                queue.append((x - 1, y))
            if x + 1 < width and not visited[idx + 1]:
                queue.append((x + 1, y))
            if y > 0 and not visited[idx - width]:
                queue.append((x, y - 1))
            if y + 1 < height and not visited[idx + width]:
                queue.append((x, y + 1))

    return rgba


class IconManager:
    """Creates, downloads, and caches small illustrations for Agent Pablo."""

    def __init__(
        self,
        cache_dir: Path,
        mode: str = "icone",
        client: Optional[genai.Client] = None,
        image_model: Optional[str] = None,
    ) -> None:
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.mode = mode  # "icone" or "ai"
        self.client = client
        self.image_model = image_model or os.getenv(
            "GEMINI_IMAGE_MODEL", "gemini-3.1-flash-image"
        )

    def get_illustration(
        self,
        key: str,
        visual_description: str,
        emoji: str = "",
        allow_network: bool = True,
    ) -> Path:
        """
        Return the local path of a high-resolution PNG illustration ready for HTML/PDF.
        If it already exists in the cache, reuse it immediately.
        """
        slug = _sanitize_slug(key)
        prefix = "ai_hd" if self.mode == "ai" else "icona"
        path = self.cache_dir / f"{prefix}_{slug}.png"

        if path.exists():
            return path

        # 1. Try Gemini AI generation (when "ai" mode is requested)
        if self.mode == "ai" and self.client is not None and allow_network:
            if self._generate_with_gemini(visual_description, path):
                return path

        # 2. Try high-resolution Twemoji PNG download (when an emoji is provided)
        if allow_network and emoji:
            if self._download_twemoji(emoji, path):
                return path

        # 3. Always-available local fallback (vector-style drawing with Pillow)
        self._draw_local_illustration(slug, path)
        return path

    def _generate_with_gemini(self, visual_description: str, destination: Path) -> bool:
        """Generate a crisp, large picture-book spot illustration via Gemini."""
        prompt = (
            f"A single bold, large, easy-to-read children's picture-book spot illustration of "
            f"{visual_description}. The object MUST fill 85-90% of the frame with very little "
            "margin around it. Thick clean dark ink outlines, vibrant cheerful watercolor colors, "
            "centered on a flat pure white background, no ground shadow, no text, no letters, "
            "no border, crisp simple silhouette very legible when printed inline in a storybook."
        )
        try:
            response = self.client.models.generate_content(
                model=self.image_model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_modalities=["IMAGE"],
                ),
            )
            for candidate in getattr(response, "candidates", []) or []:
                for part in getattr(candidate.content, "parts", []) or []:
                    inline = getattr(part, "inline_data", None)
                    if inline and getattr(inline, "data", None):
                        with Image.open(io.BytesIO(inline.data)) as img:
                            refined = _crop_and_clean_background(img, max_height=256)
                            refined.save(destination, format="PNG")
                            return True
        except Exception:
            # On quota or model errors, gracefully fall back to Twemoji or local drawing
            return False
        return False

    def _download_twemoji(self, emoji: str, destination: Path) -> bool:
        """Download the official Twemoji PNG icon (72x72) for the given emoji."""
        codepoint = _emoji_to_codepoint(emoji)
        if not codepoint:
            return False
        url = TWEMOJI_CDN.format(codepoint=codepoint)
        try:
            with httpx.Client(timeout=6.0) as http:
                response = http.get(url)
                if response.status_code == 200 and response.content:
                    with Image.open(io.BytesIO(response.content)) as img:
                        img = img.convert("RGBA").resize((128, 128), Image.Resampling.LANCZOS)
                        img.save(destination, format="PNG")
                        return True
        except Exception:
            return False
        return False

    def _draw_local_illustration(self, slug: str, destination: Path) -> None:
        """
        Draw a small colorful illustration locally (100% offline with Pillow).
        Includes dedicated shapes for common fairy-tale objects and a pastel
        badge fallback for any other object.
        """
        img = Image.new("RGBA", (128, 128), (255, 255, 255, 0))
        draw = ImageDraw.Draw(img)

        key = slug.lower()

        if key in ("mela", "apple"):
            draw.ellipse((24, 34, 104, 114), fill="#ef4444", outline="#991b1b", width=5)
            draw.line((64, 36, 72, 16), fill="#78350f", width=6)
            draw.ellipse((68, 16, 100, 34), fill="#22c55e", outline="#166534", width=3)
        elif key in ("treno", "train"):
            draw.rounded_rectangle((14, 44, 108, 92), radius=10, fill="#3b82f6", outline="#1e3a8a", width=5)
            draw.rounded_rectangle((64, 20, 102, 46), radius=6, fill="#60a5fa", outline="#1e3a8a", width=4)
            draw.rectangle((26, 24, 42, 46), fill="#ef4444", outline="#7f1d1d", width=4)
            draw.ellipse((24, 82, 50, 108), fill="#334155", outline="#0f172a", width=4)
            draw.ellipse((74, 82, 100, 108), fill="#334155", outline="#0f172a", width=4)
        elif key in ("cappello", "hat"):
            draw.ellipse((10, 82, 118, 108), fill="#7c3aed", outline="#4c1d95", width=5)
            draw.polygon([(34, 88), (44, 28), (84, 28), (94, 88)], fill="#a78bfa", outline="#4c1d95")
            draw.line([(34, 88), (44, 28), (84, 28), (94, 88)], fill="#4c1d95", width=5)
            draw.rectangle((36, 70, 92, 82), fill="#fbbf24")
        elif key in ("gatto", "cat"):
            draw.polygon([(26, 56), (34, 18), (56, 40)], fill="#f59e0b", outline="#92400e")
            draw.polygon([(102, 56), (94, 18), (72, 40)], fill="#f59e0b", outline="#92400e")
            draw.ellipse((22, 34, 106, 112), fill="#f59e0b", outline="#92400e", width=5)
            draw.ellipse((44, 58, 56, 70), fill="#1f2937")
            draw.ellipse((72, 58, 84, 70), fill="#1f2937")
            draw.polygon([(58, 76), (70, 76), (64, 86)], fill="#ec4899")
        elif key in ("casa", "house"):
            draw.rectangle((26, 56, 102, 112), fill="#fde047", outline="#a16207", width=5)
            draw.polygon([(14, 60), (64, 16), (114, 60)], fill="#ef4444", outline="#991b1b")
            draw.rectangle((54, 78, 74, 112), fill="#92400e")
            draw.rectangle((36, 66, 50, 80), fill="#38bdf8", outline="#0369a1", width=3)
            draw.rectangle((78, 66, 92, 80), fill="#38bdf8", outline="#0369a1", width=3)
        elif key in ("sedia", "chair"):
            draw.rectangle((34, 18, 46, 110), fill="#b45309", outline="#78350f", width=3)
            draw.rectangle((34, 62, 94, 74), fill="#d97706", outline="#78350f", width=3)
            draw.rectangle((82, 74, 94, 110), fill="#b45309", outline="#78350f", width=3)
            draw.rectangle((34, 24, 90, 46), fill="#f59e0b", outline="#78350f", width=3)
        elif key in ("chiave", "key"):
            draw.ellipse((16, 40, 62, 86), fill="#facc15", outline="#a16207", width=5)
            draw.ellipse((30, 54, 48, 72), fill=(255, 255, 255, 0), outline="#a16207", width=4)
            draw.rectangle((58, 58, 112, 70), fill="#facc15", outline="#a16207", width=4)
            draw.rectangle((88, 70, 98, 86), fill="#facc15", outline="#a16207", width=4)
            draw.rectangle((102, 70, 112, 82), fill="#facc15", outline="#a16207", width=4)
        elif key in ("bicicletta", "bicycle", "bici"):
            draw.ellipse((12, 66, 54, 108), outline="#1e293b", width=6)
            draw.ellipse((74, 66, 116, 108), outline="#1e293b", width=6)
            draw.line([(33, 87), (60, 54), (95, 87), (58, 87), (33, 87)], fill="#0284c7", width=6)
            draw.line([(60, 54), (58, 87)], fill="#0284c7", width=5)
            draw.line([(82, 42), (95, 87)], fill="#0284c7", width=5)
            draw.line([(74, 42), (92, 42)], fill="#ef4444", width=6)
        elif key in ("ombrello", "umbrella"):
            draw.pieslice((14, 18, 114, 114), start=180, end=360, fill="#ec4899", outline="#9d174d", width=5)
            draw.line([(64, 66), (64, 104)], fill="#78350f", width=6)
            draw.arc((64, 92, 86, 114), start=0, end=180, fill="#78350f", width=6)
        elif key in ("nuvola", "cloud"):
            draw.ellipse((20, 54, 66, 96), fill="#bae6fd", outline="#0284c7", width=4)
            draw.ellipse((44, 34, 92, 86), fill="#e0f2fe", outline="#0284c7", width=4)
            draw.ellipse((68, 52, 112, 96), fill="#bae6fd", outline="#0284c7", width=4)
            draw.rectangle((36, 70, 96, 96), fill="#e0f2fe")
            draw.line([(34, 96), (96, 96)], fill="#0284c7", width=4)
        elif key in ("stella", "star"):
            points = [
                (64, 12), (78, 46), (114, 48), (86, 72), (96, 108),
                (64, 88), (32, 108), (42, 72), (14, 48), (50, 46),
            ]
            draw.polygon(points, fill="#fde047", outline="#ca8a04")
            draw.line(points + [points[0]], fill="#ca8a04", width=4)
        elif key in ("luna", "moon"):
            draw.ellipse((24, 18, 108, 108), fill="#fde047", outline="#ca8a04", width=5)
            draw.ellipse((54, 14, 118, 92), fill=(255, 255, 255, 0))
            draw.arc((24, 18, 108, 108), start=65, end=295, fill="#ca8a04", width=5)
        elif key in ("libro", "book"):
            draw.rounded_rectangle((18, 28, 64, 102), radius=6, fill="#fef3c7", outline="#92400e", width=5)
            draw.rounded_rectangle((64, 28, 110, 102), radius=6, fill="#fef3c7", outline="#92400e", width=5)
            for y in (46, 62, 78):
                draw.line((28, y, 54, y), fill="#b45309", width=3)
                draw.line((74, y, 100, y), fill="#b45309", width=3)
        else:
            palette = ["#f97316", "#06b6d4", "#8b5cf6", "#10b981", "#ec4899", "#eab308"]
            color_index = int(hashlib.md5(key.encode("utf-8")).hexdigest(), 16) % len(palette)
            color = palette[color_index]
            draw.rounded_rectangle((12, 18, 116, 110), radius=24, fill=color, outline="#1e293b", width=5)
            initials = key[:2].upper()
            font = ImageFont.load_default()
            draw.text((48, 52), initials, fill="#ffffff", font=font)

        img.save(destination, format="PNG")
