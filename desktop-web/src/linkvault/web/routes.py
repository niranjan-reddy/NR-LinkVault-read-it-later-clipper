"""Server-rendered PWA reader routes."""

from pathlib import Path

import bleach
from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from markdown_it import MarkdownIt

from linkvault.db.models import Article
from linkvault.db.repository import ArticleRepository
from linkvault.engine.clipper import ClipperError
from linkvault.web.api_v1 import _check_origin
from linkvault.web.dependencies import get_repository
from linkvault.web.services import save_clip

router = APIRouter()
templates = Jinja2Templates(directory=Path(__file__).parent / "templates")
_MARKDOWN = MarkdownIt("commonmark", {"html": False, "linkify": False})
_ALLOWED_TAGS = {
    "a", "blockquote", "br", "code", "del", "em", "h1", "h2", "h3", "h4",
    "hr", "img", "li", "ol", "p", "pre", "strong", "table", "tbody", "td",
    "th", "thead", "tr", "ul",
}
_ALLOWED_ATTRIBUTES = {"a": ["href", "title"], "img": ["src", "alt", "title"], "code": ["class"]}


def _render_markdown(value: str) -> str:
    """Render CommonMark while stripping unsafe markup and URL schemes."""
    return bleach.clean(
        _MARKDOWN.render(value),
        tags=_ALLOWED_TAGS,
        attributes=_ALLOWED_ATTRIBUTES,
        protocols={"http", "https", "mailto"},
        strip=True,
    )


def _article_context(article: Article | None) -> dict[str, object]:
    return {
        "article": article,
        "rendered_markdown": _render_markdown(article.content_markdown) if article else "",
    }


def _bookmarklet(request: Request) -> str:
    base_url = request.app.state.web_url or str(request.base_url).rstrip("/")
    return (
        "javascript:(()=>{const u=location.href;window.open('"
        + base_url
        + "/?clip='+encodeURIComponent(u),'_blank')})()"
    )


@router.get("/", response_class=HTMLResponse)
async def home(
    request: Request,
    q: str = "",
    tag: str = "",
    article_id: int | None = None,
    clip: str = "",
    repository: ArticleRepository = Depends(get_repository),
) -> HTMLResponse:
    """Render the library, selected article, and local PWA controls."""
    if q.strip():
        articles = repository.search(q.strip(), limit=100)
    else:
        articles = repository.list_articles(limit=100)
    if tag:
        articles = [article for article in articles if tag in article.tags]
    selected = repository.get(article_id) if article_id else (articles[0] if articles else None)
    return templates.TemplateResponse(
        request,
        "index.html",
        {
            "request": request,
            "articles": articles,
            "selected": selected,
            "query": q,
            "tag_filter": tag,
            "clip_url": clip,
            "bookmarklet": _bookmarklet(request),
            **_article_context(selected),
        },
    )


@router.get("/search", response_class=HTMLResponse)
async def search(
    request: Request,
    q: str = "",
    repository: ArticleRepository = Depends(get_repository),
) -> HTMLResponse:
    articles = repository.search(q.strip(), limit=100) if q.strip() else repository.list_articles(limit=100)
    return templates.TemplateResponse(
        request,
        "article_list.html",
        {"request": request, "articles": articles},
    )


@router.get("/articles/{article_id}", response_class=HTMLResponse)
async def read_article(
    article_id: int,
    request: Request,
    repository: ArticleRepository = Depends(get_repository),
) -> HTMLResponse:
    article = repository.get(article_id)
    if article is None:
        raise HTTPException(status_code=404, detail="Article not found")
    return templates.TemplateResponse(
        request,
        "reader.html",
        {"request": request, **_article_context(article)},
    )


@router.post("/clip", response_class=HTMLResponse)
async def quick_clip(
    request: Request,
    url: str = Form(...),
    repository: ArticleRepository = Depends(get_repository),
) -> HTMLResponse:
    """Save the URL entered in the reader or supplied by the bookmarklet."""
    _check_origin(request)
    try:
        article, created = await save_clip(
            repository,
            request.app.state.clipper,
            request.app.state.tagger,
            {"url": url.strip()},
        )
    except ClipperError as error:
        return templates.TemplateResponse(
            request,
            "clip_result.html",
            {"request": request, "error": str(error), "article": None},
            status_code=502,
        )
    except ValueError as error:
        return templates.TemplateResponse(
            request,
            "clip_result.html",
            {"request": request, "error": str(error), "article": None},
            status_code=422,
        )
    if request.headers.get("hx-request") == "true":
        return templates.TemplateResponse(
            request,
            "clip_result.html",
            {"request": request, "article": article, "created": created, "error": None},
        )
    return RedirectResponse(url=f"/?article_id={article.id}", status_code=303)


@router.post("/articles/{article_id}/notes", response_class=HTMLResponse)
async def update_notes(
    article_id: int,
    request: Request,
    user_notes: str = Form(""),
    repository: ArticleRepository = Depends(get_repository),
) -> HTMLResponse:
    """Save personal notes from the reader without replacing synced content."""
    _check_origin(request)
    article = repository.get(article_id)
    if article is None:
        raise HTTPException(status_code=404, detail="Article not found")
    article.user_notes = user_notes
    repository.update(article)
    return HTMLResponse("Saved")