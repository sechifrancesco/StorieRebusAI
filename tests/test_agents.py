"""Offline unit tests for the Gemini agents (BaseAgent, Gianni, Wilson, Pablo)."""

from __future__ import annotations

from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

from PIL import Image

from agents import base as agents_base
from agents.gianni import GianniAgent, Story, split_title_and_body
from agents.pablo import AnnotatedText, ExtractedObject, PabloAgent
from agents.wilson import WilsonAgent
from utils import i18n


def _make_mock_client(responses: list[str]) -> mock.MagicMock:
    client = mock.MagicMock()
    client.models.generate_content.side_effect = [
        SimpleNamespace(text=text) for text in responses
    ]
    return client


class TestStoryHelpers(unittest.TestCase):
    def test_split_title_and_body_empty(self) -> None:
        self.assertEqual(split_title_and_body("   \n\n  ", "Default"), ("Default", ""))

    def test_split_title_and_body_single_line(self) -> None:
        self.assertEqual(
            split_title_and_body("Only one paragraph here.", "Default"),
            ("Default", "Only one paragraph here."),
        )

    def test_split_title_and_body_strips_markdown_and_keeps_paragraphs(self) -> None:
        raw = '\n# **"The Red Train"**\n\nFirst paragraph.\n\nSecond paragraph.\n'
        title, body = split_title_and_body(raw)
        self.assertEqual(title, "The Red Train")
        self.assertEqual(body, "First paragraph.\n\nSecond paragraph.")

    def test_story_word_count(self) -> None:
        story = Story(title="T", text="One two\n\nthree four five.")
        self.assertEqual(story.word_count, 5)
        self.assertEqual(Story(title="Empty", text="").word_count, 0)


class TestCreateGeminiClient(unittest.TestCase):
    def test_raises_when_api_key_missing_or_placeholder(self) -> None:
        i18n.set_language("en")
        for key_value in ("", "   ", "inserisci_qui_la_tua_chiave_api"):
            with self.subTest(key_value=key_value):
                with (
                    mock.patch.object(agents_base, "load_dotenv"),
                    mock.patch.dict("os.environ", {"GEMINI_API_KEY": key_value}, clear=False),
                ):
                    with self.assertRaises(RuntimeError) as ctx:
                        agents_base.create_gemini_client()
                    self.assertIn("Missing GEMINI_API_KEY", str(ctx.exception))

    def test_uses_gemini_api_by_default_and_vertexai_only_when_configured(self) -> None:
        with (
            mock.patch.dict("os.environ", {"GOOGLE_GENAI_USE_VERTEXAI": ""}, clear=False),
            mock.patch.object(agents_base.genai, "Client") as mock_client,
        ):
            agents_base.create_gemini_client(api_key="AQ.test-studio-key")
            mock_client.assert_called_once_with(api_key="AQ.test-studio-key")

        with (
            mock.patch.dict("os.environ", {"GOOGLE_GENAI_USE_VERTEXAI": "true"}, clear=False),
            mock.patch.object(agents_base.genai, "Client") as mock_client,
        ):
            agents_base.create_gemini_client(api_key="AQ.test-vertex-key")
            mock_client.assert_called_once_with(api_key="AQ.test-vertex-key", vertexai=True)


class TestGianniAgent(unittest.TestCase):
    def setUp(self) -> None:
        i18n.set_language("en")

    def test_write_story_missing_photo_raises(self) -> None:
        agent = GianniAgent(client=mock.MagicMock(), narrative_pause=0.0)
        with mock.patch.object(agents_base.console, "print"):
            with self.assertRaises(FileNotFoundError):
                agent.write_story(Path("nonexistent_photo_12345.jpg"))

    def test_write_story_missing_client_raises(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            photo = Path(tmp) / "photo.png"
            Image.new("RGB", (32, 32), "#ffffff").save(photo)
            agent = GianniAgent(client=None, narrative_pause=0.0)
            with mock.patch.object(agents_base.console, "print"):
                with self.assertRaises(RuntimeError):
                    agent.write_story(photo)

    def test_write_story_within_word_limit_calls_model_once(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            photo = Path(tmp) / "photo.png"
            Image.new("RGB", (32, 32), "#dbeafe").save(photo)
            client = _make_mock_client(["Il treno felice\n\nUn piccolo treno correva sul ponte."])
            agent = GianniAgent(client=client, narrative_pause=0.0)

            with mock.patch.object(agents_base.console, "print"):
                story = agent.write_story(photo, max_words=50)

            self.assertEqual(story.title, "Il treno felice")
            self.assertEqual(story.language, "it")
            self.assertEqual(client.models.generate_content.call_count, 1)

    def test_write_story_over_word_limit_triggers_shortening_pass(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            photo = Path(tmp) / "photo.png"
            Image.new("RGB", (32, 32), "#dbeafe").save(photo)
            long_body = " ".join(["parola"] * 30)
            client = _make_mock_client(
                [
                    f"Titolo Lungo\n\n{long_body}",
                    "Titolo Lungo\n\nStoria breve e felice.",
                ]
            )
            agent = GianniAgent(client=client, narrative_pause=0.0)

            with mock.patch.object(agents_base.console, "print"):
                story = agent.write_story(photo, max_words=20)

            self.assertEqual(client.models.generate_content.call_count, 2)
            self.assertEqual(story.text, "Storia breve e felice.")
            self.assertLessEqual(story.word_count, 20)


class TestWilsonAgent(unittest.TestCase):
    def setUp(self) -> None:
        i18n.set_language("en")

    def test_translate_without_client_raises(self) -> None:
        agent = WilsonAgent(client=None, narrative_pause=0.0)
        story_it = Story(title="Titolo", text="Ciao mondo.", language="it")
        with mock.patch.object(agents_base.console, "print"):
            with self.assertRaises(RuntimeError):
                agent.translate_to_english(story_it)

    def test_translate_returns_english_story_and_default_title_on_empty(self) -> None:
        story_it = Story(title="Il gatto", text="Un gatto dorme.", language="it")
        client = _make_mock_client(["The Cat\n\nA cat sleeps."])
        agent = WilsonAgent(client=client, narrative_pause=0.0)

        with mock.patch.object(agents_base.console, "print"):
            story_en = agent.translate_to_english(story_it)

        self.assertEqual(story_en.title, "The Cat")
        self.assertEqual(story_en.text, "A cat sleeps.")
        self.assertEqual(story_en.language, "en")

        empty_client = _make_mock_client([""])
        empty_agent = WilsonAgent(client=empty_client, narrative_pause=0.0)
        with mock.patch.object(agents_base.console, "print"):
            fallback_story = empty_agent.translate_to_english(story_it)
        self.assertEqual(fallback_story.title, "A Sudden Fairy Tale")
        self.assertEqual(fallback_story.language, "en")


class TestPabloAgent(unittest.TestCase):
    def test_extract_objects_prompt_is_independent_of_ui_language(self) -> None:
        # Regression test: setting UI to English must not mix English words into the Italian prompt
        i18n.set_language("en")
        payload = AnnotatedText(
            annotated_text="Un piccolo {{treno}}.",
            objects=[
                ExtractedObject(
                    key="treno",
                    label="treno",
                    visual_description="a small red train",
                    emoji="🚂",
                )
            ],
        ).model_dump_json()

        client = _make_mock_client([payload, payload])
        agent = PabloAgent(client=client, narrative_pause=0.0)

        with mock.patch.object(agents_base.console, "print"):
            agent._extract_objects(Story(title="T", text="Un piccolo treno.", language="it"))
            agent._extract_objects(Story(title="T", text="A little train.", language="en"))

        first_prompt = client.models.generate_content.call_args_list[0].kwargs["contents"]
        second_prompt = client.models.generate_content.call_args_list[1].kwargs["contents"]
        self.assertIn("in italiano", first_prompt)
        self.assertNotIn("in Italian", first_prompt)
        self.assertIn("in inglese", second_prompt)
        self.assertNotIn("in English", second_prompt)

    def test_create_illustrated_book_offline_generates_html_pdf_and_cache(self) -> None:
        i18n.set_language("en")
        story_it = Story(title="Il treno", text="Un treno e una mela.", language="it")
        story_en = Story(title="The Train", text="A train and an apple.", language="en")

        annotations = {
            "it": AnnotatedText(
                annotated_text="Un {{treno}} e una {{mela}}.",
                objects=[
                    ExtractedObject(key="treno", label="treno", visual_description="a train", emoji="🚂"),
                    ExtractedObject(key="mela", label="mela", visual_description="an apple", emoji="🍎"),
                ],
            ),
            "en": AnnotatedText(
                annotated_text="A {{train}} and an {{apple}}.",
                objects=[
                    ExtractedObject(key="train", label="train", visual_description="a train", emoji="🚂"),
                    ExtractedObject(key="apple", label="apple", visual_description="an apple", emoji="🍎"),
                ],
            ),
        }

        agent = PabloAgent(client=None, narrative_pause=0.0)
        with tempfile.TemporaryDirectory() as tmp:
            output_dir = Path(tmp)
            with (
                mock.patch.object(agents_base.console, "print"),
                mock.patch.object(agent, "_extract_objects", side_effect=lambda s: annotations[s.language]),
            ):
                html_path, pdf_path = agent.create_illustrated_book(
                    stories=[("Italian", story_it), ("English", story_en)],
                    output_dir=output_dir,
                    photo_path=None,
                    allow_network=False,
                )

            self.assertTrue(html_path.exists())
            self.assertTrue(pdf_path.exists())
            self.assertTrue((output_dir / "cache_icone" / "icona_treno.png").exists())
            self.assertTrue((output_dir / "cache_icone" / "icona_apple.png").exists())

            html_content = html_path.read_text(encoding="utf-8")
            self.assertIn('<section class="pagina-libro" lang="it">', html_content)
            self.assertIn("<h3>Legenda delle figurine</h3>", html_content)
            self.assertIn('<section class="pagina-libro" lang="en">', html_content)
            self.assertIn("<h3>Picture Glossary</h3>", html_content)


if __name__ == "__main__":
    unittest.main()
