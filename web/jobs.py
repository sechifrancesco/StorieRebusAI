"""
Background job manager with Server-Sent Events (SSE) fan-out and TTL cleanup.

Each story generation job runs in a worker thread with an isolated `ContextVar`
language setting and its own UUID output directory under `output_web/`.
"""

from __future__ import annotations

import asyncio
from contextvars import copy_context
from dataclasses import dataclass, field
from pathlib import Path
import shutil
import threading
import time
from typing import Any, AsyncIterator, Dict, List, Optional, Tuple
import uuid

from agents import AgentEvent
from core.pipeline import run_story_pipeline
from utils.i18n import set_language


@dataclass
class JobState:
    """In-memory state and event log for a single web generation job."""

    job_id: str
    output_dir: Path
    created_at: float = field(default_factory=time.time)
    status: str = "queued"  # queued | running | completed | failed
    error: Optional[str] = None
    html_path: Optional[Path] = None
    pdf_path: Optional[Path] = None
    story_it_title: Optional[str] = None
    story_en_title: Optional[str] = None
    events: List[Dict[str, Any]] = field(default_factory=list)
    done: bool = False
    lock: threading.Lock = field(default_factory=threading.Lock)
    subscribers: List[Tuple[asyncio.AbstractEventLoop, asyncio.Queue[Dict[str, Any]]]] = field(
        default_factory=list
    )


class JobManager:
    """Coordinates asynchronous story jobs, live event streams, and disk cleanup."""

    def __init__(
        self,
        base_output_dir: Path = Path("output_web"),
        ttl_seconds: float = 3600.0,
        narrative_pause: float = 0.0,
    ) -> None:
        self.base_output_dir = Path(base_output_dir)
        self.base_output_dir.mkdir(parents=True, exist_ok=True)
        self.ttl_seconds = ttl_seconds
        self.narrative_pause = narrative_pause
        self._jobs: Dict[str, JobState] = {}
        self._registry_lock = threading.Lock()

    def get_job(self, job_id: str) -> Optional[JobState]:
        """Return the JobState for `job_id`, or None if unknown."""
        with self._registry_lock:
            return self._jobs.get(job_id)

    def cleanup_expired(self) -> int:
        """Delete expired jobs from memory and disk; return the number removed."""
        cutoff = time.time() - self.ttl_seconds
        expired: List[JobState] = []

        with self._registry_lock:
            for job_id, job in list(self._jobs.items()):
                if job.done and job.created_at < cutoff:
                    expired.append(self._jobs.pop(job_id))

        for job in expired:
            shutil.rmtree(job.output_dir, ignore_errors=True)
        return len(expired)

    def create_job_dir(self) -> Tuple[str, Path]:
        """Allocate a fresh UUID job ID and isolated output directory."""
        self.cleanup_expired()
        job_id = uuid.uuid4().hex
        output_dir = self.base_output_dir / job_id
        output_dir.mkdir(parents=True, exist_ok=True)
        return job_id, output_dir

    def start_job(
        self,
        job_id: str,
        output_dir: Path,
        ui_language: str,
        photo_path: Optional[Path] = None,
        demo_mode: bool = False,
        image_mode: str = "icone",
        book_language: str = "bilingue",
        api_key: Optional[str] = None,
    ) -> JobState:
        """Register a job and launch the agent pipeline in a background thread."""
        job = JobState(job_id=job_id, output_dir=output_dir)
        with self._registry_lock:
            self._jobs[job_id] = job

        def _push(payload: Dict[str, Any], mark_done: bool = False) -> None:
            with job.lock:
                job.events.append(payload)
                if mark_done:
                    job.done = True
                active_subscribers = list(job.subscribers)
            for loop, queue in active_subscribers:
                if not loop.is_closed():
                    loop.call_soon_threadsafe(queue.put_nowait, payload)

        def _on_agent_event(event: AgentEvent) -> None:
            _push(
                {
                    "type": "agent",
                    "agent": event.agent,
                    "icon": event.icon,
                    "color": event.color,
                    "kind": event.kind,
                    "title": event.title,
                    "message": event.message,
                    "content": event.content,
                }
            )

        def _worker() -> None:
            set_language(ui_language)
            job.status = "running"
            try:
                result = run_story_pipeline(
                    output_dir=job.output_dir,
                    photo_path=photo_path,
                    demo_mode=demo_mode,
                    image_mode=image_mode,
                    book_language=book_language,
                    api_key=api_key,
                    narrative_pause=self.narrative_pause,
                    on_event=_on_agent_event,
                    emit_console=False,
                    embed_html_images=True,
                )
                job.html_path = result.html_path
                job.pdf_path = result.pdf_path
                job.story_it_title = result.story_it.title
                job.story_en_title = result.story_en.title
                job.status = "completed"
                _push(
                    {
                        "type": "completed",
                        "job_id": job.job_id,
                        "preview_url": f"/api/jobs/{job.job_id}/preview",
                        "pdf_url": f"/api/jobs/{job.job_id}/download/pdf",
                        "html_url": f"/api/jobs/{job.job_id}/download/html",
                        "story_it_title": result.story_it.title,
                        "story_en_title": result.story_en.title,
                    },
                    mark_done=True,
                )
            except Exception as exc:
                job.error = str(exc)
                job.status = "failed"
                _push(
                    {
                        "type": "error",
                        "job_id": job.job_id,
                        "message": str(exc),
                    },
                    mark_done=True,
                )

        context = copy_context()
        thread = threading.Thread(
            target=context.run,
            args=(_worker,),
            name=f"story-job-{job_id[:8]}",
            daemon=True,
        )
        thread.start()
        return job

    async def stream_events(
        self,
        job: JobState,
        heartbeat_seconds: float = 15.0,
    ) -> AsyncIterator[Optional[Dict[str, Any]]]:
        """
        Yield all past and future events for `job` until completion or failure.
        Yields `None` periodically as a keepalive signal during long-running steps.
        """
        loop = asyncio.get_running_loop()
        queue: asyncio.Queue[Dict[str, Any]] = asyncio.Queue()

        with job.lock:
            backlog = list(job.events)
            already_done = job.done
            if not already_done:
                job.subscribers.append((loop, queue))

        try:
            for item in backlog:
                yield item
                if item.get("type") in ("completed", "error"):
                    return

            if already_done:
                return

            while True:
                try:
                    item = await asyncio.wait_for(queue.get(), timeout=heartbeat_seconds)
                except asyncio.TimeoutError:
                    yield None
                    continue
                yield item
                if item.get("type") in ("completed", "error"):
                    return
        finally:
            with job.lock:
                job.subscribers = [sub for sub in job.subscribers if sub[1] is not queue]
