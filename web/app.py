"""
FastAPI web application for StorieRebusAI.

Exposes:
  - `GET /`                             : Storybook web UI
  - `GET /api/config`                   : Available languages, detected language, server API key status
  - `GET /api/i18n/{lang}`              : Localized UI strings from `locales/*.json`
  - `POST /api/jobs`                    : Start a live or offline demo story generation job
  - `GET /api/jobs/{job_id}`            : Inspect job status and output URLs
  - `GET /api/jobs/{job_id}/events`     : Server-Sent Events (SSE) live agent log
  - `GET /api/jobs/{job_id}/preview`    : Standalone illustrated HTML preview
  - `GET /api/jobs/{job_id}/download/*` : Download printable PDF or standalone HTML
"""

from __future__ import annotations

import io
import json
import os
from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Tuple

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image, UnidentifiedImageError

from utils.i18n import (
    DEFAULT_LANGUAGE,
    LOCALES_DIR,
    Translator,
    available_languages,
    normalize_language_code,
    resolve_language,
    set_language,
    t,
)
from web.jobs import JobManager, JobState


STATIC_DIR = Path(__file__).resolve().parent / "static"
JOB_ID_RE = re.compile(r"^[0-9a-f]{32}$")
DEFAULT_MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB

_FORMAT_TO_EXT: Dict[str, str] = {
    "JPEG": ".jpg",
    "PNG": ".png",
    "WEBP": ".webp",
    "GIF": ".gif",
    "BMP": ".bmp",
}


def detect_request_language(
    accept_language: Optional[str],
    explicit_lang: Optional[str] = None,
) -> str:
    """Resolve the best UI language from an explicit param, Accept-Language header, or OS default."""
    supported = available_languages()

    explicit_code = normalize_language_code(explicit_lang)
    if explicit_code and explicit_code in supported:
        return explicit_code

    if accept_language:
        weighted: List[Tuple[float, str]] = []
        for raw_part in accept_language.split(","):
            part = raw_part.strip()
            if not part:
                continue
            segments = [seg.strip() for seg in part.split(";")]
            tag = segments[0]
            quality = 1.0
            for seg in segments[1:]:
                if seg.startswith("q="):
                    try:
                        quality = float(seg[2:])
                    except ValueError:
                        quality = 0.0
            weighted.append((quality, tag))

        weighted.sort(key=lambda item: item[0], reverse=True)
        for _, tag in weighted:
            code = normalize_language_code(tag)
            if code and code in supported:
                return code

    return resolve_language()


def _has_server_api_key() -> bool:
    """Check whether a non-placeholder GEMINI_API_KEY is configured on the server."""
    load_dotenv()
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    return bool(api_key and api_key != "inserisci_qui_la_tua_chiave_api")


def _validate_job_id(job_id: str) -> str:
    if not JOB_ID_RE.match(job_id):
        raise HTTPException(status_code=404, detail="Job not found")
    return job_id


def _get_job_or_404(manager: JobManager, job_id: str) -> JobState:
    _validate_job_id(job_id)
    job = manager.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


def create_app(
    output_dir: Path = Path("output_web"),
    max_upload_bytes: int = DEFAULT_MAX_UPLOAD_BYTES,
    narrative_pause: float = 0.15,
) -> FastAPI:
    """Create and configure the FastAPI web application."""
    app = FastAPI(
        title="StorieRebusAI Web App",
        description="Interactive multilingual web interface for Gianni, Wilson, and Pablo.",
    )
    job_manager = JobManager(
        base_output_dir=output_dir,
        narrative_pause=narrative_pause,
    )
    translator = Translator(locales_dir=LOCALES_DIR, default_language=DEFAULT_LANGUAGE)
    app.state.job_manager = job_manager

    if STATIC_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.get("/", response_class=HTMLResponse)
    async def index() -> HTMLResponse:
        index_path = STATIC_DIR / "index.html"
        if not index_path.exists():
            raise HTTPException(status_code=500, detail="Web frontend not found")
        return HTMLResponse(content=index_path.read_text(encoding="utf-8"))

    @app.get("/api/config")
    async def get_config(request: Request, lang: Optional[str] = None) -> Dict[str, Any]:
        detected = detect_request_language(
            accept_language=request.headers.get("accept-language"),
            explicit_lang=lang,
        )
        return {
            "available_languages": list(available_languages()),
            "detected_language": detected,
            "has_server_api_key": _has_server_api_key(),
            "max_upload_mb": round(max_upload_bytes / (1024 * 1024), 1),
        }

    @app.get("/api/i18n/{lang}")
    async def get_i18n_catalog(lang: str) -> Dict[str, Any]:
        supported = available_languages()
        code = normalize_language_code(lang)
        resolved = code if code in supported else DEFAULT_LANGUAGE

        # Merge default catalog beneath selected language so missing keys still fall back cleanly
        merged = dict(translator.load_catalog(DEFAULT_LANGUAGE))
        merged.update(translator.load_catalog(resolved))
        return {
            "language": resolved,
            "available_languages": list(supported),
            "strings": merged,
        }

    @app.post("/api/jobs", status_code=202)
    async def create_job(
        request: Request,
        photo: Optional[UploadFile] = File(default=None),
        demo_mode: bool = Form(default=False),
        image_mode: str = Form(default="icone"),
        book_language: str = Form(default="bilingue"),
        ui_language: Optional[str] = Form(default=None),
        api_key: Optional[str] = Form(default=None),
    ) -> JSONResponse:
        resolved_lang = detect_request_language(
            accept_language=request.headers.get("accept-language"),
            explicit_lang=ui_language,
        )
        set_language(resolved_lang)

        if image_mode not in ("icone", "ai"):
            raise HTTPException(status_code=400, detail=t("web_err_invalid_option"))
        if book_language not in ("bilingue", "it", "en"):
            raise HTTPException(status_code=400, detail=t("web_err_invalid_option"))

        has_photo = photo is not None and bool(photo.filename)
        if not demo_mode and not has_photo:
            raise HTTPException(status_code=400, detail=t("web_err_photo_required"))

        photo_bytes: Optional[bytes] = None
        photo_ext = ".png"
        if has_photo and photo is not None:
            raw = await photo.read(max_upload_bytes + 1)
            if len(raw) > max_upload_bytes:
                raise HTTPException(status_code=413, detail=t("web_err_file_too_large"))
            if not raw:
                raise HTTPException(status_code=400, detail=t("web_err_invalid_image"))
            try:
                with Image.open(io.BytesIO(raw)) as img:
                    img.verify()
                    photo_ext = _FORMAT_TO_EXT.get((img.format or "").upper(), ".png")
            except (UnidentifiedImageError, OSError, ValueError):
                raise HTTPException(status_code=400, detail=t("web_err_invalid_image"))
            photo_bytes = raw

        job_id, job_dir = job_manager.create_job_dir()
        saved_photo_path: Optional[Path] = None
        if photo_bytes is not None:
            saved_photo_path = job_dir / f"uploaded_photo{photo_ext}"
            saved_photo_path.write_bytes(photo_bytes)

        job = job_manager.start_job(
            job_id=job_id,
            output_dir=job_dir,
            ui_language=resolved_lang,
            photo_path=saved_photo_path,
            demo_mode=demo_mode,
            image_mode=image_mode,
            book_language=book_language,
            api_key=api_key,
        )
        return JSONResponse(
            status_code=202,
            content={
                "job_id": job.job_id,
                "status": job.status,
                "events_url": f"/api/jobs/{job.job_id}/events",
            },
        )

    @app.get("/api/jobs/{job_id}")
    async def get_job_status(job_id: str, after: int = 0) -> Dict[str, Any]:
        job = _get_job_or_404(job_manager, job_id)
        start_idx = max(0, after)
        with job.lock:
            new_events = list(job.events[start_idx:])
            total_events = len(job.events)
        payload: Dict[str, Any] = {
            "job_id": job.job_id,
            "status": job.status,
            "error": job.error,
            "events": new_events,
            "total_events": total_events,
        }
        if job.status == "completed":
            payload.update(
                {
                    "preview_url": f"/api/jobs/{job.job_id}/preview",
                    "pdf_url": f"/api/jobs/{job.job_id}/download/pdf",
                    "html_url": f"/api/jobs/{job.job_id}/download/html",
                    "story_it_title": job.story_it_title,
                    "story_en_title": job.story_en_title,
                }
            )
        return payload

    @app.get("/api/jobs/{job_id}/events")
    async def stream_job_events(job_id: str) -> StreamingResponse:
        job = _get_job_or_404(job_manager, job_id)

        async def _event_generator():
            async for event in job_manager.stream_events(job):
                if event is None:
                    yield ": keepalive\n\n"
                else:
                    yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"

        return StreamingResponse(
            _event_generator(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )

    @app.get("/api/jobs/{job_id}/preview", response_class=HTMLResponse)
    async def preview_book(job_id: str) -> HTMLResponse:
        job = _get_job_or_404(job_manager, job_id)
        if job.status != "completed" or job.html_path is None or not job.html_path.exists():
            raise HTTPException(status_code=404, detail="Preview not ready")
        return HTMLResponse(content=job.html_path.read_text(encoding="utf-8"))

    @app.get("/api/jobs/{job_id}/download/pdf")
    async def download_pdf(job_id: str) -> FileResponse:
        job = _get_job_or_404(job_manager, job_id)
        if job.status != "completed" or job.pdf_path is None or not job.pdf_path.exists():
            raise HTTPException(status_code=404, detail="PDF not ready")
        return FileResponse(
            path=str(job.pdf_path),
            media_type="application/pdf",
            filename="libro_illustrato.pdf",
        )

    @app.get("/api/jobs/{job_id}/download/html")
    async def download_html(job_id: str) -> FileResponse:
        job = _get_job_or_404(job_manager, job_id)
        if job.status != "completed" or job.html_path is None or not job.html_path.exists():
            raise HTTPException(status_code=404, detail="HTML not ready")
        return FileResponse(
            path=str(job.html_path),
            media_type="text/html; charset=utf-8",
            filename="libro_illustrato.html",
        )

    return app


app = create_app()
