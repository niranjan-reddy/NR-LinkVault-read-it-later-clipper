"""Shared clip ingestion for browser and mobile clients."""

import sqlite3
from collections.abc import Mapping

from linkvault.db.models import Article
from linkvault.db.repository import ArticleRepository
from linkvault.engine.clipper import Clipper
from linkvault.engine.tagger import AutoTagger


async def save_clip(
    repository: ArticleRepository,
    clipper: Clipper,
    tagger: AutoTagger,
    payload: Mapping[str, object],
) -> tuple[Article, bool]:
    """Clip or accept extracted content, preserving an existing URL on duplicates."""
    raw_url = payload.get("url")
    url = str(raw_url).strip() if raw_url else None
    if url:
        existing = repository.get_by_url(url)
        if existing:
            return existing, False

    title_value = payload.get("title")
    title = str(title_value).strip() if title_value else None
    markdown_value = payload.get("content_markdown")
    markdown_content = str(markdown_value) if markdown_value is not None else None
    text_value = payload.get("content_text") or payload.get("text")
    text_content = str(text_value) if text_value is not None else None
    body = text_content if text_content is not None else markdown_content

    if body is not None:
        result = await clipper.clip(
            url=url,
            text=body,
            title=title,
            is_code=bool(payload.get("is_code", False)),
            language=str(payload["language"]) if payload.get("language") else None,
        )
        if markdown_content is not None:
            result.content_markdown = markdown_content
        if text_content is not None:
            result.content_text = text_content
            result.word_count = len(text_content.split())
            result.estimated_read_min = max(1, (result.word_count + 219) // 220)
    elif url:
        result = await clipper.clip(url=url, title=title)
    else:
        raise ValueError("Provide a URL or pre-extracted article content")

    if not result.content_markdown and not result.content_text:
        raise ValueError("The clipped article has no readable content")

    tags_value = payload.get("tags", [])
    supplied_tags = [str(tag).strip() for tag in tags_value if str(tag).strip()] \
        if isinstance(tags_value, list) else []
    corpus = [article.content_text for article in repository.list_articles(limit=100)]
    tags = list(dict.fromkeys(
        supplied_tags
        + tagger.tag(
            f"{result.title}\n{result.content_text}",
            url=url,
            corpus=corpus,
        )
    ))
    article = Article(
        url=url,
        title=result.title,
        author=str(payload.get("author") or result.author or "") or None,
        site_name=str(payload.get("site_name") or result.site_name or "") or None,
        content_markdown=result.content_markdown,
        content_text=result.content_text,
        tags=tags,
        read_time_min=result.estimated_read_min,
    )
    try:
        return repository.add(article), True
    except sqlite3.IntegrityError:
        if url:
            existing = repository.get_by_url(url)
            if existing:
                return existing, False
        raise