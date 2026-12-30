"""Shared story generation pipeline and offline demo agents."""

from .pipeline import (
    DEMO_ANNOTATION_EN,
    DEMO_ANNOTATION_IT,
    DEMO_STORY_EN,
    DEMO_STORY_IT,
    DemoGianniAgent,
    DemoPabloAgent,
    DemoWilsonAgent,
    PipelineResult,
    create_sample_photo,
    run_story_pipeline,
)

__all__ = [
    "DEMO_ANNOTATION_EN",
    "DEMO_ANNOTATION_IT",
    "DEMO_STORY_EN",
    "DEMO_STORY_IT",
    "DemoGianniAgent",
    "DemoPabloAgent",
    "DemoWilsonAgent",
    "PipelineResult",
    "create_sample_photo",
    "run_story_pipeline",
]
