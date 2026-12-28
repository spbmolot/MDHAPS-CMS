"""Exercise the real transfer state machine with isolated Redis and no public network."""

import asyncio
import io
import json
from unittest.mock import Mock
from urllib.parse import parse_qs

import pytest
from fastapi import HTTPException
from PIL import Image
from redis.exceptions import ConnectionError as RedisConnectionError
from sqlalchemy import select

from app.api import content
from app.config import get_settings
from app.db.core_models import Media
from app.db.models.audit import AuditLog
from app.db.session import get_session_context
from app.services import domain_proof as proof
from app.services import transfer_images as images
from app.services import transfer_stage as stage
from tests.test_api_keys import auth_key, create_key
from tests.test_content_transfer import IMPORT, LIVE, PREVIEW, WXR
from tests.test_permissions import as_user, create_role

BASE = "/api/transfer"
STAGE = BASE + "/stage"
DOMAIN = BASE + "/domain"
START = DOMAIN + "/challenge"
SITE = "https://source.example/blog"
PHOTO = SITE + "/wp-content/uploads/flower.png"
SETUP = {"site": "source.example/blog", "method": "wordpress", "rights": True}
SCAN = {"kind": "wordpress", "limit": 1, "media": True}


def picture(color="red"):
    output = io.BytesIO()
    Image.new("RGB", (2, 2), color).save(output, format="PNG")
    return output.getvalue()


def post(api, path, **params):
    client, headers = api
    return client.post(path, headers=headers, json=params)


def issue(api):
    res = post(api, START, **SETUP)
    assert res.status_code == 200, res.text
    assert "no-store" in res.headers["cache-control"]
    body = res.json()
    assert body["site"] == SITE and len(body["value"]) == 43
    assert 0 < body["expires_in"] <= 900
    return body["id"], body["value"]


def payload(identifier, **changes):
    return {"migration": True, "rights": True, "stage": identifier, **changes}


def get(api, path):
    return api[0].get(path, headers=api[1])


async def events():
    async with get_session_context() as session:
        return [
            (row.action, row.payload)
            for row in await session.scalars(
                select(AuditLog).where(AuditLog.action.startswith("transfer."))
            )
        ]


async def media():
    async with get_session_context() as session:
        return list(await session.scalars(select(Media.url)))


@pytest.fixture
def origin(monkeypatch):
    """The transport boundary is the only stub. Exercise actual proof checks and parsers."""
    source = {"token": "", "calls": [], "feed": b""}

    def transport(self, path, types, limit, **kw):
        if source.get("check_budget"):
            self._begin()
        source["calls"].append(path)
        if path == "/blog/wp-json/mdhaps/v1/ownership":
            return json.dumps({"proof": source["token"]}).encode(), {
                "content-type": "application/json"
            }
        assert self.verified, path
        if path == "/robots.txt":
            return b"", {}
        if path == "/blog/":
            html = (
                b'<html><head><link rel="https://api.w.org/" href="/blog/wp-json/"></head></html>'
            )
            return html, {"content-type": "text/html"}
        if path == "/blog/feed/":
            return source["feed"], {"content-type": "application/rss+xml"}
        if "catalog" in source and path.startswith("/blog/wp-json/wp/v2/"):
            endpoint, raw_query = path.rsplit("/", 1)[-1].split("?", 1)
            params = parse_qs(raw_query)
            assert params["status"] == ["publish"] and params["context"] == ["view"]
            total = source["catalog"][endpoint]
            size = int(params["per_page"][0])
            start = (int(params["page"][0]) - 1) * size
            rows = [
                {
                    "id": i + (0 if endpoint == "posts" else 10000),
                    "type": endpoint[:-1],
                    "status": "publish",
                    "slug": f"{endpoint}-{i}",
                    "title": {"rendered": f"{endpoint} {i}"},
                    "content": {
                        "rendered": "<p>Text</p>",
                        "protected": i in source.get("protected", ()),
                    },
                }
                for i in range(start + 1, min(start + size, total) + 1)
            ]
            return json.dumps(rows).encode(), {
                "x-wp-total": str(total),
                "x-wp-totalpages": str((total + size - 1) // size),
            }
        if path.startswith("/blog/wp-json/wp/v2/pages?"):
            return b"[]", {"x-wp-total": "0", "x-wp-totalpages": "0"}
        if path.startswith("/blog/wp-json/wp/v2/posts?"):
            row = {
                "id": 1,
                "type": "post",
                "status": "publish",
                "slug": "flower",
                "link": SITE + "/flower",
                "title": {"rendered": "Flower"},
                "content": {
                    "rendered": '<p>Text</p><img src="'
                    + PHOTO
                    + '"><img src="https://other.example/pixel.png"><script>bad()</script>'
                    '<form><textarea>private-prefill</textarea><img src="/blog/wp-content/uploads/never.png"></form>'
                    "<select><option>private-choice</option></select>"
                },
            }
            return json.dumps([row]).encode(), {"x-wp-total": "1", "x-wp-totalpages": "1"}
        if path == "/blog/wp-content/uploads/flower.png":
            return picture(), {"content-type": "image/png"}
        pytest.fail(f"Unexpected source request: {path}")

    monkeypatch.setattr(proof.Remote, "_request", transport)
    return source


def verified(api, origin):
    identifier, origin["token"] = issue(api)
    res = post(api, DOMAIN + "/" + identifier + "/verify")
    assert res.status_code == 200, res.text
    return identifier


def test_rights_and_confirmation_are_mandatory_in_both_modes(api):
    for body in ({"data": WXR}, {"data": WXR, "migration": True}):
        assert post(api, PREVIEW, **body).json()["detail"] == "rights_required"
        assert post(api, PREVIEW, rights=1, **body).status_code == 422
        assert post(api, IMPORT, rights=True, **body).json()["detail"] == "confirmation_required"
        assert post(api, IMPORT, rights=True, confirm="true", **body).status_code == 422
    assert post(api, STAGE).json()["detail"] == "rights_required"
    assert post(api, START, **{**SETUP, "rights": False}).status_code == 422
    assert get(api, LIVE + "new-post").status_code == 404


def test_unverified_no_content_no_network_and_limited_attempts(api, origin):
    for site in ("http://source.example", "example.org?x=a", "127.0.0.1", "u:p@source.example"):
        assert post(api, START, **{**SETUP, "site": site}).status_code == 422
    identifier, token = issue(api)
    path = DOMAIN + "/" + identifier
    assert post(api, path + "/scan", **SCAN).status_code == 409
    assert post(api, PREVIEW, **payload(identifier)).status_code == 409
    assert not origin["calls"]
    for _ in range(5):
        assert post(api, path + "/verify").json()["detail"] == "proof_failed"
    origin["token"] = token
    assert post(api, path + "/verify").status_code == 429
    assert origin["calls"] == ["/blog/wp-json/mdhaps/v1/ownership"] * 5
    records = asyncio.run(events())
    assert sum(key == "transfer.verify_failed" for key, _ in records) == 5
    assert token not in str(records)


def test_verified_requires_fresh_proof_after_revocation(api, origin):
    identifier = verified(api, origin)
    origin["calls"].clear()
    origin["token"] = ""
    path = DOMAIN + "/" + identifier + "/scan"
    assert post(api, path, **SCAN).status_code == 202
    status = get(api, STAGE + "/" + identifier).json()
    assert status["state"] == "failed" and status["error"] == "proof_failed"
    assert origin["calls"] == ["/blog/wp-json/mdhaps/v1/ownership"]
    assert post(api, path, **SCAN).status_code == 409
    assert post(api, PREVIEW, **payload(identifier)).status_code == 409
    assert not asyncio.run(media())


def test_domain_private_selection_and_no_remote_replay(api, origin):
    origin["check_budget"] = True
    identifier = verified(api, origin)
    status_path = STAGE + "/" + identifier
    assert post(api, DOMAIN + "/" + identifier + "/scan", **SCAN).status_code == 202
    status = get(api, status_path).json()
    assert status["state"] == "ready", status
    assert status["requests"] == len(origin["calls"]) == 8
    assert origin["token"] not in str(status)
    origin["calls"].clear()
    body = payload(identifier)
    for invalid in (
        {"format": "auto"},
        {"data": WXR},
        {"media": {}},
        {"include_media": ["/photo.jpg"]},
    ):
        assert post(api, PREVIEW, **body, **invalid).status_code == 422
    result = post(api, PREVIEW, **body)
    assert result.status_code == 200, result.text
    assert result.json()["format"] == "wp_rest"
    assert "bad()" not in result.text
    assert "private-prefill" not in result.text and "private-choice" not in result.text
    private = result.json()["media"][PHOTO]
    assert private.startswith(status_path + "/media/")
    assert private in result.json()["items"][0]["fields"]["body"]
    assert get(api, private).content == picture()
    assert not asyncio.run(media())
    deselected = post(api, PREVIEW, **body, include_media=[]).json()
    assert not deselected["media"] and "<img" not in deselected["items"][0]["fields"]["body"]
    selection = [{"index": 0, "slug": "flower"}]
    assert post(api, IMPORT, **body, selection=selection).status_code == 422
    assert not asyncio.run(media())
    imported = post(api, IMPORT, **body, selection=selection, confirm=True)
    assert imported.status_code == 201, imported.text
    url = imported.json()["media"][PHOTO]
    assert url.startswith("/uploads/") and asyncio.run(media()) == [url]
    draft = get(api, LIVE + "flower").json()
    assert draft["status"] == "draft"
    assert url in draft["fields"]["body"] and "/api/transfer" not in str(draft)
    assert api[0].get(LIVE + "flower").status_code == 404
    assert post(api, IMPORT, **body, selection=selection, confirm=True).status_code == 409
    assert not origin["calls"]
    assert api[0].delete(status_path, headers=api[1]).status_code == 204
    assert get(api, private).status_code == 404
    assert asyncio.run(media()) == [url]
    records = asyncio.run(events())
    assert "transfer.scan_ready" in str(records)
    assert origin["token"] not in str(records) and PHOTO not in str(records)


def test_wordpress_large_collection_includes_pages_and_reports_remaining(api, origin):
    origin["catalog"] = {"posts": 1000, "pages": 30}
    identifier = verified(api, origin)
    path = DOMAIN + "/" + identifier + "/scan"
    assert post(api, path, kind="wordpress", limit=1000).status_code == 202
    status = get(api, STAGE + "/" + identifier).json()
    assert status["state"] == "ready"
    assert status["wp_counts"] == {
        "posts": {"total": 1000, "included": 970, "skipped": 0, "remaining": 30},
        "pages": {"total": 30, "included": 30, "skipped": 0, "remaining": 0},
    }
    origin["calls"].clear()
    preview = post(api, PREVIEW, **payload(identifier)).json()
    assert preview["wp_counts"] == status["wp_counts"]
    items = preview["items"]
    assert len(items) == 1000
    assert sum(r.get("type") == "page" for r in items) == 30
    assert [r["type"] for r in items[:4]] == ["post", "page", "post", "page"]
    assert not origin["calls"]


@pytest.mark.parametrize("wp_type", ["posts", "pages"])
def test_single_wordpress_type_omits_other_endpoint_and_counts_protected(api, origin, wp_type):
    origin["catalog"] = {wp_type: 6}
    origin["protected"] = {1, 3}
    identifier = verified(api, origin)
    path = DOMAIN + "/" + identifier + "/scan"
    assert post(api, path, kind="wordpress", wp_type=wp_type, limit=3).status_code == 202
    status = get(api, STAGE + "/" + identifier).json()
    assert status["wp_counts"] == {
        wp_type: {"total": 6, "included": 3, "skipped": 2, "remaining": 1}
    }
    items = post(api, PREVIEW, **payload(identifier)).json()["items"]
    assert [r["slug"] for r in items] == [f"{wp_type}-{i}" for i in (2, 4, 5)]
    assert all(r["type"] == wp_type[:-1] for r in items)


def test_wordpress_limit_one_still_reports_both_collections(api, origin):
    origin["catalog"] = {"posts": 10, "pages": 8}
    identifier = verified(api, origin)
    path = DOMAIN + "/" + identifier + "/scan"
    assert post(api, path, kind="wordpress", wp_type="both", limit=1).status_code == 202
    status = get(api, STAGE + "/" + identifier).json()
    assert status["wp_counts"] == {
        "posts": {"total": 10, "included": 1, "skipped": 0, "remaining": 9},
        "pages": {"total": 8, "included": 0, "skipped": 0, "remaining": 8},
    }


def test_wordpress_empty_and_invalid_selections(api, origin):
    identifier = verified(api, origin)
    origin["calls"].clear()
    path = DOMAIN + "/" + identifier + "/scan"
    for invalid in ("drafts", "media/1", ["pages"], ""):
        assert post(api, path, kind="wordpress", wp_type=invalid).status_code == 422
    assert post(api, path, kind="feed", wp_type="pages", feed_path="/blog/feed/").status_code == 422
    assert not origin["calls"]
    assert post(api, path, kind="wordpress", wp_type="pages").status_code == 202
    status = get(api, STAGE + "/" + identifier).json()
    assert status["state"] == "failed" and status["error"] == "wp_empty"
    assert status["wp_counts"] == {
        "pages": {"total": 0, "included": 0, "skipped": 0, "remaining": 0}
    }
    assert post(api, PREVIEW, **payload(identifier)).status_code == 409


def test_feed_rejects_cross_scope_and_truncates_review_and_apply(api, origin):
    identifier = verified(api, origin)
    path = DOMAIN + "/" + identifier + "/scan"
    calls = len(origin["calls"])
    for bad in (
        "https://other.example",
        "/feed",
        "/blog//other",
        "/blog/../root",
        "/blog/%2E%2e",
        "/blog/feed?a",
        "/blog/feed#b",
    ):
        assert post(api, path, kind="feed", feed_path=bad).status_code == 422
    assert post(api, path, kind="feed", media=True, feed_path="/blog/feed/").status_code == 422
    assert len(origin["calls"]) == calls
    origin[
        "feed"
    ] = b'<rss version="2.0"><channel><item><title>First</title><description>Hi</description></item><item><title>Second</title><description>Later</description></item></channel></rss>'
    assert post(api, path, kind="feed", limit=1, feed_path="/blog/feed/").status_code == 202
    body = payload(identifier)
    res = post(api, PREVIEW, **body)
    assert res.status_code == 200, res.text
    assert len(res.json()["items"]) == 1 and "Later" not in res.text
    assert (
        post(api, IMPORT, **body, selection=[{"index": 1, "slug": "no"}], confirm=True).status_code
        == 422
    )


def test_private_file_images_rollback_dedupe_and_authorization(api, monkeypatch):
    c, h = api
    reader_role = create_role(c, h, "transfer-role", ["content:write", "media:write:own"])
    _, other = as_user(c, h, "othereditor", reader_role)
    assert c.post(START, headers=other, json=SETUP).status_code == 403
    assert c.get(BASE + "/wordpress-plugin", headers=other).status_code == 403
    res = post(api, STAGE, rights=True)
    assert res.status_code == 200, res.text
    identifier = res.json()["id"]
    path = STAGE + "/" + identifier
    assert c.get(path, headers=other).status_code == 404
    assert c.delete(path, headers=other).status_code == 204
    assert get(api, path).status_code == 200

    def upload(data, mime="image/png"):
        return c.post(path + "/media", headers={**h, "Content-Type": mime}, content=data)

    assert upload(b"<svg></svg>").status_code == 422
    assert upload(picture(), "image/jpeg").status_code == 422
    assert upload(picture(), "image/svg+xml").status_code == 422
    red = upload(picture() + b"secret").json()["url"]
    assert upload(picture()).json()["url"] == red
    blue = upload(picture("blue")).json()["url"]
    assert blue != red
    assert c.get(red).status_code in (401, 403)
    assert c.get(red, headers=other).status_code == 404
    stored = get(api, red)
    assert stored.content == picture() and "no-store" in stored.headers["cache-control"]
    assert stored.headers["x-content-type-options"] == "nosniff"
    assert not asyncio.run(media())
    rows = [
        {"title": "Test " + k, "body": f'<p>Hello</p><img src="/{k}.png">'}
        for k in ("red", "blue", "again")
    ]
    body = payload(
        identifier,
        data=json.dumps(rows),
        media={"/red.png": red, "/blue.png": blue, "/again.png": red},
    )
    assert c.post(PREVIEW, headers=other, json=body).status_code == 404
    assert post(api, PREVIEW, **{**body, "stage": None}).status_code == 422
    assert (
        post(api, PREVIEW, **{**body, "media": {"/red.png": red[:-64] + "0" * 64}}).status_code
        == 422
    )
    assert post(api, PREVIEW, **body).status_code == 200
    assert not asyncio.run(media())
    selection = [{"index": 0, "slug": "one"}]

    async def fail(*args, **kwargs):
        raise HTTPException(503, "Plugin offline")

    uploads = get_settings().uploads_dir
    originals = set(uploads.rglob("*"))
    with monkeypatch.context() as patch:
        patch.setattr(content, "plugins_before_save", fail)
        assert post(api, IMPORT, **body, selection=selection, confirm=True).status_code == 503
    assert not asyncio.run(media()) and set(uploads.rglob("*")) == originals
    saved = post(api, IMPORT, **body, selection=selection, confirm=True)
    assert saved.status_code == 201, saved.text
    assert list(saved.json()["media"]) == ["/red.png"]
    url = saved.json()["media"]["/red.png"]
    assert asyncio.run(media()) == [url]
    again = post(api, IMPORT, **body, selection=[{"index": 2, "slug": "two"}], confirm=True)
    assert again.status_code == 201, again.text
    assert again.json()["media"] == {"/again.png": url}
    assert asyncio.run(media()) == [url]
    assert post(api, STAGE, rights=True).status_code == 200
    assert get(api, red).status_code == get(api, blue).status_code == 404
    assert post(api, PREVIEW, **body).status_code == 404


def test_stage_quota_and_unavailable_storage_fail_closed(api, origin, monkeypatch):
    for _ in range(12):
        issue(api)
    assert post(api, START, **SETUP).status_code == 429
    monkeypatch.setattr(stage, "client", Mock(side_effect=RedisConnectionError("not available")))
    assert post(api, START, **SETUP).status_code == 503
    assert not origin["calls"]


def test_expiry_and_cancellation_cannot_resurrect_jobs(api):
    async def check():
        owner = "unique-test-account"
        first = await stage.start(owner, state="scanning")
        with pytest.raises(HTTPException) as expired:
            stage.check(json.dumps({**first, "expires": 1}), first["id"])
        assert expired.value.status_code == 404
        newer = await stage.update(owner, first, requests=stage.MAX_REQUESTS)
        with pytest.raises(HTTPException) as stale:
            await stage.update(owner, first, state="ready")
        assert stale.value.status_code == 409
        with pytest.raises(HTTPException) as over:
            await stage.RequestBudget(owner, newer, "a")._ticket()
        assert over.value.status_code == 429
        assert await stage.cancel(owner, newer["id"])
        with pytest.raises(HTTPException) as cancelled:
            await stage.update(owner, newer, state="ready", fields={"export": "leak"})
        assert cancelled.value.status_code == 404
        assert await stage.client().exists(stage.stage_key(owner)) == 0
        fresh = await stage.start(owner, state="scanning")
        budget = stage.RequestBudget(owner, fresh, "b")
        await asyncio.to_thread(budget.before_request)
        assert budget.state["requests"] == 1
        assert await stage.cancel(owner, fresh["id"])
        with pytest.raises(HTTPException):
            await asyncio.to_thread(budget.before_request)

    asyncio.run(check())


def test_image_processing_limits_and_metadata(monkeypatch):
    monkeypatch.setattr(images, "MAX_PIXELS", 3)
    with pytest.raises(HTTPException):
        images.clean(picture(), "image/png")
    monkeypatch.setattr(images, "MAX_PIXELS", 4)
    img = images.clean(picture() + b"exif_data", "image/png")
    assert b"exif_data" not in img.data
    monkeypatch.setattr(images, "MAX_TOTAL", len(img.data) - 1)
    with pytest.raises(HTTPException) as large:
        images.add({"images": {}, "size": 0}, img, {})
    assert large.value.status_code == 413


def test_api_key_cannot_inherit_human_workspace_or_proof(api, origin):
    client, admin = api
    key = auth_key(create_key(client, admin, ["write:content"])["key"])
    identifier, _ = issue(api)
    assert client.post(START, headers=key, json=SETUP).status_code == 403
    assert client.post(DOMAIN + "/" + identifier + "/verify", headers=key).status_code == 403
    assert client.get(STAGE + "/" + identifier, headers=key).status_code == 403
    assert client.delete(STAGE + "/" + identifier, headers=key).status_code == 403
    assert get(api, STAGE + "/" + identifier).status_code == 200
    assert not origin["calls"]


def test_expired_proof_prevents_scan_even_during_review_ttl(api, origin):
    identifier = verified(api, origin)
    owner = get(api, "/api/auth/me").json()["id"]

    async def expire_proof():
        current = await stage.read(owner, identifier)
        await stage.update(owner, current, proof_until=1)

    asyncio.run(expire_proof())
    origin["calls"].clear()
    result = post(api, DOMAIN + "/" + identifier + "/scan", **SCAN)
    assert result.status_code == 410 and result.json()["detail"] == "proof_expired"
    assert not origin["calls"]


def test_server_abort_before_final_commit_discards_new_files(api, monkeypatch, tmp_path):
    from sqlalchemy.ext.asyncio import AsyncSession

    from app.api import media as local_media

    path = tmp_path / "only.png"
    monkeypatch.setattr(local_media, "get_upload_dir", lambda: tmp_path)
    monkeypatch.setattr(get_settings(), "uploads_dir", tmp_path)

    async def exercise():
        async with get_session_context() as session:

            async def fail_commit(self):
                assert path.is_file()
                raise RuntimeError("simulated commit failure")

            monkeypatch.setattr(AsyncSession, "commit", fail_commit)
            with pytest.raises(RuntimeError, match="simulated commit failure"):
                await images.commit(session, {path: picture()})
            assert not path.exists()

    asyncio.run(exercise())
