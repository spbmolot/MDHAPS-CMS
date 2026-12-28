"""Public export fixtures, access boundaries and malformed input for offline CMS readers."""

import json
from pathlib import Path
from typing import Any

import pytest

from app.services.cms_sources import detect, rows

ROOT = Path(__file__).resolve().parents[3] / "examples"
BAD = {"type": "post", "title": ""}
WP: dict[str, Any] = {
    "type": "post",
    "title": {"rendered": "Caf&eacute; &amp; lunch"},
    "content": {"rendered": "<p>Open</p>"},
    "status": "publish",
}
GHOST = {"title": "Übersicht", "type": "post", "status": "published"}
DRUPAL: dict[str, Any] = {
    "type": "node--page",
    "attributes": {
        "title": "Le jardin",
        "status": True,
        "body": {"processed": "<p>En mai</p>", "value": "Not processed"},
    },
}
JOOMLA: dict[str, Any] = {
    "type": "articles",
    "attributes": {
        "title": "Café",
        "introtext": "<p>El barrio</p>",
        "fulltext": "<p>Fiesta</p>",
        "state": 1,
        "access": 1,
    },
}
FEED = {"version": "https://jsonfeed.org/version/1.1", "title": "Journal"}
ATOM = 'xmlns="http://www.w3.org/2005/Atom"'


def export(kind: str, data: Any) -> list[dict[str, Any]]:
    source = json.dumps(data)
    assert detect(source) == kind
    return list(rows(source, kind))


@pytest.mark.parametrize(
    ("name", "kind", "slugs"),
    [
        ("wordpress-rest.json", "wp_rest", ["reading-corner", "library-access"]),
        ("ghost.json", "ghost", ["colour-lab", "workshop-hours"]),
        ("drupal.json", "drupal", ["jardin-sur-le-toit", "visit"]),
        ("joomla.json", "joomla", ["taller-de-madera"]),
        ("jsonfeed.json", "jsonfeed", ["low-tide"]),
        ("atom.xml", "atom", ["fensterplatz"]),
        ("rss.xml", "rss", ["restoration-school"]),
    ],
)
def test_examples(name: str, kind: str, slugs: list[str]) -> None:
    source = "\ufeff" + (ROOT / "migration" / name).read_text(encoding="utf-8")
    assert detect(source) == kind
    result = list(rows(source, kind))
    assert [row["slug"] for row in result] == slugs
    assert all(
        row["title"] and row["body"].startswith("<p>") and row["source_id"] for row in result
    )
    if len(slugs) == 2:
        assert [row["type"] for row in result] == ["post", "page"]


def test_legacy_detection() -> None:
    assert detect((ROOT / "studio" / "wordpress-demo.xml").read_text(encoding="utf-8")) == "wxr"
    assert detect('title,content\n"Days, nights",Open\n') == "csv"
    assert detect('[{"type":"page","fields":{"title":"Sala","body":"Azul"}}]') == "json"
    assert detect('{"items":[{"title":"Sala","content":"Azul"}]}') == "json"


@pytest.mark.parametrize(
    "source",
    [
        "",
        "\0",
        "title,body",
        "title,title,body\nA,A,B",
        "{",
        "[]",
        '{"data":[]}',
        '{"db":[{},{}]}',
        '{"data":{"posts":{}}}',
        '{"items":"oops"}',
        '{"items":[],"version":"https://jsonfeed.org/version/2"}',
        '{"items":[{"title":"Title","status":"private","status":"publish"}]}',
        '{"items":[{"title":NaN}]}',
        '{"items":[{"type":"page","fields":{"title":"One","body":"Two","attributes":{"access":2}}}]}',
        '[{"fields":{"title":{"rendered":"Hidden"},"body":"Text"}}]',
        '[{"fields":{"title":"One","body":"Two","type":"node--article"}}]',
        '[{"title":"word","html":"<p>Text</p>","visibility":"members"}]',
        '{"items":[{}],"data":[{}]}',
        json.dumps({"data": [DRUPAL, JOOMLA]}),
        json.dumps({"data": [DRUPAL, WP]}),
        json.dumps([WP, {"type": "post", "title": "Title", "body": "Text"}]),
        "<feed><entry/></feed>",
        "<rss><channel/></rss>",
        "<posts><item/></posts>",
        "<rss><channel><item/>",
        '<rss version="0.91"><channel><item/></channel></rss>',
        '<rss xmlns:wp="http://wordpress.org/export/1.2/"><channel><item><wp:status>private</wp:status></item></channel></rss>',
        "<!DOCTYPE rss><rss><channel><item/></channel></rss>",
        '<!DOCTYPE rss [<!ENTITY a "hello">]><rss><channel><item>&a;</item></channel></rss>',
        f'<!DOCTYPE feed SYSTEM "https://example.org/unknown"><feed {ATOM}><entry/></feed>',
        '<rss><channel><item><![CDATA[<!ENTITY test "anything">]]></item></channel></rss>',
        "[" * 85 + "]" * 85,
    ],
)
def test_refuse_invalid_or_ambiguous_inputs(source: str) -> None:
    with pytest.raises(ValueError):
        detect(source)


def test_no_format_override() -> None:
    with pytest.raises(ValueError):
        list(rows(json.dumps([WP]), "ghost"))
    with pytest.raises(ValueError):
        list(rows(f"<entry {ATOM}/>", "rss"))


def test_wordpress_privacy_and_invalid_rows() -> None:
    image = "https://archive.example.org/wp-content/uploads/2024/a.jpg"
    visible = {
        **WP,
        "id": 28,
        "featured_image_url": image,
        "author": 14,
        "link": "https://archive.example.org/home/",
    }
    private = [
        {**WP, key: value}
        for key, value in [
            ("password", "0"),
            ("status", "private"),
            ("status", "trash"),
            ("type", "attachment"),
            ("content", {**WP["content"], "protected": True}),
            ("excerpt", {"protected": True}),
        ]
    ]
    result = export(
        "wp_rest",
        [
            *private,
            {"type": "page", "title": {"rendered": "empty"}, "content": {"rendered": "<p> </p>"}},
            None,
            visible,
        ],
    )
    assert result[:-1] == [{}] * len(private) + [BAD, BAD]
    assert result[-1] == {
        "type": "post",
        "slug": "home",
        "title": "Café & lunch",
        "body": "<p>Open</p>",
        "url": "https://archive.example.org/home/",
        "source_id": "28",
        "source_status": "publish",
        "featured_image_url": image,
    }
    assert export("wp_rest", visible) == [result[-1]]


def test_ghost_visibility_blocks_and_lexical() -> None:
    lexical = {
        "root": {
            "type": "root",
            "children": [
                {
                    "type": "heading",
                    "tag": "h2",
                    "children": [{"type": "extended-text", "text": "Окна < двери", "format": 1}],
                },
                {
                    "type": "paragraph",
                    "children": [
                        {
                            "type": "link",
                            "url": 'https://example.org/?q="x"',
                            "children": [{"type": "text", "text": "Замеры"}],
                        }
                    ],
                },
                {"type": "custom-embed", "html": "<iframe>private data</iframe>"},
            ],
        }
    }
    visible = {**GHOST, "lexical": json.dumps(lexical)}
    page = {"page": 1, "title": "History", "markdown": "A & B"}
    omitted = [
        {**visible, "visibility": "members"},
        {**visible, "visibility": "paid"},
        {**visible, "status": "deleted"},
        {**visible, "html": "<p>A</p><!--members-only--><p>B</p>"},
        {**visible, "lexical": {"root": {"type": "root", "children": [{"type": "paywall"}]}}},
    ]
    result = export(
        "ghost",
        {"data": {"posts": [*omitted, visible, page, {**visible, "html": "<p>Priority</p>"}]}},
    )
    assert result[:-3] == [{}] * len(omitted)
    assert (
        result[-3]["body"]
        == '<h2><strong>Окна &lt; двери</strong></h2><p><a href="https://example.org/?q=&quot;x&quot;">Замеры</a></p>'
    )
    assert result[-3]["warnings"] == ["simplified_format", "partial_content"]
    assert result[-2]["type"] == "page" and result[-2]["body"] == "<p>A &amp; B</p>"
    assert result[-1]["body"] == "<p>Priority</p>" and "warnings" not in result[-1]


def test_ghost_mobiledoc() -> None:
    doc = {
        "version": "0.3.1",
        "markups": [],
        "cards": [["html", {"html": "<p>Outro</p>"}]],
        "sections": [[1, "p", [[0, [], 0, "Plan < 5"]]], [3, "ul", [[[[], 0, "item"]]]], [10, 0]],
    }
    result = export(
        "ghost",
        {
            "db": [
                {
                    "data": {
                        "posts": [
                            {**GHOST, "mobiledoc": json.dumps(doc)},
                            {**GHOST, "mobiledoc": {**doc, "sections": [[10, -1]]}},
                            {
                                **GHOST,
                                "mobiledoc": {
                                    **doc,
                                    "sections": [[10, 0]] * 3,
                                    "cards": [["html", {"html": "x" * 50000}]],
                                },
                            },
                            {**GHOST, "lexical": "{"},
                            {
                                **GHOST,
                                "lexical": {"root": {"type": "paragraph", "children": "text"}},
                            },
                        ]
                    }
                }
            ]
        },
    )
    assert result[0]["body"] == "<p>Plan &lt; 5</p><ul><li>item</li></ul><p>Outro</p>"
    assert result[0]["warnings"] == ["simplified_format"]
    assert result[1:] == [BAD] * 4


def test_json_api_nodes_and_articles() -> None:
    node = DRUPAL["attributes"]
    articles = JOOMLA["attributes"]
    drupal = export(
        "drupal",
        {
            "data": [
                {"type": "user--user", "attributes": {"name": "Someone"}},
                {**DRUPAL, "attributes": {**node, "status": False}},
                {**DRUPAL, "attributes": {**node, "moderation_state": "draft"}},
                {**DRUPAL, "attributes": {**node, "drupal_internal__nid": 88}},
            ],
            "included": [{"type": "user--user", "attributes": {"name": "Someone"}}],
        },
    )
    assert drupal[:3] == [{}] * 3
    assert drupal[3]["url"] == "/node/88" and drupal[3]["body"] == "<p>En mai</p>"
    single = export("drupal", {"data": DRUPAL})
    assert single[0]["type"] == "page"
    joomla = export(
        "joomla",
        {
            "data": [
                {**JOOMLA, "attributes": {**articles, "access": 2}},
                {**JOOMLA, "attributes": {**articles, "state": 0}},
                {**JOOMLA, "attributes": {**articles, "password": "password"}},
                JOOMLA,
            ]
        },
    )
    assert joomla[:3] == [{}] * 3
    assert joomla[-1]["body"] == "<p>El barrio</p>\n<p>Fiesta</p>"
    assert joomla[-1]["excerpt"] == "<p>El barrio</p>"


def test_jsonfeed_accepts_text_or_html_without_faking_empty_content() -> None:
    result = export(
        "jsonfeed",
        {
            **FEED,
            "items": [
                {"id": "1", "content_text": "Планы < 10\nA & B", "url": "https://example.org/plan"},
                {
                    "id": "2",
                    "title": "B",
                    "content_html": "<p>Full</p>",
                    "content_text": "Fallback",
                    "url": "//example.org",
                },
                {"id": "3", "summary": "Summary alone"},
                {"id": "4", "private": True, "content_text": "hidden"},
            ],
        },
    )
    assert result[0]["title"] == "Планы < 10 A & B"
    assert result[0]["body"] == "<p>Планы &lt; 10<br>A &amp; B</p>"
    assert result[0]["warnings"] == ["missing_title"]
    assert result[1]["body"] == "<p>Full</p>" and "url" not in result[1]
    assert result[2:] == [BAD, {}]


def test_rss_and_atom_partial_content() -> None:
    rss = """<rss version="2.0"><channel>
        <item><description>&lt;p&gt;Вести&lt;/p&gt;</description><guid>https://example.org/day</guid></item>
        <item><private>true</private><description>Secret</description></item>
        <item><title>Missing body</title></item>
    </channel></rss>"""
    first, private, empty = list(rows(rss, "rss"))
    assert first["title"] == "Вести" and first["slug"] == "day"
    assert first["warnings"] == ["partial_content", "missing_title"]
    assert private == {} and empty == BAD
    atom = f"""<feed {ATOM} xml:base="https://example.org/news/" xmlns:app="http://www.w3.org/2007/app">
        <entry><title type="html">The &lt;b&gt;garden&lt;/b&gt;</title>
          <link rel="self" href="feed.xml"/><link href="workshop/"/>
          <content type="xhtml"><div xmlns="http://www.w3.org/1999/xhtml">
          <p>Join &amp; <em>learn</em>!</p></div></content></entry>
        <entry><title>Headline</title><content src="https://example.org/body"/><summary>Just an intro.</summary></entry>
        <entry><app:control><app:draft>yes</app:draft></app:control><content>Private</content></entry>
        <entry><title>No body</title><content src="https://example.org/no-network"/></entry>
    </feed>"""
    complete, partial, hidden, invalid = list(rows(atom, "atom"))
    assert (
        complete["title"] == "The garden"
        and complete["url"] == "https://example.org/news/workshop/"
    )
    assert "<p>Join &amp; <em>learn</em>!</p>" in complete["body"]
    assert partial["body"] == "<p>Just an intro.</p>" and partial["warnings"] == ["partial_content"]
    assert hidden == {} and invalid == BAD


@pytest.mark.parametrize("invalid", [None, False, {}, [{}], 42, "", "\0", "\ud800"])
def test_damaged_rows_keep_their_index(invalid: Any) -> None:
    broken = {**WP, "title": {"rendered": invalid}, "content": {"rendered": invalid}}
    assert export("wp_rest", [broken, WP])[0] == BAD
    assert export("ghost", {"data": {"posts": [{**GHOST, "html": invalid}]}}) == [BAD]
    assert export("drupal", {"data": [{**DRUPAL, "attributes": invalid}]}) == [BAD]
    assert export("joomla", {"data": [{**JOOMLA, "attributes": invalid}]}) == [BAD]
    assert export("jsonfeed", {**FEED, "items": [{"content_text": invalid}]}) == [BAD]


def test_image_only_page_can_reach_media_mapping() -> None:
    body = '<p><img src="https://example.org/images/photo.jpg" alt="Garden"></p>'
    pages = [
        {**WP, "type": "page", "content": {"rendered": value}}
        for value in (
            body,
            body.replace("src=", "data-src="),
            "<img/>",
            "<script>" + body + "</script>",
        )
    ]
    first, lazy, empty, hidden = export("wp_rest", pages)
    assert first["body"] == body
    assert lazy["body"] == body.replace("src=", "data-src=")
    assert empty == BAD and hidden == BAD


def test_wp_cli_origin_is_scoped_to_the_installation() -> None:
    site = "https://example.org/subsite"
    entry = {**WP, "id": 23, "source_site": site, "link": site + "/news/"}
    first, damaged, private = export(
        "wp_rest", [entry, {**entry, "source_site": "\ud800"}, {**entry, "post_status": "private"}]
    )
    assert first["source_site"] == site
    assert first["source_id"] == "23"
    assert damaged == BAD
    assert private == {}
