"""Typed data models used by the clipping and persistence layers."""

from dataclasses import dataclass, field
from datetime import datetime, timezone


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


@dataclass(slots=True)
class Article:
    id: int | None = None
    url: str | None = None
    title: str = "Untitled clip"
    author: str | None = None
    site_name: str | None = None
    content_markdown: str = ""
    content_text: str = ""
    user_notes: str = ""
    tags: list[str] = field(default_factory=list)
    is_read: bool = False
    is_favorite: bool = False
    is_archived: bool = False
    read_time_min: int = 1
    created_at: str = field(default_factory=utc_now_iso)
    updated_at: str = field(default_factory=utc_now_iso)


@dataclass(slots=True)
class ClipResult:
    url: str | None
    title: str
    author: str | None
    site_name: str | None
    published_date: str | None
    content_markdown: str
    content_text: str
    word_count: int
    estimated_read_min: int