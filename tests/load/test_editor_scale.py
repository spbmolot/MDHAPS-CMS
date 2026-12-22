"""Safety, concurrency and stale-result checks for the synthetic editor workload."""

import asyncio
import json
from contextlib import AsyncExitStack
from unittest.mock import AsyncMock

import httpx
import pytest

import editor_scale as scale


@pytest.mark.parametrize(
    "url",
    [
        "postgresql://example.org/mdhaps_scale_1",
        "postgresql://127.0.0.1/live",
        "postgresql://127.0.0.1/mdhaps_scale_1?host=remote",
        "postgresql://127.0.0.1/mdhaps_scale_1%2F..",
        "postgresql://127.0.0.1@remote/mdhaps_scale_1",
    ],
)
def test_lab_guard(url):
    with pytest.raises(ValueError):
        scale.lab_url(url)
    uri = "postgresql+asyncpg://user@127.0.0.1:5432/mdhaps_scale_1"
    assert scale.lab_url(uri) == uri.replace("+asyncpg", "")


def test_external_integrations_stop_preparation_before_any_accounts_are_inserted():
    db = AsyncMock()
    db.fetchval.side_effect = [True, True]
    with pytest.raises(ValueError, match="webhooks"):
        asyncio.run(scale.prepare(db, 100000, 32))
    db.transaction.assert_not_called()


@pytest.mark.parametrize("failure", [None, "conflict", "stale", "live", "full"])
def test_editors_cross_a_write_barrier_and_verify_exact_current_links(failure):
    posts = {
        scale.draft(i): {
            "id": scale.uid(scale.draft(i)),
            "slug": scale.draft(i),
            "status": "published" if failure == "live" and i == 0 else "draft",
            "publish_at": None,
            "unpublish_at": None,
            "version": 1,
            "fields": {"body": "<p>Source</p>"},
        }
        for i in range(2)
    }
    writes = []

    async def respond(request):
        path, params = request.url.path, request.url.params
        if path.startswith("/api/content/post/"):
            slug = path.split("/")[-1]
            post = posts[slug]
            if request.method == "PUT":
                assert post["status"] == "draft"
                data = json.loads(request.content)
                assert data["expected_version"] == post["version"]
                writes.append(slug)
                await asyncio.sleep(0)
                if failure == "conflict" and slug == scale.draft(0):
                    return httpx.Response(409)
                post["version"] += 1
                post["fields"].update(data["fields"])
                assert post["fields"]["body"].count("scale-check-") == 1
            return httpx.Response(200, json=post)
        if path == scale.AUDIT:
            assert params["background"] == "true"
            issues = []
            if slug := params.get("q"):
                post = posts[slug]
                version = post["version"] - int(failure == "stale")
                link = scale.marker(list(posts).index(slug), version)
                issues.append({"id": post["id"], "detail": link})
            data = {
                "audit_status": {
                    "generation": len(writes),
                    "state": "ready",
                    "mode": "full"
                    if not writes or failure == "full"
                    else "incremental",
                },
                "checked": 1 if slug else 100000,
                "languages": list(scale.TEXT),
                "issues": issues,
                "total": len(issues),
            }
        elif path == "/api/calendar":
            data = {"items": [{}], "more": True}
        else:
            assert path in {"/api/editor-content/post", "/api/i18n/center"}
            data = {
                "total": 100000,
                "page": int(params["page"]),
                "items": [{"translations": {params.get("locale", "en"): {}}}],
            }
        return httpx.Response(200, json=data)

    async def run():
        async with AsyncExitStack() as stack:
            clients = [
                await stack.enter_async_context(
                    httpx.AsyncClient(
                        base_url="http://127.0.0.1:8049",
                        transport=httpx.MockTransport(respond),
                    )
                )
                for _ in posts
            ]
            return await scale.exercise(clients, 100000, 2, 3)

    result = asyncio.run(run())
    assert result["ok"] == (failure is None)
    if failure == "live":
        assert result["operations"]["save"]["missed"] == 2
        assert set(writes) == {scale.draft(1)}
    elif failure == "conflict":
        assert result["workload"]["error_types"] == {"409": 2}
    elif failure == "stale":
        assert result["operations"]["verify"]["errors"] == 2
    elif failure == "full":
        assert result["operations"]["settle"]["errors"] == 1
    else:
        assert result["peak_in_flight"]["save"] == 2
        assert result["workload"]["requests"] == 2 * 2 * 6
        assert result["operations"]["verify"]["requests"] == 2
        assert writes == list(posts) * 2
