"""Request-scoped dependencies for the local web application."""

from collections.abc import AsyncIterator

from fastapi import Request

from linkvault.db.database import Database
from linkvault.db.repository import ArticleRepository


async def get_repository(request: Request) -> AsyncIterator[ArticleRepository]:
    """Use a separate SQLite connection for each request."""
    database = Database(request.app.state.database_path)
    try:
        yield ArticleRepository(database)
    finally:
        database.close()