"""Offline unit tests for icon management and image preprocessing (utils/icone.py)."""

from __future__ import annotations

import io
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from PIL import Image, ImageDraw

from utils.icone import (
    IconManager,
    _crop_and_clean_background,
    _emoji_to_codepoint,
    _sanitize_slug,
)


def _png_bytes(color: str = "#3b82f6", size: tuple[int, int] = (32, 32)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGBA", size, color).save(buf, format="PNG")
    return buf.getvalue()


class TestIconHelpers(unittest.TestCase):
    def test_sanitize_slug(self) -> None:
        self.assertEqual(_sanitize_slug("Cappello Rosso!"), "cappello_rosso")
        self.assertEqual(_sanitize_slug("  mela   verde  "), "mela_verde")
        self.assertEqual(_sanitize_slug("!!!"), "object")
        self.assertEqual(_sanitize_slug(""), "object")

    def test_emoji_to_codepoint(self) -> None:
        self.assertEqual(_emoji_to_codepoint("🍎"), "1f34e")
        # Variation selector U+FE0F must be stripped for Twemoji URLs
        self.assertEqual(_emoji_to_codepoint("☂️"), "2602")
        self.assertIsNone(_emoji_to_codepoint(""))
        self.assertIsNone(_emoji_to_codepoint("\ufe0f"))

    def test_crop_and_clean_background_preserves_internal_white(self) -> None:
        # White canvas with a solid red frame containing an enclosed pure-white center
        img = Image.new("RGB", (200, 200), (255, 255, 255))
        draw = ImageDraw.Draw(img)
        draw.rectangle((50, 50, 150, 150), fill=(220, 38, 38))
        draw.rectangle((80, 80, 120, 120), fill=(255, 255, 255))

        cleaned = _crop_and_clean_background(img, max_height=100)
        self.assertEqual(cleaned.mode, "RGBA")
        self.assertLessEqual(cleaned.height, 100)

        # Outer corner should be transparent (alpha == 0)
        self.assertEqual(cleaned.getpixel((0, 0))[3], 0)
        # Enclosed white center must remain opaque (alpha == 255)
        center = cleaned.getpixel((cleaned.width // 2, cleaned.height // 2))
        self.assertEqual(center, (255, 255, 255, 255))


class TestIconManager(unittest.TestCase):
    def test_local_fallback_for_known_and_generic_objects(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            manager = IconManager(cache_dir=Path(tmp), mode="icone")

            known_path = manager.get_illustration("mela", "a red apple", emoji="🍎", allow_network=False)
            generic_path = manager.get_illustration("telescopio", "a brass telescope", emoji="🔭", allow_network=False)

            for path in (known_path, generic_path):
                self.assertTrue(path.exists())
                with Image.open(path) as img:
                    self.assertEqual(img.size, (128, 128))
                    self.assertEqual(img.mode, "RGBA")

    def test_cache_hit_skips_regeneration_and_network(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            manager = IconManager(cache_dir=Path(tmp), mode="icone")
            first_path = manager.get_illustration("treno", "a toy train", emoji="🚂", allow_network=False)
            sentinel = b"cached-sentinel"
            first_path.write_bytes(sentinel)

            with (
                mock.patch.object(manager, "_download_twemoji") as mock_twemoji,
                mock.patch.object(manager, "_draw_local_illustration") as mock_draw,
            ):
                second_path = manager.get_illustration("treno", "a toy train", emoji="🚂", allow_network=True)

            self.assertEqual(second_path, first_path)
            self.assertEqual(second_path.read_bytes(), sentinel)
            mock_twemoji.assert_not_called()
            mock_draw.assert_not_called()

    def test_ai_mode_falls_back_gracefully_to_twemoji_and_then_local(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            failing_client = mock.MagicMock()
            failing_client.models.generate_content.side_effect = RuntimeError("quota exceeded")

            manager = IconManager(cache_dir=Path(tmp), mode="ai", client=failing_client)

            # 1. Gemini fails -> Twemoji succeeds
            fake_http_response = mock.MagicMock(status_code=200, content=_png_bytes("#22c55e"))
            fake_http_client = mock.MagicMock()
            fake_http_client.__enter__.return_value.get.return_value = fake_http_response

            with mock.patch("utils.icone.httpx.Client", return_value=fake_http_client):
                twemoji_path = manager.get_illustration("mela", "a red apple", emoji="🍎", allow_network=True)

            self.assertTrue(twemoji_path.exists())
            with Image.open(twemoji_path) as img:
                self.assertEqual(img.size, (128, 128))

            # 2. Both Gemini and Twemoji fail -> Local Pillow fallback succeeds
            fake_http_client.__enter__.return_value.get.side_effect = OSError("offline")
            with mock.patch("utils.icone.httpx.Client", return_value=fake_http_client):
                local_path = manager.get_illustration("castello", "a fairy castle", emoji="🏰", allow_network=True)

            self.assertTrue(local_path.exists())
            with Image.open(local_path) as img:
                self.assertEqual(img.size, (128, 128))


if __name__ == "__main__":
    unittest.main()
