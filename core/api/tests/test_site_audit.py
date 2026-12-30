"""Site audit and reverse impact paths on real CMS records."""
import json
from pathlib import Path
from typing import Any

import pytest

from app.api import site_audit
from app.config import get_settings
from app.services.localization import overlay_translation_fields
from app.services.site_audit import (
    Audit,
    Catalog,
    Reference,
    heading_fallback,
    inspect_values,
    missing_page_heading,
)
from app.services.themes import save_theme_settings
from tests.test_editorial import act
from tests.test_i18n import create_locale, create_post, create_translation
from tests.test_page_builder import example
from tests.test_permissions import as_user, create_role

URL = "/api/site-audit"


def test_block_background_uploads_are_checked_at_every_viewport() -> None:
    key = ("page", "home")
    catalog = Catalog(
        False, "studio.invalid", set(), {key: {"id": "home"}}, set(), {"/uploads/tablet.webp"}
    )
    design = {
        "backgroundImage": "/uploads/desktop.jpg",
        "tablet": {"backgroundImage": "/uploads/tablet.webp"},
        "mobile": {"backgroundImage": "/uploads/mobile.avif"},
    }
    audit = Audit(catalog)
    audit.visit(key, {"blocks": [{"type": "hero", "_design": design}]}, [])
    assert [(i["code"], i["path"]) for i in audit.issues if i["group"] == "links"] == [
        ("broken_link", "blocks[0]._design.backgroundImage"),
        ("broken_link", "blocks[0]._design.mobile.backgroundImage"),
    ]

    # Incomplete drafts may contain invalid overrides; don't treat them as content.
    draft = {"tablet": [], "mobile": {"url": "/bad", "backgroundImage": {}}}
    assert inspect_values({"blocks": [{"type": "hero", "_design": draft}]}, []) == ([], [])


def test_responsive_covers_and_page_title_supply_one_visible_heading_per_screen() -> None:
    key = ("page", "home")
    catalog = Catalog(True, "studio.invalid", set(), {key: {"id": "home"}}, set(), set())

    def headings(blocks: list[dict[str, Any]], title: str = "") -> list[tuple[str, str]]:
        audit = Audit(catalog)
        audit.visit(key, {"title": title, "blocks": blocks}, [])
        return [(i["code"], i["path"]) for i in audit.issues if i["group"] == "headings"]

    desktop = {"type": "hero", "title": "Wide", "_design": {"tablet": {"hidden": True}}}
    small = {
        "type": "hero",
        "title": "Narrow",
        "_design": {"hidden": True, "tablet": {"hidden": False}},
    }
    second = {"type": "hero", "title": "More"}
    assert not headings([{"type": "pricing"}], "Pricing")
    assert not headings([desktop], "Fallback")
    assert headings([desktop]) == [("missing_h1", "title")]
    assert not headings([desktop, small, second])
    assert headings([desktop, {**small, "title": ""}]) == [("missing_h1", "blocks[1].title")]
    phone = {**small, "_design": {"hidden": True, "mobile": {"hidden": False}}}
    assert headings([desktop, phone]) == [("missing_h1", "title")]  # No tablet heading.
    assert not headings([desktop, phone], "Tablet")
    catalog.studio = False
    assert headings([desktop, small]) == [("missing_h1", "title")]
    assert not headings([desktop, small], "Fallback")
    assert not headings([second])


def test_heading_fallback_preserves_overlay_semantics_without_private_data():
    source = {
        "body": "<p></p>",
        "content": "private body",
        "blocks": [
            {
                "type": "hero",
                "title": "private cover",
                "_design": {"hidden": True, "tablet": {"hidden": False, "backgroundImage": "private"}},
            },
            {"type": "text", "text": "private text"},
            {"type": "hero", "title": "", "_design": {"mobile": {"hidden": True}}},
        ],
    }
    alternatives = [
        {},
        {"blocks": [], "title": "  "},
        {"title": "Translated", "blocks": []},
        {"blocks": [{"type": "hero", "title": "New cover"}]},
        {"body": "Translated body"},
        {"body": "<p></p>", "content": "Translated content"},
    ]
    for body in (None, "private text", "<p></p>"):
        source["body"] = body
        fallback = heading_fallback("page", source)
        assert "private" not in json.dumps(fallback)
        for fields in alternatives:
            for studio in (False, True):
                expected = missing_page_heading(overlay_translation_fields(source, fields), studio)
                assert missing_page_heading(overlay_translation_fields(fallback, fields), studio) == expected


@pytest.mark.parametrize("theme", ["default", "studio"])
def test_partial_page_translation_preserves_source_heading_rules(api, tmp_path, monkeypatch, theme):
    client, admin = api
    monkeypatch.setattr(get_settings(), "config_dir", tmp_path)
    save_theme_settings(get_settings(), {"active": theme})
    create_locale(client, admin, "en", "English", "English", is_default=True)
    create_locale(client, admin)
    types = example("content-types")
    next(f for f in types["page"]["fields"] if f["name"] == "title")["required"] = False
    assert client.post("/api/content-types/import", headers=admin, json=types).is_success
    hero = {"type": "hero", "title": "Opening cover"}
    original = {"blocks": [hero]}
    if theme == "studio":
        hero["_design"] = {"tablet": {"hidden": True}, "mobile": {"hidden": False}}
    else:
        original["body"] = "<p>Private article body</p>"
    page = {"slug": "opening", "status": "published", "fields": original}
    response = client.post("/api/content/page", headers=admin, json=page)
    assert response.is_success, response.text
    translation = {"locale_code": "ru", "status": "published", "fields": {"meta_description": "Описание"}}
    response = client.post("/api/i18n/content/page/opening/translations", headers=admin, json=translation)
    assert response.is_success, response.text

    def headings(*, refresh=False):
        response = client.get(URL, headers=admin, params={"group": "headings", "refresh": refresh})
        assert response.is_success, response.text
        assert "Private article body" not in response.text
        return {(i["locale"], i["code"], i["path"]) for i in response.json()["issues"]}

    assert headings() == {("", "missing_h1", "title"), ("ru", "missing_h1", "title")}
    # A source-only fix must repair the inherited heading on the next incremental pass.
    updated = {"fields": {"blocks": [{"type": "hero", "title": "All screens"}], "body": "<p></p>"}}
    assert client.put("/api/content/page/opening", headers=admin, json=updated).is_success
    assert headings() == headings(refresh=True) == set()


def test_studio_audit_matches_real_theme_routes():
    # The same addresses are checked over HTTP by examples/studio/smoke.py.
    routes = Path(__file__).resolve().parents[3] / "examples/studio/routes.json"
    entries = {
        key: {"status": "published"}
        for key in (("page", "home"), ("service", "house"), ("specialist", "vera"), ("post", "one"))
    }
    catalog = Catalog(True, "studio.invalid", {"ru", "xy"}, entries, {"consultation"}, set())

    def resolve(path):
        return catalog.resolve(("page", "home"), Reference("url", path))

    for path, expected in json.loads(routes.read_text("utf-8")).items():
        assert resolve(path)[1] == ("" if expected == 200 else "broken_link"), path
    assert resolve("https://studio.invalid/ar/services/house#staff") == (None, "broken_link")
    assert resolve("/blog/one") == (None, "broken_link")
    assert resolve("/services/house?lang=fr") == (("service", "house"), "")
    assert resolve("/specialists/vera?lang=ja") == (("specialist", "vera"), "")
    catalog.studio = False
    assert resolve("/ar/blog/one") == (("post", "one"), "")
    assert resolve("/services/house") == (None, "broken_link")
    assert resolve("/ar/forms/consultation") == (None, "")


def test_saved_pages_links_metadata_headings_and_languages(api):
    client, admin = api
    create_locale(client, admin, "en", "English", "English", is_default=True)
    create_locale(client, admin)
    one = create_post(
        client,
        admin,
        "first",
        fields={
            "title": "Same",
            "body": '<h1>Second</h1><h4></h4><a href="/blog/gone?key=secret">bad</a><a href="/blog/draft">draft</a><a href="javascript:alert(1)">x</a><a href="https://another.example/path">other</a>',
        },
    )
    two = create_post(
        client,
        admin,
        "second",
        fields={
            "title": "Same",
            "body": '<a href="/ru/blog/first?next=1">link</a>',
            "excerpt": "An excerpt",
        },
    )
    create_post(client, admin, "draft", status="draft")
    create_translation(
        client,
        admin,
        "second",
        "ru",
        status="published",
        fields={"title": "Пример", "body": '<a href="/blog/first">X</a>'},
    )
    result = client.get(URL, headers=admin, params={"published": "true"})
    assert result.status_code == 200, result.text
    data = result.json()
    assert data["checked"] == 2 and data["flagged"] == 2
    filtered = client.get(URL, headers=admin, params={"published": True, "group": "links"}).json()
    assert filtered["checked"] == 2 and filtered["flagged"] == 1 and filtered["total"] == 3
    assert filtered["counts"] == data["counts"]
    assert data["counts"] == {"links": 3, "headings": 3, "metadata": 4, "languages": 1}
    assert "secret" not in result.text and "alert(1)" not in result.text
    assert {i["code"] for i in data["issues"] if i["id"] == one["id"]} == {
        "draft_link",
        "broken_link",
        "invalid_link",
        "duplicate_title",
        "missing",
        "extra_h1",
        "empty_heading",
        "heading_gap",
        "no_description",
    }
    ru = client.get(
        URL, headers=admin, params={"group": "languages", "locale": "ru", "q": "FIRST"}
    ).json()
    assert ru["total"] == 1 and ru["issues"][0]["code"] == "missing"
    assert (
        client.get(URL + "/catalog?q=SECOND", headers=admin).json()["items"][0]["id"] == two["id"]
    )
    impact = client.get(URL + "/impact/" + one["id"], headers=admin).json()
    assert len(impact["affected"]) == 1
    assert {hit["locale"] for hit in impact["affected"][0]["references"]} == {"", "ru"}
    assert impact["outgoing"][0]["slug"] == "draft"
    create_translation(client, admin, "first", "ru", status="published")
    assert not client.get(URL, headers=admin, params={"q": "first", "group": "languages"}).json()[
        "total"
    ]


def test_cycles_and_transitive_links(api):
    client, admin = api
    target = create_post(
        client, admin, "alpha", fields={"title": "A", "body": '<a href="/blog/third">C</a>'}
    )
    create_post(client, admin, "bravo", fields={"title": "B", "body": '<a href="alpha#top">A</a>'})
    create_post(
        client,
        admin,
        "third",
        fields={"title": "C", "body": '<a href="https://example.com/blog/bravo">B</a>'},
    )
    create_post(client, admin, "unrelated", fields={"title": "D", "body": "alpha"})
    data = client.get(URL + "/impact/" + target["id"], headers=admin).json()
    assert [(r["slug"], r["depth"]) for r in data["affected"]] == [("bravo", 1), ("third", 2)]
    assert data["affected"][1]["via"] == data["affected"][0]["id"]
    assert [r["slug"] for r in data["outgoing"]] == ["third"]


def test_structured_relations_use_type_and_full_field_path():
    keys = [("page", "home"), ("service", "house"), ("specialist", "vera"), ("page", "vera")]
    catalog = Catalog(
        True,
        "studio.invalid",
        {"ru", "en"},
        {key: {"id": key[1] + key[0], "status": "published"} for key in keys},
        {"consultation"},
        set(),
    )
    audit = Audit(catalog)
    audit.visit(
        keys[0],
        {"blocks": [{"type": "grid", "items": ["house", "unknown"]}]},
        [
            {
                "name": "blocks",
                "type": "blocks",
                "block_types": [
                    {
                        "name": "grid",
                        "children": [
                            {
                                "name": "items",
                                "type": "array",
                                "item": {"type": "relation", "relation_type": "service"},
                            }
                        ],
                    }
                ],
            }
        ],
    )
    audit.visit(
        keys[1],
        {"team": {"member": "vera"}},
        [
            {
                "name": "team",
                "type": "object",
                "children": [{"name": "member", "type": "relation", "relation_type": "specialist"}],
            }
        ],
    )
    impacted = audit.impact(keys[2])["affected"]
    assert [hit["depth"] for hit in impacted] == [1, 2]
    assert impacted[1]["references"][0]["path"] == "blocks[0].items[0]"
    assert not audit.impact(keys[3])["affected"]
    assert [hit["path"] for hit in audit.issues if hit["code"] == "broken_relation"] == [
        "blocks[0].items[1]"
    ]
    for ref in (
        "/ru/forms/consultation",
        "/en/home",
        "/services/house?lang=en",
        "mailto:hi@example.org",
        "https://outside.invalid:443/x",
    ):
        assert catalog.resolve(keys[0], Reference("url", ref))[1] == ""
    for ref in (
        "javascript:x",
        "//",
        "http://",
        "https://x:bad/test",
        "/ru/forms/none",
        "/uploads/gone.jpg",
    ):
        assert catalog.resolve(keys[0], Reference("url", ref))[1]


def test_no_access_and_unknown_content(api):
    client, admin = api
    _, user = as_user(
        client, admin, "analyst", create_role(client, admin, "reports", ["analytics:read"])
    )
    for suffix in ("", "/catalog", "/impact/unknown"):
        assert client.get(URL + suffix).status_code in (401, 403)
        assert client.get(URL + suffix, headers=user).status_code == 403
    assert client.get(URL + "/impact/unknown", headers=admin).status_code == 404
    assert client.get(URL + "?page=0", headers=admin).status_code == 422


def test_paging_filters_and_malformed_html(api):
    client, admin = api
    create_post(
        client,
        admin,
        "links",
        fields={"title": "links", "body": "".join(f'<a href="/gone-{n}">a</a>' for n in range(42))},
    )
    create_post(client, admin, "legacy", fields={"title": "old", "body": "<![broken]>"})
    first = client.get(URL + "?group=links", headers=admin).json()
    last = client.get(URL + "?group=links&page=2", headers=admin).json()
    assert first["total"] == 42 and len(first["issues"]) == 40 and len(last["issues"]) == 2


def test_report_reused_across_queries_and_invalidated_by_content_and_language(api, monkeypatch):
    client, admin = api
    create_locale(client, admin, "en", "English", "English", is_default=True)
    create_locale(client, admin)
    target = create_post(client, admin)
    source = create_post(
        client, admin, "news", fields={"title": "Новости", "body": '<a href="/blog/hello">x</a>'}
    )
    original = site_audit.scan
    calls = []

    async def record(*args):
        calls.append(1)
        return await original(*args)

    monkeypatch.setattr(site_audit, "scan", record)

    def report(path=""):
        result = client.get(URL + path, headers=admin)
        assert result.status_code == 200, result.text
        return result.json()

    graph = "/impact/" + target["id"]
    assert report()["counts"]["languages"] == 2
    assert report("?q=НОВОСТИ&locale=ru&group=languages")["flagged"] == 1
    assert report("/catalog?q=ноВОсти")["total"] == 1
    assert report(graph)["affected"][0]["id"] == source["id"]
    assert len(calls) == 1

    create_translation(client, admin, "hello", "ru", status="published")
    assert report()["counts"]["languages"] == 1
    assert client.put("/api/i18n/locales/ru", headers=admin, json={"is_active": False}).is_success
    assert report()["counts"]["languages"] == 0
    assert client.put(
        "/api/content/post/news",
        headers=admin,
        json={
            "expected_version": source["version"],
            "fields": {"title": "Other", "body": "Replaced"},
        },
    ).is_success
    assert not report(graph)["affected"]
    assert len(calls) == 4
    assert report("?refresh=true")["checked"] == 2
    assert len(calls) == 5


def test_working_links_are_checked_per_user_without_changing_shared_edges(api):
    client, admin = api
    _, reader = as_user(
        client, admin, "reader", create_role(client, admin, "desk", ["content:read"])
    )
    create_post(client, admin)
    target = create_post(client, admin, "target")
    path = URL + "/impact/" + target["id"]
    assert not client.get(path, headers=reader).json()["affected"]
    act(
        client,
        admin,
        "save",
        fields={"title": "Unreleased", "body": '<a href="/blog/target">test</a>'},
    )
    assert client.get(path, headers=admin).json()["affected"][0]["references"][0]["revision"]
    assert not client.get(path, headers=reader).json()["affected"]
    act(client, admin, "save", fields={"title": "New", "body": "No more links"})
    assert not client.get(path, headers=admin).json()["affected"]


def test_dependency_paging_preserves_full_counts_and_cross_page_paths(api):
    client, admin = api
    target = create_post(
        client,
        admin,
        fields={"title": "Root", "body": '<a href="/blog/first">1</a><a href="/blog/second">2</a>'},
    )
    first = create_post(
        client, admin, "first", fields={"title": "First", "body": '<a href="/blog/hello">root</a>'}
    )
    second = create_post(
        client, admin, "second", fields={"title": "Second", "body": '<a href="/blog/first">1</a>'}
    )
    url = URL + "/impact/" + target["id"]
    page = client.get(url + "?limit=1&incoming_page=2&outgoing_page=2", headers=admin).json()
    assert page["affected_total"] == page["outgoing_total"] == 2
    assert page["direct_total"] == 1
    assert len(page["affected"]) == len(page["outgoing"]) == 1
    assert page["outgoing"][0]["id"] == page["affected"][0]["id"] == second["id"]
    assert page["affected"][0]["via"] == first["id"]
    assert page["affected"][0]["via_title"] == "First"
    assert client.get(url + "?limit=0", headers=admin).status_code == 422


def test_text_block_shortcut_respects_nested_tags_and_parser_boundaries():
    body = (
        "<h2><p>Title</p></h2>"
        + "<p>Long article</p>" * 60
        + '<!-- <p><a href="/hidden">Comment</a></p> -->'
        + '<p><a href="/visible">x</a></p><h2><p> </p></h2>'
        + "<script>const sample = '<p>script</p>';</script>"
        + '<div><img src="/photo.png"></div>'
    )
    refs, headings = inspect_values({"body": body}, [])
    assert [r.value for r in refs] == ["/visible", "/photo.png"]
    assert headings == [("body", "empty_heading")]
