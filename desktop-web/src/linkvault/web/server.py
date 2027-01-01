"""FastAPI application factory for the local web reader and sync API."""

import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from linkvault import __version__
from linkvault.config import CONFIG_PATH, DATABASE_PATH, load_or_create_api_key
from linkvault.engine.clipper import Clipper
from linkvault.engine.tagger import AutoTagger
from linkvault.web.api_v1 import router as api_router
from linkvault.web.routes import router as web_router

WEB_DIR = Path(__file__).parent


def create_app(
    database_path: str | Path | None = None,
    *,
    config_path: str | Path | None = None,
    api_key: str | None = None,
    public_url: str | None = None,
    web_url: str | None = None,
) -> FastAPI:
    """Create a configured app with testable storage and pairing settings."""
    resolved_database_path = Path(database_path) if database_path else DATABASE_PATH
    resolved_config_path = Path(config_path) if config_path else (
        resolved_database_path.parent / "config.json"
        if database_path
        else CONFIG_PATH
    )
    application = FastAPI(title="LinkVault", version=__version__)
    application.state.database_path = str(resolved_database_path)
    application.state.api_key = api_key or load_or_create_api_key(resolved_config_path)
    application.state.public_url = (public_url or os.environ.get("LINKVAULT_PUBLIC_URL") or "").rstrip("/")
    application.state.web_url = (web_url or os.environ.get("LINKVAULT_WEB_URL") or "").rstrip("/")
    application.state.clipper = Clipper()
    application.state.tagger = AutoTagger()
    application.include_router(api_router)
    application.include_router(web_router)

    @application.get("/sw.js", include_in_schema=False)
    async def service_worker() -> FileResponse:
        return FileResponse(
            WEB_DIR / "static" / "sw.js",
            media_type="application/javascript",
            headers={"Service-Worker-Allowed": "/"},
        )

    application.mount("/static", StaticFiles(directory=WEB_DIR / "static"), name="static")
    return application


app = create_app()