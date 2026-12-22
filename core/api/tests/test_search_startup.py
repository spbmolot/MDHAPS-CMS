from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from app.core import search
from app.services import search_indexer


@pytest.mark.asyncio
async def test_cold_reader_never_changes_existing_settings_or_needs_writer(monkeypatch):
    indexes = Mock(return_value={"results": [SimpleNamespace(uid="post_en")], "total": 1})
    client = SimpleNamespace(get_indexes=indexes)
    monkeypatch.setattr(search, "_meili_client", client)
    monkeypatch.setattr(search, "_configured_client", None)
    monkeypatch.setattr(search, "_configured_content_indexes", set())
    monkeypatch.setattr(search, "_readable_content_indexes", set())
    setup = AsyncMock()
    monkeypatch.setattr(search_indexer, "setup_content_indexes", setup)
    for _ in range(2):
        await search_indexer.ensure_public_indexes(["post_en"])
    indexes.assert_called_once()
    setup.assert_not_awaited()
    assert not search._configured_content_indexes


@pytest.mark.asyncio
async def test_create_missing_public_index_rechecks_after_acquiring_writer(api, monkeypatch):
    probes = AsyncMock(side_effect=[{"post_en", "page_en"}, {"page_en"}])
    monkeypatch.setattr(search_indexer, "missing_public_indexes", probes)
    created = []

    async def setup(missing):
        await search.write_guard.get()()
        created.append(missing)

    monkeypatch.setattr(search_indexer, "setup_content_indexes", setup)
    await search_indexer.ensure_public_indexes(["post_en", "page_en"])
    assert created == [{"page_en"}]
    assert search.write_guard.get() is None
