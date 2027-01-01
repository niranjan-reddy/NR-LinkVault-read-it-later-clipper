"""Authenticated versioned API used by LinkVault's Android sync client."""

import hmac
import ipaddress
import json
import socket
from datetime import datetime, timezone
from io import BytesIO
from urllib.parse import urlsplit

import qrcode
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field

from linkvault import __version__
from linkvault.db.models import Article
from linkvault.db.repository import ArticleRepository
from linkvault.engine.clipper import Clipper, ClipperError
from linkvault.engine.tagger import AutoTagger
from linkvault.web.dependencies import get_repository
from linkvault.web.services import save_clip

router = APIRouter(prefix="/api/v1", tags=["mobile-sync"])


class ClipPayload(BaseModel):
    model_config = ConfigDict(extra="ignore")

    url: str | None = None
    title: str | None = None
    author: str | None = None
    site_name: str | None = None
    content_markdown: str | None = None
    content_text: str | None = None
    text: str | None = None
    tags: list[str] = Field(default_factory=list)
    is_code: bool = False
    language: str | None = None


class ArticlePatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    is_read: bool | None = None
    is_favorite: bool | None = None
    tags: list[str] | None = None
    user_notes: str | None = None


def _is_loopback(request: Request) -> bool:
    host = request.client.host if request.client else ""
    try:
        return ipaddress.ip_address(host.split("%", maxsplit=1)[0]).is_loopback
    except ValueError:
        return False


def _check_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    if not origin:
        return
    parsed = urlsplit(origin)
    expected_host = request.headers.get("host", "")
    if parsed.scheme not in {"http", "https"} or parsed.netloc.casefold() != expected_host.casefold():
        raise HTTPException(status_code=403, detail="Cross-origin state changes are not allowed")


async def require_api_key(
    request: Request,
    api_key: str | None = Header(default=None, alias="X-API-Key"),
) -> None:
    if request.method in {"POST", "PATCH", "PUT", "DELETE"}:
        _check_origin(request)
    if _is_loopback(request) and not api_key:
        return
    expected = request.app.state.api_key
    if api_key is None or not hmac.compare_digest(api_key.encode("utf-8"), expected.encode("utf-8")):
        raise HTTPException(status_code=401, detail="A valid X-API-Key header is required")


router.dependencies.append(Depends(require_api_key))


def _api_base_url(request: Request, requested: str | None = None) -> str:
    configured = request.app.state.public_url or requested
    base = configured.rstrip("/") if configured else str(request.base_url).rstrip("/")
    parsed = urlsplit(base)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username:
        raise HTTPException(status_code=400, detail="Pairing URL must be an absolute HTTP(S) URL")
    try:
        address = ipaddress.ip_address(parsed.hostname)
        if address.is_loopback or address.is_unspecified:
            base = _base_url_with_lan_address(request, parsed)
    except ValueError:
        if parsed.hostname.casefold() == "localhost":
            base = _base_url_with_lan_address(request, parsed)
    return base.rstrip("/") + "/api/v1"


def _base_url_with_lan_address(request: Request, parsed) -> str:
    """Replace a loopback pairing host with the current machine's LAN address."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.connect(("192.0.2.1", 80))
            host = probe.getsockname()[0]
    except OSError as error:
        raise HTTPException(
            status_code=503,
            detail="Set LINKVAULT_PUBLIC_URL to an address reachable by the paired device",
        ) from error
    port = parsed.port or request.url.port
    authority = f"{host}:{port}" if port else host
    return f"{parsed.scheme}://{authority}{parsed.path.rstrip('/')}"


@router.get("/health")
async def health(request: Request) -> dict[str, object]:
    """Return node metadata without disclosing the pairing secret."""
    return {
        "status": "ok",
        "node": "LinkVault",
        "version": __version__,
        "api_base_url": _api_base_url(request),
        "sync_protocol": 1,
    }


@router.get("/articles")
async def list_articles(
    since: datetime | None = None,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    repository: ArticleRepository = Depends(get_repository),
) -> dict[str, object]:
    """Return a page of articles or an inclusive updated-since delta."""
    if since is not None and since.tzinfo is None:
        since = since.replace(tzinfo=timezone.utc)
    items = repository.list_articles(limit=limit, offset=offset, since=since)
    total = repository.count_articles(since=since)
    return {
        "items": items,
        "limit": limit,
        "offset": offset,
        "total": total,
        "has_more": offset + len(items) < total,
    }


@router.post("/clip", status_code=201)
async def clip_article(
    payload: ClipPayload,
    request: Request,
    repository: ArticleRepository = Depends(get_repository),
) -> dict[str, object]:
    """Save a URL or a mobile-provided offline extraction, deduplicating by URL."""
    try:
        article, created = await save_clip(
            repository,
            request.app.state.clipper,
            request.app.state.tagger,
            payload.model_dump(),
        )
    except ClipperError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    return {"article": article, "created": created}


@router.patch("/articles/{article_id}")
async def update_article(
    article_id: int,
    patch: ArticlePatch,
    repository: ArticleRepository = Depends(get_repository),
) -> Article:
    """Apply syncable personal state without replacing article content."""
    article = repository.get(article_id)
    if article is None:
        raise HTTPException(status_code=404, detail="Article not found")
    for field in ("is_read", "is_favorite", "tags", "user_notes"):
        if field in patch.model_fields_set:
            value = getattr(patch, field)
            if value is not None:
                setattr(article, field, value)
    try:
        return repository.update(article)
    except ValueError as error:
        raise HTTPException(status_code=404, detail="Article not found") from error


@router.get("/pairing-qr")
async def pairing_qr(
    request: Request,
    base_url: str | None = Query(default=None),
) -> Response:
    """Create a QR image with the node URL and API key for mobile pairing."""
    api_url = _api_base_url(request, base_url)
    payload = json.dumps(
        {"url": api_url, "api_key": request.app.state.api_key}, separators=(",", ":")
    )
    image = qrcode.make(payload)
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return Response(content=buffer.getvalue(), media_type="image/png")