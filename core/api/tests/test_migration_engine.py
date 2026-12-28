"""End-to-end contract for the staged CMS migration API."""

import hashlib
import io
import json
from pathlib import Path

import pytest
from fastapi import HTTPException
from PIL import Image

from app.api import content
from app.services.cms_migration import LIMIT, parse_migration
from app.services.migration_article import safe_url
from tests.test_content_transfer import CONSENT, IMPORT, LIVE, PREVIEW, WXR
from tests.test_permissions import as_user, create_role

DEMOS = Path(__file__).resolve().parents[3] / "examples" / "migration"
LOOKUP = "/api/transfer/media-lookup"


def payload(items, **kw):
    return {**CONSENT, "data": json.dumps(items), "migration": True, **kw}


def pick(index, slug):
    return {"index": index, "slug": slug}


def preview(api, body):
    c, h = api
    response = c.post(PREVIEW, headers=h, json=body)
    assert response.status_code == 200, response.text
    return response.json()["items"]


def test_all_ten_sources_preview_then_import_and_reconcile(api):
    c, h = api
    sources = {
        "csv": "slug,title,body\ncsv,Title,Hello",
        "json": '[{"title":"Title","body":"Body"}]',
        "wxr": WXR,
    }
    for path in DEMOS.iterdir():
        if path.suffix in (".json", ".xml"):
            kind = "wp_rest" if path.stem == "wordpress-rest" else path.stem
            sources[kind] = path.read_text("utf-8")
    assert len(sources) == 10
    for kind, data in sources.items():
        request = {**CONSENT, "migration": True, "data": data}
        result = c.post(PREVIEW, headers=h, json=request)
        assert result.status_code == 200, (kind, result.text)
        assert result.json()["format"] == kind
        rows = result.json()["items"]
        if kind == "wxr":
            assert all(r["issue"] == "skipped" for r in rows[1:])
            assert "Hidden" not in result.text
        index = next(r["index"] for r in rows if not r.get("issue") or r["issue"] == "duplicate")
        slug = kind.replace("_", "-") + "-test"
        request["selection"] = [pick(index, slug)]
        imported = c.post(IMPORT, headers=h, json=request)
        assert imported.status_code == 201, (kind, imported.text)
        dest = "/api/content/" + rows[index]["type"] + "/" + slug
        assert c.get(dest).status_code == 404
        assert c.get(dest, headers=h).json()["status"] == "draft"
        assert preview(api, request)[index]["issue"] == "imported"


def test_resumable_import_relinks_selection_and_tracks_renames(api):
    c, h = api
    source = [
        {
            "title": "Дом",
            "url": "https://OLD.example/home/",
            "type": "page",
            "status": "publish",
            "body": '<a href="../old/?utm_source=x#details">Read</a>',
        },
        {"title": "Статья", "url": "https://old.example/old/", "body": '<a href="/home">Home</a>'},
    ]
    plan = [pick(0, "home"), pick(1, "story")]
    request = payload(source, plan=plan)
    home, article = preview(api, request)
    assert home["target_url"] == "/home" and article["target_url"] == "/blog/story"
    assert 'href="/blog/story#details"' in home["fields"]["body"]
    one = preview(api, payload(source, plan=plan[:1]))[0]
    assert 'href="https://old.example/old/?utm_source=x#details"' in one["fields"]["body"]
    assert "links" in one["warnings"]
    for selected in plan:
        batch = {**request, "selection": [selected]}
        response = c.post(IMPORT, headers=h, json=batch)
        assert response.status_code == 201, response.text
        assert c.post(IMPORT, headers=h, json=batch).status_code == 409
        assert preview(api, request)[selected["index"]]["issue"] == "imported"
    assert 'href="/home"' in c.get(LIVE + "story", headers=h).json()["fields"]["body"]
    assert c.put(LIVE + "story", headers=h, json={"slug": "moved"}).status_code == 200
    source[1]["body"] = "New version"
    row = preview(api, payload(source))[1]
    assert row["issue"] == "imported" and row["slug"] == "moved" and "changed" in row["warnings"]
    fresh = preview(
        api, payload([{"title": "New", "body": '<a href="https://old.example/old">Previous</a>'}])
    )
    assert 'href="/blog/moved"' in fresh[0]["fields"]["body"]
    retry = payload(source, selection=[pick(1, "new")])
    assert c.post(IMPORT, headers=h, json=retry).status_code == 409
    assert "New version" not in c.get(LIVE + "moved", headers=h).text
    assert c.delete(LIVE + "moved", headers=h).is_success
    assert c.post(IMPORT, headers=h, json=retry).status_code == 201


def test_conflicts_and_untrusted_input(api):
    c, h = api
    source = [
        {"title": str(i), "body": "Ok", "slug": s, "type": "page"}
        for i, s in enumerate(["hello", "hello", "hello-2", "blog", "ru", "Привет Мир", "漢字"])
    ]
    source.extend(
        [
            dict(title="Classified", body="Secret", **fields)
            for fields in ({"password": "x"}, {"status": "private"}, {"visibility": "members"})
        ]
    )
    source += [
        {"title": "Test", "url": "https://example.com/", "body": "First"},
        {"title": "Test", "url": "https://example.com/?utm_medium=email", "body": "Second"},
    ]
    rows = preview(api, payload(source))
    assert rows[1]["issue"] == "duplicate" and rows[1]["proposed_slug"] == "hello-3"
    assert rows[3]["issue"] == rows[4]["issue"] == "reserved"
    assert rows[5]["slug"] == "privet-mir"
    assert rows[6]["slug"].startswith("page-") and len(rows[6]["slug"]) > 10
    assert all(r["issue"] == "skipped" and "fields" not in r for r in rows[7:10] + rows[-1:])
    for selection in (
        [pick(3, "blog")],
        [pick(7, "hidden")],
        [pick(400, "bad")],
        [pick(0, "one")] * 2,
        [pick(1, "a/b")],
        [{"index": True, "slug": "yes"}],
    ):
        assert (
            c.post(IMPORT, headers=h, json=payload(source, selection=selection)).status_code == 422
        )
    selected = [pick(1, "hello")]
    assert (
        c.post(
            IMPORT, headers=h, json=payload(source, plan=[pick(1, "bad")], selection=selected)
        ).status_code
        == 422
    )
    assert c.post(IMPORT, headers=h, json=payload(source, selection=selected)).status_code == 201
    assert c.get("/api/content/page/hello", headers=h).json()["fields"]["title"] == "1"


def test_media_lookup_mapping_and_sanitization(api):
    c, h = api
    buf = io.BytesIO()
    Image.new("RGB", (4, 4), "red").save(buf, format="PNG")
    digest = hashlib.sha256(buf.getvalue()).hexdigest()
    post = c.post(
        "/api/media/upload", headers=h, files={"file": ("file.png", buf.getvalue(), "image/png")}
    )
    assert post.is_success, post.text
    local = post.json()["url"]
    assert c.post(LOOKUP, headers=h, json={"digests": [digest, digest, "0" * 64]}).json() == {
        "items": {digest: local}
    }
    remote = "https://old.example/photo.png"
    source = [
        {
            "title": "Photo",
            "url": "https://old.example/photos",
            "body": """
        <script>Stolen</script><p onclick="boom()">Caption</p>
        <a href="javascript:boom()">Text</a><a href="mailto:abc@example.com">Email</a>
        <img src="/photo.png" alt="Text &quot; &lt;" onerror="boom()"><img src="//third.example/pixel">
        <a href="/x?secret=Stolen">No</a>[gallery]""",
        }
    ]
    first = preview(api, payload(source))[0]
    assert first["media"] == [remote] and "<img" not in first["fields"]["body"]
    assert {"media", "markup", "links", "shortcode"} <= set(first["warnings"])
    assert "boom" not in str(first) and "Stolen" not in str(first)
    for invalid in ("/uploads/fake.png", "/api/x", "https://external.example/file.png"):
        assert (
            c.post(PREVIEW, headers=h, json=payload(source, media={remote: invalid})).status_code
            == 422
        )
    request = payload(source, media={remote: local}, selection=[pick(0, "photo")])
    assert c.post(IMPORT, headers=h, json=request).status_code == 201
    body = c.get(LIVE + "photo", headers=h).json()["fields"]["body"]
    assert f'<img src="{local}" alt="Text &quot; &lt;">' in body
    assert "mailto:abc@example.com" in body
    assert "old.example" not in body and "boom" not in body
    role = create_role(c, h, "writer", ["content:write"])
    _, writer = as_user(c, h, "author", role)
    assert c.post(LOOKUP, headers=writer, json={"digests": [digest]}).status_code == 403
    assert c.post(PREVIEW, headers=writer, json=request).status_code == 403


def test_plugin_failure_rolls_back_drafts_and_receipts(api, monkeypatch):
    c, h = api
    selection = [pick(0, "one"), pick(1, "two")]
    request = payload(
        [{"title": s["slug"], "body": "Test"} for s in selection], selection=selection
    )

    async def hook(*args, **kw):
        if kw["slug"] == "two":
            raise HTTPException(503, "Offline")
        return kw["fields"], kw["meta"]

    monkeypatch.setattr(content, "plugins_before_save", hook)
    assert c.post(IMPORT, headers=h, json=request).status_code == 503
    assert all("issue" not in r for r in preview(api, request))
    request["selection"] = selection[:1]
    assert c.post(IMPORT, headers=h, json=request).status_code == 201


def test_migration_limits(api):
    c, h = api
    source = [{"title": f"Post {i}", "body": "Text"} for i in range(1000)]
    assert len(preview(api, payload(source))) == 1000
    batch = [pick(i, f"p-{i}") for i in range(51)]
    assert c.post(IMPORT, headers=h, json=payload(source, selection=batch)).status_code == 422
    assert c.post(PREVIEW, headers=h, json=payload(source, format="csv")).status_code == 422
    for data in ("x" * (LIMIT + 1), json.dumps(source + [source[0]])):
        with pytest.raises(HTTPException) as failure:
            parse_migration(data, "auto")
        assert failure.value.status_code == 413


@pytest.mark.parametrize(
    "url",
    [
        "//evil.example",
        "https://a@b.example",
        "data:image/png,abc",
        "javascript:alert(1)",
        "https://a.example/?%74oken=123",
        "/foo?client_secret=abc",
        "https://example.org/#access_token=123",
        "/foo?secret=x",
        "/a\\b",
        "https://a.example:999999/",
        "https://x.example/\ud800",
    ],
)
def test_discard_untrusted_urls(url):
    assert not safe_url(url)


def test_wordpress_install_id_survives_permalink_changes_and_aliases(api):
    c, h = api
    site = "https://news.example/east"
    row = {
        "id": 712,
        "source_site": site,
        "type": "post",
        "slug": "news",
        "status": "publish",
        "title": {"rendered": "News"},
        "link": site + "/old/",
        "content": {"rendered": "<p>Intro</p>"},
    }
    assert (
        c.post(IMPORT, headers=h, json=payload([row], selection=[pick(0, "news")])).status_code
        == 201
    )
    moved = {**row, "link": site + "/new/", "content": {"rendered": "<p>Updated</p>"}}
    _, same, other = preview(
        api,
        payload(
            [
                moved,
                row,
                {
                    **row,
                    "source_site": "https://news.example/west",
                    "link": "https://news.example/west/other",
                    "slug": "other",
                },
            ]
        ),
    )
    assert same["issue"] == "skipped" and "issue" not in other
    reconciled = preview(api, payload([moved]))[0]
    assert reconciled["issue"] == "imported" and "changed" in reconciled["warnings"]
    wxr = WXR.replace("<channel>", f"<channel><link>{site}</link>").replace(
        "<title>New post</title>", "<title>News</title><wp:post_id>712</wp:post_id>"
    )
    assert preview(api, {**CONSENT, "migration": True, "data": wxr})[0]["issue"] == "imported"
    ref = preview(
        api, payload([{"title": "Reference", "body": f'<a href="{site}/?p=712">News</a>'}])
    )
    assert 'href="/blog/news"' in ref[0]["fields"]["body"]
    assert c.delete(LIVE + "news", headers=h).is_success
    assert (
        c.post(
            IMPORT, headers=h, json=payload([moved], selection=[pick(0, "restored")])
        ).status_code
        == 201
    )


@pytest.mark.parametrize(
    "flag",
    [
        {"is_private": True},
        {"is_password_protected": 1},
        {"post_password": "0"},
        {"password": "false"},
    ],
)
def test_private_fields_are_excluded_in_both_modes(flag):
    from app.services.content_import import parse_export

    data = json.dumps([{"fields": {"title": "Secret", "body": "Hidden", **flag}}])
    assert parse_export(data, "json")[1] == [{"index": 0, "issue": "skipped"}]
    assert parse_migration(data, "auto")[1][0].row == {"index": 0, "issue": "skipped"}


def test_real_multi_batch_recovery_and_cross_batch_links(api):
    c, h = api
    source = [
        {
            "title": f"Story {i}",
            "url": f"https://archive.example/{i}",
            "body": f'<p><a href="/{51-i}">Other story</a></p>',
        }
        for i in range(52)
    ]
    plan = [pick(i, f"story-{i}") for i in range(52)]
    request = payload(source, plan=plan)
    batch = {**request, "selection": plan[:50]}
    created = c.post(IMPORT, headers=h, json=batch)
    assert created.status_code == 201, created.text
    assert len(created.json()["items"]) == 50
    # A retry may arrive after the first response was lost.
    assert c.post(IMPORT, headers=h, json=batch).status_code == 409
    checked = preview(api, request)
    assert all(row.get("issue") == "imported" for row in checked[:50])
    remaining = [plan[row["index"]] for row in checked if not row.get("issue")]
    assert remaining == plan[50:]
    assert c.post(IMPORT, headers=h, json={**request, "selection": remaining}).status_code == 201
    for i in (0, 51):
        draft = c.get(LIVE + f"story-{i}", headers=h).json()
        assert draft["version"] == 1
        assert f'href="/blog/story-{51-i}"' in draft["fields"]["body"]
    assert all(r["issue"] == "imported" for r in preview(api, request))
