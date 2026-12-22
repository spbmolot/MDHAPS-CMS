"""Opt-in real vector search with a deterministic local HTTP embedding service.

Set MEILISEARCH_TEST_URL, MEILISEARCH_TEST_KEY and MEILISEARCH_TEST_EMBEDDER_HOST
(the host name or address from the Meilisearch process). Only unique test
indexes are created and removed. No model or external API credentials needed.
"""

import asyncio
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from uuid import uuid4

import pytest
from meilisearch.client import Client
from pydantic import SecretStr

import app.core.search as search
from app.config import get_settings
from tests.test_search import create_default_locales, create_post

HOST = os.environ.get("MEILISEARCH_TEST_EMBEDDER_HOST")
URL = os.environ.get("MEILISEARCH_TEST_URL")
pytestmark = pytest.mark.skipif(
    not HOST or not URL, reason="The local Meilisearch vector test is not configured"
)


@pytest.fixture
def embedder():
    calls = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            size = int(self.headers.get("Content-Length", "0"))
            if self.path not in ("/v1/embeddings", "/api/embeddings") or not 0 < size < 32_768:
                self.send_error(400)
                return
            payload = json.loads(self.rfile.read(size))
            text = payload.get("prompt", payload.get("input", ""))
            calls.append((self.path, self.headers.get("Authorization"), payload.get("model"), text))
            vector = [1.0, 0.0, 0.0] if text.startswith(("Orchard", "Сад", "fruit")) else [0.0, 1.0, 0.0]
            body = {"embedding": vector}
            if self.path == "/v1/embeddings":
                body = {"data": [body]}
            response = json.dumps(body).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(response)))
            self.end_headers()
            self.wfile.write(response)

    bind = "127.0.0.1" if HOST in {"127.0.0.1", "localhost"} else "0.0.0.0"
    server = ThreadingHTTPServer((bind, 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://{HOST}:{server.server_port}", calls
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


def test_vector_search_provider_change_and_opt_out(api, embedder, monkeypatch):
    browser, admin = api
    endpoint, calls = embedder
    # Prepare locales before connecting, so locale lifecycle jobs cannot affect
    # any other indexes on the test server.
    monkeypatch.setattr(search, "_meili_client", None)
    monkeypatch.setattr(search, "_settings", None)
    monkeypatch.setattr(search, "_configured_content_indexes", set())
    create_default_locales(browser, admin)
    name = "vector_" + uuid4().hex
    schema = {"name": name, "label": "Vector", "fields": [
        {"name": "title", "type": "text", "label": "Title"},
        {"name": "body", "type": "richtext", "label": "Body"},
    ]}
    assert browser.post("/api/content-types", headers=admin, json=schema).status_code == 201
    names = [f"{name}_en", f"{name}_ru"]
    client = Client(URL, os.environ.get("MEILISEARCH_TEST_KEY"), timeout=10)
    monkeypatch.setattr(search, "_meili_client", client)
    monkeypatch.setattr(search, "_configured_client", client)
    monkeypatch.setattr("app.api.search.get_settings", lambda: search._settings)

    def configure(provider):
        search._settings = get_settings().model_copy(update={
            "search_semantic_enabled": provider is not None,
            "search_semantic_provider": provider or "ollama",
            "search_semantic_ollama_url": endpoint,
            "search_semantic_openai_base_url": endpoint + "/v1",
            "search_semantic_openai_api_key": SecretStr("test-only"),
            "search_semantic_model": "test-multilingual",
            "search_semantic_dimensions": 3,
        })
        search._reset_configured_indexes(client)
        asyncio.run(search.setup_content_indexes(names))

    def find(locale, ratio):
        response = browser.get("/api/search", params={
            "q": "fruit", "content_type": name, "locale": locale, "semantic_ratio": ratio,
        })
        assert response.status_code == 200, response.text
        return [hit["title"] for hit in response.json()["hits"]]

    try:
        configure("ollama")
        create_post(browser, admin, "trees", content_type=name, fields={
            "title": "Orchard", "body": "<p>fresh apples</p>", "tags": ["summer", "tree"],
        })
        create_post(browser, admin, "private", status="draft", content_type=name, fields={
            "title": "Orchard secret", "body": "private",
        })
        response = browser.post(
            f"/api/i18n/content/{name}/trees/translations", headers=admin, json={
                "locale_code": "ru", "fields": {"title": "Сад"}, "status": "published",
            },
        )
        assert response.status_code == 201, response.text
        for task in client.get_tasks({"indexUids": names}).results:
            assert client.wait_for_task(task.uid, 20_000).status == "succeeded"
        assert find("en", 0) == []
        assert find("en", 1) == ["Orchard"]
        assert find("ru", 1) == ["Сад"]
        assert any("fresh apples" in text and "summer" in text for _, _, _, text in calls)
        assert ("/api/embeddings", None, "test-multilingual", "fruit") in calls

        configure("openai")
        assert find("en", 0.75) == ["Orchard"]
        assert find("ru", 1) == ["Сад"]
        assert ("/v1/embeddings", "Bearer test-only", "test-multilingual", "fruit") in calls

        configure(None)
        for uid in names:
            assert not client.index(uid).get_settings().get("embedders")
        assert find("en", 0) == []
    finally:
        for uid in names:
            client.wait_for_task(client.delete_index(uid).task_uid)
