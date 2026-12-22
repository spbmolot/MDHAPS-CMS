"""Semantic (hybrid) search: embedder index settings and the semantic_ratio contract."""

import asyncio

import pytest
from pydantic import ValidationError

import app.core.search as core_search
from app.config import Settings, get_settings
from tests.test_search import create_default_locales, create_post


def semantic_settings(enabled=True):
    return get_settings().model_copy(update={"search_semantic_enabled": enabled})


def test_private_rebuild_has_its_own_bounded_task_wait(monkeypatch):
    from types import SimpleNamespace

    waits = []
    settings = get_settings().model_copy(update={"meilisearch_reindex_timeout_seconds": 125})
    index = SimpleNamespace(add_documents=lambda docs, primary_key: SimpleNamespace(task_uid=12))

    async def configured(name):
        pass

    def wait(uid, timeout):
        waits.append((uid, timeout))
        return SimpleNamespace(status="succeeded" if len(waits) < 3 else "failed")

    monkeypatch.setattr(core_search, "_settings", settings)
    monkeypatch.setattr(core_search, "setup_content_index", configured)
    monkeypatch.setattr(core_search, "get_content_index", lambda name: index)
    monkeypatch.setattr(core_search, "get_meilisearch", lambda: SimpleNamespace(wait_for_task=wait))
    stage = "mdhaps-stage-" + "a" * 32 + "-12"
    for name in (stage, "post_ja"):
        asyncio.run(core_search.index_content_batch([{"id": "1"}], name, strict=True))
    with pytest.raises(RuntimeError, match="indexing failed"):
        asyncio.run(core_search.index_content_batch([{"id": "1"}], stage, strict=True))
    assert waits == [(12, 125_000), (12, 60_000), (12, 125_000)]


def patch_public_search(monkeypatch):
    calls = []

    async def setup_content_indexes(index_names):
        pass

    async def search_content(query, index_names, filters=None, sort=None, limit=20, offset=0, hybrid=None):
        calls.append({"index_names": list(index_names), "hybrid": hybrid})
        return {"hits": [], "estimatedTotalHits": 0, "processingTimeMs": 1}

    monkeypatch.setattr("app.api.search.setup_content_indexes", setup_content_indexes)
    monkeypatch.setattr("app.api.search.search_content", search_content)
    return calls


def enable_semantic(monkeypatch):
    settings = semantic_settings(enabled=True)
    monkeypatch.setattr("app.api.search.get_settings", lambda: settings)
    return settings


def test_index_settings_have_no_embedders_when_feature_disabled():
    settings = core_search.content_index_settings(semantic_settings(enabled=False))

    assert "embedders" not in settings


def test_index_settings_include_ollama_embedder_when_enabled():
    settings = core_search.content_index_settings(semantic_settings(enabled=True))

    embedder = settings["embedders"]["default"]
    assert embedder["source"] == "ollama"
    assert embedder["url"] == "http://host.docker.internal:11434/api/embeddings"
    assert embedder["model"] == "bge-m3"
    template = embedder["documentTemplate"]
    for field in ("title", "excerpt", "body"):
        assert f"{{{{doc.{field}" in template
    assert "truncatewords" in template
    assert "tags" in template


def test_embedder_settings_follow_configuration():
    custom = get_settings().model_copy(update={
        "search_semantic_enabled": True,
        "search_semantic_ollama_url": "http://10.0.0.5:11434/",
        "search_semantic_model": "custom-model",
        "search_semantic_embedder": "multilingual",
    })

    embedder = core_search.content_index_settings(custom)["embedders"]["multilingual"]
    assert embedder["url"] == "http://10.0.0.5:11434/api/embeddings"
    assert embedder["model"] == "custom-model"


def test_hybrid_params_reach_meilisearch_for_single_index(monkeypatch):
    captured = {}

    class FakeIndex:
        def search(self, query, params):
            captured.update(params)
            return {"hits": [], "estimatedTotalHits": 0, "processingTimeMs": 1}

    class FakeClient:
        def index(self, uid):
            return FakeIndex()

    monkeypatch.setattr(core_search, "_meili_client", FakeClient())
    hybrid = {"embedder": "default", "semanticRatio": 0.5}

    asyncio.run(core_search.search_content("zebra", ["post_en"], hybrid=hybrid))

    assert captured["hybrid"] == hybrid


def test_hybrid_rejected_for_multiple_indexes(monkeypatch):
    class FakeClient:
        def index(self, uid):
            raise AssertionError("must not search")

    monkeypatch.setattr(core_search, "_meili_client", FakeClient())

    with pytest.raises(ValueError):
        asyncio.run(
            core_search.search_content(
                "zebra", ["post_en", "page_en"], hybrid={"embedder": "default", "semanticRatio": 0.5}
            )
        )


def test_semantic_ratio_requires_content_type_when_multiple_types(api, monkeypatch):
    client, headers = api
    create_default_locales(client, headers)
    create_post(client, headers)
    enable_semantic(monkeypatch)
    patch_public_search(monkeypatch)

    response = client.get("/api/search", params={"q": "hello", "semantic_ratio": 0.5})

    assert response.status_code == 400
    assert "content_type" in response.json()["detail"]


def test_semantic_ratio_rejected_when_feature_disabled(api, monkeypatch):
    client, headers = api
    create_default_locales(client, headers)
    create_post(client, headers)
    patch_public_search(monkeypatch)

    response = client.get(
        "/api/search", params={"q": "hello", "semantic_ratio": 0.5, "content_type": "post"}
    )

    assert response.status_code == 400
    assert "not enabled" in response.json()["detail"]


def test_semantic_ratio_proxied_for_single_content_type(api, monkeypatch):
    client, headers = api
    create_default_locales(client, headers)
    create_post(client, headers)
    enable_semantic(monkeypatch)
    calls = patch_public_search(monkeypatch)

    response = client.get(
        "/api/search", params={"q": "hello", "semantic_ratio": 0.7, "content_type": "post"}
    )

    assert response.status_code == 200, response.text
    assert calls[-1]["index_names"] == ["post_en"]
    assert calls[-1]["hybrid"] == {"embedder": "default", "semanticRatio": 0.7}


def test_search_without_semantic_ratio_sends_no_hybrid(api, monkeypatch):
    client, headers = api
    create_default_locales(client, headers)
    create_post(client, headers)
    enable_semantic(monkeypatch)
    calls = patch_public_search(monkeypatch)

    response = client.get("/api/search", params={"q": "hello", "content_type": "post"})

    assert response.status_code == 200
    assert calls[-1]["hybrid"] is None


def test_semantic_ratio_zero_is_like_no_parameter_when_feature_disabled(api, monkeypatch):
    """0.0 means keywords only, so it is valid even with the feature off: no 400, no hybrid."""
    client, headers = api
    create_default_locales(client, headers)
    create_post(client, headers)
    calls = patch_public_search(monkeypatch)

    response = client.get(
        "/api/search", params={"q": "hello", "semantic_ratio": 0.0, "content_type": "post"}
    )

    assert response.status_code == 200, response.text
    assert calls[-1]["hybrid"] is None


def test_semantic_ratio_zero_sends_no_hybrid_when_feature_enabled(api, monkeypatch):
    """The docs fix 0.0 as 'keywords only, same as the parameter absent': hybrid is not sent."""
    client, headers = api
    create_default_locales(client, headers)
    create_post(client, headers)
    enable_semantic(monkeypatch)
    calls = patch_public_search(monkeypatch)

    response = client.get(
        "/api/search", params={"q": "hello", "semantic_ratio": 0.0, "content_type": "post"}
    )

    assert response.status_code == 200, response.text
    assert calls[-1]["hybrid"] is None


def test_openai_compatible_rest_adapter_is_explicit_and_masks_secret():
    with pytest.raises(ValidationError):
        Settings(search_semantic_provider="openai", search_semantic_enabled=True)
    settings = Settings(
        search_semantic_enabled=True,
        search_semantic_provider="openai",
        search_semantic_openai_base_url="https://embeddings.example.org/v1/",
        search_semantic_model="local-model",
        search_semantic_openai_api_key="test-opaque-key",
        search_semantic_dimensions=256,
    )
    assert "test-opaque-key" not in repr(settings)
    assert "test-opaque-key" not in settings.model_dump_json()
    adapter = core_search.embedders_settings(settings)["default"]
    assert adapter["source"] == "rest"
    assert adapter["url"] == "https://embeddings.example.org/v1/embeddings"
    assert adapter["request"] == {"input": "{{text}}", "model": "local-model"}
    assert adapter["response"] == {"data": [{"embedding": "{{embedding}}"}]}
    assert adapter["apiKey"] == "test-opaque-key"
    assert adapter["dimensions"] == 256


def test_opt_out_removes_only_managed_embeddings():
    from types import SimpleNamespace

    old = core_search.embedders_settings(semantic_settings(enabled=True))
    old["manual"] = {"source": "userProvided", "dimensions": 3}
    index = SimpleNamespace(
        uid="post_en", http=SimpleNamespace(get=lambda path: {"embedders": old})
    )
    assert core_search._stale_embedders(index, {}) == {"default": None}
    assert core_search._stale_embedders(index, {"default": {}}) == {}


def test_failed_embedder_settings_are_not_cached_or_exposed(monkeypatch):
    from types import SimpleNamespace

    index = SimpleNamespace(
        uid="sample_en",
        http=SimpleNamespace(get=lambda path: {}),
        update_settings=lambda options: SimpleNamespace(task_uid=75),
    )
    client = SimpleNamespace(
        index=lambda uid: index,
        wait_for_task=lambda uid, timeout: SimpleNamespace(status="failed", error="private"),
    )
    monkeypatch.setattr(core_search, "_settings", semantic_settings())
    monkeypatch.setattr(core_search, "_meili_client", client)
    with pytest.raises(RuntimeError, match="configuration failed") as exc:
        asyncio.run(core_search.setup_content_index("sample_en"))
    assert "private" not in str(exc.value)
    assert "sample_en" not in core_search._configured_content_indexes
