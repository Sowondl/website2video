from enum import Enum
from typing import List, Optional

from pydantic import BaseModel


class JobStatus(str, Enum):
    pending = "pending"
    scraping = "scraping"
    storyboarding = "storyboarding"
    composing = "composing"
    encoding = "encoding"
    done = "done"
    failed = "failed"


class Scene(BaseModel):
    index: int
    duration: float
    headline: str
    body: str = ""
    visual_description: str = ""
    layout: str = "fullscreen_text"
    background: str = "#1a1a2e"


class Storyboard(BaseModel):
    title: str
    scenes: List[Scene]
    total_duration: float
    caption: str


class GenerateRequest(BaseModel):
    url: str


class GenerateResponse(BaseModel):
    job_id: str


class JobResult(BaseModel):
    job_id: str
    status: JobStatus
    video_url: Optional[str] = None
    poster_url: Optional[str] = None
    caption_url: Optional[str] = None
    error: Optional[str] = None
