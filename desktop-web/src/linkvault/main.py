"""Application command-line entry point."""

import argparse
import asyncio
from collections.abc import Sequence


def _quick_clip(url: str) -> None:
    """Save a URL without importing the desktop toolkit."""
    from linkvault.config import DATABASE_PATH
    from linkvault.db.database import Database
    from linkvault.db.repository import ArticleRepository
    from linkvault.engine.clipper import Clipper
    from linkvault.engine.tagger import AutoTagger
    from linkvault.web.services import save_clip

    database = Database(DATABASE_PATH)
    try:
        article, created = asyncio.run(
            save_clip(
                ArticleRepository(database),
                Clipper(),
                AutoTagger(),
                {"url": url},
            )
        )
    finally:
        database.close()
    action = "Saved" if created else "Already saved"
    print(f"{action}: {article.title} (article {article.id})")


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="linkvault")
    parser.add_argument(
        "--headless",
        action="store_true",
        help="Run the web reader and sync server without importing Qt",
    )
    parser.add_argument("--host", default="0.0.0.0", help="Server bind address")
    parser.add_argument("--port", default=8768, type=int, help="HTTP port")
    parser.add_argument("--clip", metavar="URL", help="Fetch and save a URL, then exit")
    args = parser.parse_args(argv)

    if args.clip:
        _quick_clip(args.clip)
        return

    if args.headless:
        import uvicorn

        uvicorn.run("linkvault.web.server:app", host=args.host, port=args.port)
        return

    from linkvault.desktop.main_window import run_desktop

    raise SystemExit(run_desktop())


if __name__ == "__main__":
    main()