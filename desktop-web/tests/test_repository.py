import sqlite3

import pytest

from linkvault.db.database import Database
from linkvault.db.models import Article
from linkvault.db.repository import ArticleRepository


@pytest.fixture
def repository(tmp_path):
    database = Database(tmp_path / "linkvault.sqlite3")
    yield ArticleRepository(database)
    database.close()


def test_database_uses_wal_and_stores_nullable_url(repository) -> None:
    mode = repository.connection.execute("PRAGMA journal_mode").fetchone()[0]
    article = repository.add(Article(title="Offline note", content_text="A local note"))

    assert mode.lower() == "wal"
    assert article.id is not None
    assert repository.get(article.id).url is None


def test_unique_urls_and_independent_snippets(repository) -> None:
    repository.add(Article(url="https://example.test/", title="First"))
    repository.add(Article(title="Snippet one"))
    repository.add(Article(title="Snippet two"))

    with pytest.raises(sqlite3.IntegrityError):
        repository.add(Article(url="https://example.test/", title="Duplicate"))
    assert len(repository.search("Snippet")) == 2


def test_search_covers_title_body_tags_and_user_notes(repository) -> None:
    article = repository.add(
        Article(
            title="A searchable headline",
            content_text="The body contains quasarword",
            tags=["tagword"],
            user_notes="Remember notephrase",
        )
    )

    for term in ("searchable", "quasarword", "tagword", "notephrase"):
        assert [item.id for item in repository.search(term)] == [article.id]


def test_updates_and_deletes_keep_fts_in_sync(repository) -> None:
    article = repository.add(Article(title="Before update", content_text="oldmarker"))
    article.title = "After update"
    article.content_text = "newmarker"
    repository.update(article)

    assert repository.search("oldmarker") == []
    assert repository.search("newmarker")[0].title == "After update"
    assert repository.delete(article.id)
    assert repository.search("newmarker") == []
    assert not repository.delete(article.id)


def test_empty_or_punctuated_search_is_safe(repository) -> None:
    repository.add(Article(title="Punctuation article", content_text="a useful searchable body"))

    assert repository.search("!!! ???") == []
    assert repository.search("") == []
    assert repository.search("useful !!!")[0].title == "Punctuation article"


def test_unbounded_queries_return_more_than_api_page_size(repository) -> None:
    for index in range(105):
        repository.add(
            Article(
                title=f"Article {index}",
                content_text="desktopsearchmarker",
            )
        )

    assert len(repository.list_articles(limit=None)) == 105
    assert len(repository.search("desktopsearchmarker", limit=None)) == 105