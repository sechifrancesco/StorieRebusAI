"""Offline unit and integration tests for the FastAPI web application."""

from __future__ import annotations

import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from fastapi.testclient import TestClient
from PIL import Image

from core import pipeline
from web.app import create_app, detect_request_language


def _sample_png_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), "#dbeafe").save(buf, format="PNG")
    return buf.getvalue()


class TestWebLanguageDetection(unittest.TestCase):
    def test_detect_request_language_from_header_and_query(self) -> None:
        self.assertEqual(detect_request_language("en-US,en;q=0.9,it;q=0.8"), "en")
        self.assertEqual(detect_request_language("fr-FR;q=1.0,it-IT;q=0.9,en;q=0.5"), "it")
        self.assertEqual(detect_request_language("it-IT,it;q=0.9", explicit_lang="EN"), "en")


class TestWebAppEndpoints(unittest.TestCase):
    def test_index_config_and_i18n_endpoints(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            app = create_app(output_dir=Path(tmp), narrative_pause=0.0)
            client = TestClient(app)

            home = client.get("/")
            self.assertEqual(home.status_code, 200)
            self.assertIn("story-form", home.text)

            cfg_en = client.get("/api/config", headers={"Accept-Language": "en-US,en;q=0.9"})
            self.assertEqual(cfg_en.status_code, 200)
            self.assertEqual(cfg_en.json()["detected_language"], "en")

            cfg_it = client.get("/api/config?lang=it", headers={"Accept-Language": "en-US"})
            self.assertEqual(cfg_it.status_code, 200)
            self.assertEqual(cfg_it.json()["detected_language"], "it")

            i18n_en = client.get("/api/i18n/en")
            self.assertEqual(i18n_en.status_code, 200)
            self.assertEqual(i18n_en.json()["language"], "en")
            self.assertEqual(i18n_en.json()["strings"]["web_btn_download_pdf"], "Download PDF (A4)")

            i18n_fallback = client.get("/api/i18n/ja")
            self.assertEqual(i18n_fallback.status_code, 200)
            self.assertEqual(i18n_fallback.json()["language"], "it")

    def test_create_job_validation_errors(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            app = create_app(output_dir=Path(tmp), max_upload_bytes=1024, narrative_pause=0.0)
            client = TestClient(app)

            # Missing photo when not in demo mode
            res = client.post("/api/jobs", data={"demo_mode": "false", "ui_language": "en"})
            self.assertEqual(res.status_code, 400)
            self.assertIn("upload a photograph", res.json()["detail"])

            # Invalid image bytes disguised as .jpg
            res = client.post(
                "/api/jobs",
                data={"demo_mode": "false", "ui_language": "en"},
                files={"photo": ("fake.jpg", b"not an image at all", "image/jpeg")},
            )
            self.assertEqual(res.status_code, 400)
            self.assertIn("not a valid image", res.json()["detail"])

            # Oversized upload (> 1024 bytes limit in this test app)
            res = client.post(
                "/api/jobs",
                data={"demo_mode": "false", "ui_language": "en"},
                files={"photo": ("huge.png", b"x" * 2048, "image/png")},
            )
            self.assertEqual(res.status_code, 413)

            # Invalid book_language option
            res = client.post(
                "/api/jobs",
                data={"demo_mode": "true", "book_language": "fr", "ui_language": "en"},
            )
            self.assertEqual(res.status_code, 400)

    def test_demo_job_sse_preview_and_downloads(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            app = create_app(output_dir=Path(tmp), narrative_pause=0.0)
            client = TestClient(app)

            res = client.post(
                "/api/jobs",
                data={
                    "demo_mode": "true",
                    "image_mode": "icone",
                    "book_language": "bilingue",
                    "ui_language": "en",
                },
            )
            self.assertEqual(res.status_code, 202)
            payload = res.json()
            job_id = payload["job_id"]

            events = []
            with client.stream("GET", payload["events_url"]) as stream:
                self.assertEqual(stream.status_code, 200)
                for line in stream.iter_lines():
                    if line.startswith("data: "):
                        events.append(json.loads(line[len("data: ") :]))

            agent_names = {ev.get("agent") for ev in events if ev.get("type") == "agent"}
            self.assertEqual(agent_names, {"Gianni", "Wilson", "Pablo"})
            self.assertEqual(events[-1]["type"], "completed")

            status_res = client.get(f"/api/jobs/{job_id}")
            self.assertEqual(status_res.status_code, 200)
            status_body = status_res.json()
            self.assertEqual(status_body["status"], "completed")
            self.assertEqual(status_body["total_events"], len(events))

            # Incremental resume polling with `after` returns only unseen tail events
            tail_res = client.get(f"/api/jobs/{job_id}?after={len(events) - 1}")
            self.assertEqual(tail_res.status_code, 200)
            self.assertEqual(len(tail_res.json()["events"]), 1)
            self.assertEqual(tail_res.json()["events"][0]["type"], "completed")

            preview_res = client.get(f"/api/jobs/{job_id}/preview")
            self.assertEqual(preview_res.status_code, 200)
            self.assertIn('<html lang="en">', preview_res.text)
            self.assertIn("data:image/png;base64,", preview_res.text)
            self.assertIn("<h3>Legenda delle figurine</h3>", preview_res.text)
            self.assertIn("<h3>Picture Glossary</h3>", preview_res.text)

            pdf_res = client.get(f"/api/jobs/{job_id}/download/pdf")
            self.assertEqual(pdf_res.status_code, 200)
            self.assertEqual(pdf_res.headers["content-type"], "application/pdf")
            self.assertTrue(pdf_res.content.startswith(b"%PDF-"))

            html_res = client.get(f"/api/jobs/{job_id}/download/html")
            self.assertEqual(html_res.status_code, 200)
            self.assertIn("data:image/png;base64,", html_res.text)

    def test_invalid_or_traversal_job_id_returns_404(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            app = create_app(output_dir=Path(tmp), narrative_pause=0.0)
            client = TestClient(app)

            for bad_id in ("not-a-uuid", "..%2F..%2Fetc", "0" * 32):
                self.assertEqual(client.get(f"/api/jobs/{bad_id}").status_code, 404)
                self.assertEqual(client.get(f"/api/jobs/{bad_id}/preview").status_code, 404)
                self.assertEqual(client.get(f"/api/jobs/{bad_id}/download/pdf").status_code, 404)

    def test_temporary_api_key_forwarded_in_memory_only(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            app = create_app(output_dir=Path(tmp), narrative_pause=0.0)
            client = TestClient(app)
            captured_keys = []

            def _fake_create_client(api_key=None):
                captured_keys.append(api_key)
                raise RuntimeError("stop-after-capture")

            with mock.patch.object(pipeline, "create_gemini_client", side_effect=_fake_create_client):
                res = client.post(
                    "/api/jobs",
                    data={
                        "demo_mode": "false",
                        "ui_language": "en",
                        "api_key": "ephemeral-test-key",
                    },
                    files={"photo": ("sample.png", _sample_png_bytes(), "image/png")},
                )
                self.assertEqual(res.status_code, 202)
                events = []
                with client.stream("GET", res.json()["events_url"]) as stream:
                    for line in stream.iter_lines():
                        if line.startswith("data: "):
                            events.append(json.loads(line[len("data: ") :]))

            self.assertEqual(captured_keys, ["ephemeral-test-key"])
            self.assertEqual(events[-1]["type"], "error")
            self.assertEqual(events[-1]["message"], "stop-after-capture")


if __name__ == "__main__":
    unittest.main()
