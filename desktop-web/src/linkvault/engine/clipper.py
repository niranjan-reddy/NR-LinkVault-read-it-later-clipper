"""Offline-capable article extraction and plain-text clipping."""

import re
from collections.abc import Mapping

import httpx
from bs4 import BeautifulSoup
from markdownify import markdownify
from readability import Document

from linkvault.db.models import ClipResult

_WHITESPACE = re.compile(r"\s+")


class ClipperError(RuntimeError):
    """Raised when an article cannot be fetched or extracted."""


def _meta(soup: BeautifulSoup, *keys: str) -> str | None:
    for key in keys:
        tag = soup.find("meta", attrs={"property": key}) or soup.find("meta", attrs={"name": key})
        if tag and tag.get("content"):
            return str(tag["content"]).strip() or None
    return None


def _plain_text(markdown: str) -> str:
    text = re.sub(r"```[^\n]*\n?", " ", markdown)
    text = re.sub(r"`([^`]*)`", r"\1", text)
    text = re.sub(r"!?(?:\[([^\]]*)\])\([^)]*\)", r"\1", text)
    text = re.sub(r"[#>*_~]", " ", text)
    return _WHITESPACE.sub(" ", text).strip()


def _result(
    *, url: str | None, title: str, author: str | None, site_name: str | None,
    published_date: str | None, content_markdown: str,
) -> ClipResult:
    content_text = _plain_text(content_markdown)
    word_count = len(re.findall(r"\b\w+\b", content_text, re.UNICODE))
    return ClipResult(
        url=url,
        title=title.strip() or "Untitled clip",
        author=author,
        site_name=site_name,
        published_date=published_date,
        content_markdown=content_markdown.strip(),
        content_text=content_text,
        word_count=word_count,
        estimated_read_min=max(1, (word_count + 219) // 220),
    )


class Clipper:
    """Fetch and clean web pages, or create clips directly from supplied content."""

    async def clip(
        self,
        url: str | None = None,
        *,
        html: str | None = None,
        text: str | None = None,
        title: str | None = None,
        is_code: bool = False,
        language: str | None = None,
        client: httpx.AsyncClient | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> ClipResult:
        if text is not None:
            body = f"```{language or ''}\n{text.rstrip()}\n```" if is_code else text
            return _result(
                url=url,
                title=title or "Untitled clip",
                author=None,
                site_name=None,
                published_date=None,
                content_markdown=body,
            )

        if html is None:
            if not url:
                raise ValueError("Provide a URL, HTML, or plain text to clip")
            try:
                if client is None:
                    async with httpx.AsyncClient(follow_redirects=True, timeout=20) as owned_client:
                        response = await owned_client.get(url, headers=headers)
                else:
                    response = await client.get(url, headers=headers)
                response.raise_for_status()
                html = response.text
            except httpx.HTTPError as error:
                raise ClipperError(f"Unable to fetch {url}: {error}") from error

        soup = BeautifulSoup(html, "html.parser")
        extracted_title = title or _meta(soup, "og:title", "twitter:title")
        if not extracted_title and soup.title:
            extracted_title = soup.title.get_text(" ", strip=True)
        author = _meta(soup, "author", "article:author", "parsely-author")
        site_name = _meta(soup, "og:site_name", "application-name")
        published_date = _meta(
            soup, "article:published_time", "date", "datePublished", "pubdate"
        )
        if not published_date:
            time_tag = soup.find("time", attrs={"datetime": True})
            if time_tag:
                published_date = str(time_tag["datetime"])

        for noise in soup.select("script, style, nav, header, footer, aside, form"):
            noise.decompose()
        try:
            cleaned_html = Document(str(soup)).summary(html_partial=True)
        except (ValueError, TypeError):
            cleaned_html = ""
        if not BeautifulSoup(cleaned_html, "html.parser").get_text(" ", strip=True):
            body = soup.body or soup
            cleaned_html = str(body)

        content_markdown = markdownify(cleaned_html, heading_style="ATX").strip()
        return _result(
            url=url,
            title=extracted_title or "Untitled clip",
            author=author,
            site_name=site_name,
            published_date=published_date,
            content_markdown=content_markdown,
        )