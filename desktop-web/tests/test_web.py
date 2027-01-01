import json

import pytest
from fastapi.testclient import TestClient

from linkvault.config import load_or_create_api_key
from linkvault.db.models import ClipResult
from linkvault.web.server import create_app

API_KEY = "web-test-secret"


@pytest.fixture
def app(tmp_path):
    return create_app(
        database_path=tmp_path / "linkvault.sqlite3",
        config_path=tmp_path / "config.json",
        api_key=API_KEY,
        public_url="http://192.168.1.8:8000",
    )


@pytest.fixture
def client(app):
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def headers():
    return {"X-API-Key": API_KEY}


def test_api_requires_key_for_non_loopback_and_health_does_not_disclose_it(client, headers):
    assert client.get("/api/v1/health").status_code == 401
    response = client.get("/api/v1/health", headers=headers)

    assert response.status_code == 200
    assert response.json()["node"] == "LinkVault"
    assert response.json()["api_base_url"] == "http://192.168.1.8:8000/api/v1"
    assert API_KEY not in response.text


def test_api_rejects_bad_key_and_cross_origin_mutation(client):
    assert client.get("/api/v1/health", headers={"X-API-Key": "wrong"}).status_code == 401
    response = client.post(
        "/api/v1/clip",
        headers={"X-API-Key": API_KEY, "Origin": "https://attacker.example"},
        json={"content_text": "offline content"},
    )

    assert response.status_code == 403


def test_clip_accepts_extracted_content_deduplicates_and_supports_patch(client, headers):
    payload = {
        "url": "https://example.test/offline",
        "title": "Offline Android clip",
        "content_markdown": "# Offline Android clip\n\nLocal contentword remains available.",
        "content_text": "Local contentword remains available.",
        "tags": ["mobile"],
    }
    first = client.post("/api/v1/clip", headers=headers, json=payload)
    duplicate = client.post(
        "/api/v1/clip",
        headers=headers,
        json={**payload, "title": "Do not replace saved content", "content_text": "different"},
    )

    assert first.status_code == 201
    assert first.json()["created"] is True
    assert duplicate.json()["created"] is False
    assert duplicate.json()["article"]["title"] == "Offline Android clip"
    article_id = first.json()["article"]["id"]
    updated = client.patch(
        f"/api/v1/articles/{article_id}",
        headers=headers,
        json={"is_read": True, "is_favorite": True, "tags": ["saved"], "user_notes": "sync note"},
    )

    assert updated.status_code == 200
    assert updated.json()["is_read"] is True
    assert updated.json()["is_favorite"] is True
    assert updated.json()["tags"] == ["saved"]
    assert updated.json()["user_notes"] == "sync note"


def test_articles_pagination_and_inclusive_delta_sync(client, headers):
    created = []
    for number in range(3):
        response = client.post(
            "/api/v1/clip",
            headers=headers,
            json={"title": f"Page {number}", "content_text": f"payload {number}"},
        )
        created.append(response.json()["article"])

    page = client.get("/api/v1/articles?limit=2&offset=0", headers=headers).json()
    assert len(page["items"]) == 2
    assert page["total"] == 3
    assert page["has_more"] is True
    assert client.get("/api/v1/articles?limit=2&offset=2", headers=headers).json()["has_more"] is False

    since = created[-1]["updated_at"]
    delta = client.get("/api/v1/articles", params={"since": since}, headers=headers).json()
    assert any(article["id"] == created[-1]["id"] for article in delta["items"])


def test_web_reader_search_notes_and_markdown_sanitization(client, headers):
    response = client.post(
        "/api/v1/clip",
        headers=headers,
        json={
            "title": "Searchable reader story",
            "content_markdown": "Useful body. [unsafe](javascript:alert(1))\n\n<script>alert(1)</script>",
            "content_text": "Useful body searchabletoken",
        },
    )
    article_id = response.json()["article"]["id"]

    home = client.get("/")
    assert "Clip this page" in home.text
    assert "application/manifest+json" not in home.text
    search = client.get("/search", params={"q": "searchabletoken"})
    assert "Searchable reader story" in search.text
    reader = client.get(f"/articles/{article_id}")
    assert "Useful body." in reader.text
    assert 'href="javascript:alert(1)"' not in reader.text
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in reader.text
    assert 'name="user_notes"' in reader.text

    saved = client.post(
        f"/articles/{article_id}/notes",
        data={"user_notes": "browser note"},
        headers={"Origin": "http://testserver"},
    )
    assert saved.status_code == 200
    assert saved.text == "Saved"
    article = client.get("/api/v1/articles", headers=headers).json()["items"][0]
    assert article["user_notes"] == "browser note"


def test_pairing_qr_contains_configured_url_and_key(client, headers, monkeypatch):
    captured = {}

    class FakeQr:
        def save(self, stream, format):
            captured["format"] = format
            stream.write(b"png-data")

    monkeypatch.setattr("linkvault.web.api_v1.qrcode.make", lambda value: captured.setdefault("payload", value) and FakeQr())
    response = client.get("/api/v1/pairing-qr", headers=headers)

    assert response.headers["content-type"] == "image/png"
    assert response.content == b"png-data"
    assert captured["format"] == "PNG"
    assert json.loads(captured["payload"]) == {
        "url": "http://192.168.1.8:8000/api/v1",
        "api_key": API_KEY,
    }


def test_pwa_assets_and_persistent_api_key(tmp_path, client):
    assert client.get("/static/manifest.json").json()["display"] == "standalone"
    assert "fetch" in client.get("/static/sw.js").text
    service_worker = client.get("/sw.js")
    assert service_worker.headers["service-worker-allowed"] == "/"
    assert client.get("/static/style.css").status_code == 200
    assert client.get("/static/htmx.min.js").status_code == 200

    config_path = tmp_path / "first-run" / "config.json"
    first_key = load_or_create_api_key(config_path)
    assert load_or_create_api_key(config_path) == first_key
    assert json.loads(config_path.read_text())["api_key"] == first_key


def test_loopback_address_is_recognized_for_header_bypass():
    from types import SimpleNamespace

    from linkvault.web.api_v1 import _is_loopback

    request = SimpleNamespace(client=SimpleNamespace(host="127.0.0.1"))
    assert _is_loopback(request)


def test_loopback_client_can_use_health_without_api_key(tmp_path):
    application = create_app(
        database_path=tmp_path / "loopback.sqlite3",
        config_path=tmp_path / "loopback-config.json",
        api_key=API_KEY,
        public_url="http://192.168.1.8:8000",
    )
    with TestClient(application, client=("127.0.0.1", 12345)) as loopback_client:
        assert loopback_client.get("/api/v1/health").status_code == 200


def test_url_clipping_uses_injected_offline_extractor(client, headers):
    class MockClipper:
        async def clip(self, url, **kwargs):
            return ClipResult(
                url=url,
                title="Mock fetched article",
                author=None,
                site_name="Example",
                published_date=None,
                content_markdown="# Mock fetched article\n\nMocked offline response.",
                content_text="Mocked offline response.",
                word_count=3,
                estimated_read_min=1,
            )

    client.app.state.clipper = MockClipper()
    response = client.post(
        "/api/v1/clip",
        headers=headers,
        json={"url": "https://example.test/mocked"},
    )

    assert response.status_code == 201
    assert response.json()["article"]["title"] == "Mock fetched article"


def test_duplicate_url_does_not_replace_personal_notes(client, headers):
    created = client.post(
        "/api/v1/clip",
        headers=headers,
        json={"url": "https://example.test/keep", "content_text": "saved content"},
    ).json()["article"]
    client.patch(
        f"/api/v1/articles/{created['id']}",
        headers=headers,
        json={"user_notes": "keep this note"},
    )
    duplicate = client.post(
        "/api/v1/clip",
        headers=headers,
        json={"url": "https://example.test/keep", "content_text": "replacement"},
    ).json()["article"]

    assert duplicate["content_text"] == "saved content"
    assert duplicate["user_notes"] == "keep this note"