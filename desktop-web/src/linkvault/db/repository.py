"""Article CRUD and FTS5-backed search."""

import json
import re
import sqlite3
from dataclasses import fields
from datetime import datetime, timezone

from linkvault.db.database import Database
from linkvault.db.models import Article, utc_now_iso

_SEARCH_TOKEN = re.compile(r"[\w]+", re.UNICODE)


class ArticleRepository:
    """Persist articles and search their indexed text fields."""

    def __init__(self, database: Database) -> None:
        self.database = database
        self.connection = database.connection

    @staticmethod
    def _from_row(row: sqlite3.Row) -> Article:
        values = dict(row)
        values["tags"] = json.loads(values["tags"])
        for flag in ("is_read", "is_favorite", "is_archived"):
            values[flag] = bool(values[flag])
        return Article(**values)

    def add(self, article: Article) -> Article:
        """Insert an article and return it with its generated database ID."""
        now = utc_now_iso()
        article.created_at = article.created_at or now
        article.updated_at = now
        cursor = self.connection.execute(
            """INSERT INTO articles (
                url, title, author, site_name, content_markdown, content_text,
                user_notes, tags, is_read, is_favorite, is_archived,
                read_time_min, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                article.url,
                article.title,
                article.author,
                article.site_name,
                article.content_markdown,
                article.content_text,
                article.user_notes,
                json.dumps(article.tags, ensure_ascii=False),
                int(article.is_read),
                int(article.is_favorite),
                int(article.is_archived),
                article.read_time_min,
                article.created_at,
                article.updated_at,
            ),
        )
        self.connection.commit()
        article.id = int(cursor.lastrowid)
        return article

    def get(self, article_id: int) -> Article | None:
        row = self.connection.execute("SELECT * FROM articles WHERE id = ?", (article_id,)).fetchone()
        return self._from_row(row) if row else None

    def get_by_url(self, url: str) -> Article | None:
        """Return the article saved for a URL, if it already exists."""
        row = self.connection.execute("SELECT * FROM articles WHERE url = ?", (url,)).fetchone()
        return self._from_row(row) if row else None

    def list_articles(
        self, limit: int | None = 50, offset: int = 0, since: datetime | None = None
    ) -> list[Article]:
        """List newest articles, optionally including updates at or after `since`."""
        parameters: list[object] = []
        query = "SELECT * FROM articles"
        if since is not None:
            if since.tzinfo is None:
                since = since.replace(tzinfo=timezone.utc)
            since_value = since.astimezone(timezone.utc).isoformat(timespec="microseconds")
            query += " WHERE updated_at >= ?"
            parameters.append(since_value)
        query += " ORDER BY updated_at DESC, id DESC"
        if limit is not None:
            query += " LIMIT ?"
            parameters.append(max(1, limit))
        if offset > 0:
            if limit is None:
                query += " LIMIT -1"
            query += " OFFSET ?"
            parameters.append(offset)
        rows = self.connection.execute(query, parameters).fetchall()
        return [self._from_row(row) for row in rows]

    def count_articles(self, since: datetime | None = None) -> int:
        """Count all articles, or only those updated at or after `since`."""
        if since is None:
            row = self.connection.execute("SELECT COUNT(*) FROM articles").fetchone()
        else:
            if since.tzinfo is None:
                since = since.replace(tzinfo=timezone.utc)
            since_value = since.astimezone(timezone.utc).isoformat(timespec="microseconds")
            row = self.connection.execute(
                "SELECT COUNT(*) FROM articles WHERE updated_at >= ?", (since_value,)
            ).fetchone()
        return int(row[0])

    def update(self, article: Article) -> Article:
        """Update an existing article; raise `ValueError` if it does not exist."""
        if article.id is None:
            raise ValueError("An article ID is required for update")
        article.updated_at = utc_now_iso()
        values = {item.name: getattr(article, item.name) for item in fields(Article)}
        self.connection.execute(
            """UPDATE articles SET
                url = ?, title = ?, author = ?, site_name = ?, content_markdown = ?,
                content_text = ?, user_notes = ?, tags = ?, is_read = ?,
                is_favorite = ?, is_archived = ?, read_time_min = ?, updated_at = ?
            WHERE id = ?""",
            (
                values["url"],
                values["title"],
                values["author"],
                values["site_name"],
                values["content_markdown"],
                values["content_text"],
                values["user_notes"],
                json.dumps(values["tags"], ensure_ascii=False),
                int(values["is_read"]),
                int(values["is_favorite"]),
                int(values["is_archived"]),
                values["read_time_min"],
                values["updated_at"],
                article.id,
            ),
        )
        if self.connection.execute("SELECT changes()").fetchone()[0] == 0:
            self.connection.rollback()
            raise ValueError(f"Article {article.id} does not exist")
        self.connection.commit()
        return article

    def delete(self, article_id: int) -> bool:
        cursor = self.connection.execute("DELETE FROM articles WHERE id = ?", (article_id,))
        self.connection.commit()
        return cursor.rowcount > 0

    def search(self, query: str, limit: int | None = 50) -> list[Article]:
        """Search indexed fields, treating punctuation as separators, not FTS syntax."""
        tokens = _SEARCH_TOKEN.findall(query)
        if not tokens:
            return []
        safe_query = " AND ".join(f'"{token.replace(chr(34), chr(34) * 2)}"' for token in tokens)
        statement = """SELECT articles.* FROM articles_fts
            JOIN articles ON articles.id = articles_fts.rowid
            WHERE articles_fts MATCH ?
            ORDER BY bm25(articles_fts), articles.id DESC"""
        parameters: tuple[object, ...] = (safe_query,)
        if limit is not None:
            statement += " LIMIT ?"
            parameters += (max(1, limit),)
        rows = self.connection.execute(statement, parameters).fetchall()
        return [self._from_row(row) for row in rows]