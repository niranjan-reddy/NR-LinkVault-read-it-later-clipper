import httpx
import pytest

from linkvault.engine.clipper import Clipper, ClipperError


@pytest.mark.asyncio
async def test_extracts_article_metadata_and_removes_page_noise() -> None:
    html = """<!doctype html><html><head><title>Fallback</title>
    <meta property="og:title" content="A Useful Article">
    <meta name="author" content="Ada Author">
    <meta property="og:site_name" content="Example Journal">
    <meta property="article:published_time" content="2024-02-03">
    </head><body><nav>Navigation noise</nav><article><h1>Readable title</h1>
    <p>Offline article extraction keeps this important paragraph for readers.</p>
    <p>It has enough content to demonstrate useful markdown conversion.</p>
    </article><footer>Footer noise</footer></body></html>"""
    result = await Clipper().clip(url="https://example.test/article", html=html)

    assert result.title == "A Useful Article"
    assert result.author == "Ada Author"
    assert result.site_name == "Example Journal"
    assert result.published_date == "2024-02-03"
    assert "important paragraph" in result.content_text
    assert "Navigation noise" not in result.content_text
    assert result.word_count > 0
    assert result.estimated_read_min >= 1


@pytest.mark.asyncio
async def test_fetches_with_injected_mock_client() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == "https://example.test/"
        return httpx.Response(200, text="<html><title>Fetched</title><body><p>Fetched offline test content.</p></body></html>")

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        result = await Clipper().clip("https://example.test/", client=client)

    assert result.title == "Fetched"
    assert "Fetched offline test content" in result.content_text


@pytest.mark.asyncio
async def test_direct_text_and_code_work_without_url() -> None:
    clipper = Clipper()
    plain = await clipper.clip(text="A local note with useful words", title="Note")
    code = await clipper.clip(text="print('offline')", is_code=True, language="python")

    assert plain.url is None
    assert plain.title == "Note"
    assert plain.content_text == "A local note with useful words"
    assert "```python" in code.content_markdown
    assert "offline" in code.content_text


@pytest.mark.asyncio
async def test_http_failure_is_reported_as_clipper_error() -> None:
    async def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(503)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(ClipperError):
            await Clipper().clip("https://example.test/", client=client)