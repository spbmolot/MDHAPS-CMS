"""Bounded, offline conversion of WordPress WXR, JSON and CSV into draft candidates."""

import csv
import json
import re
import unicodedata
from collections.abc import Iterator
from html import escape
from html.parser import HTMLParser
from io import StringIO
from typing import Any
from urllib.parse import unquote
from xml.etree import ElementTree

from fastapi import HTTPException

from app.services.cms_sources import HIDDEN, restricted

MAX_BYTES = 2 * 1024 * 1024
MAX_ROWS = 200
MAX_FIELD = 120_000

# Only tags chosen here can reach a draft. Media and remote embeds are not fetched.
ALLOWED = {
    "p",
    "br",
    "strong",
    "em",
    "b",
    "i",
    "h2",
    "h3",
    "h4",
    "ul",
    "ol",
    "li",
    "blockquote",
    "pre",
    "code",
}


class Article(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.html: list[str] = []
        self.text: list[str] = []
        self.hidden: list[str] = []
        self.tags: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in HIDDEN:
            self.hidden.append(tag)
        elif not self.hidden and tag in ALLOWED and len(self.tags) < 48:
            self.html.append(f"<{tag}>")
            if tag != "br":
                self.tags.append(tag)

    def handle_endtag(self, tag: str) -> None:
        if self.hidden:
            if self.hidden[-1] == tag:
                self.hidden.pop()
        elif tag in self.tags:
            while self.tags:
                close = self.tags.pop()
                self.html.append(f"</{close}>")
                if close == tag:
                    break

    def handle_data(self, data: str) -> None:
        if not self.hidden:
            self.html.append(escape(data, quote=False))
            self.text.append(data)

    def render(self, raw: str) -> str:
        self.feed(raw)
        self.close()
        if self.tags:
            self.handle_endtag(self.tags[0])
        if not "".join(self.text).strip():
            return ""
        html = "".join(self.html).strip()
        if "<" not in html:
            html = "<p>" + html.replace("\n", "<br>") + "</p>"
        return html


def _wxr(source: str) -> Iterator[dict[str, str]]:
    # Parse a Unicode string, never bytes with an XML-selected encoding.
    # DTD and entity declarations are rejected before parsing.
    if re.search(r"<!\s*(DOCTYPE|ENTITY)\b", source, re.IGNORECASE):
        raise ValueError
    root = ElementTree.fromstring(source)
    channel = root.find("channel")
    if root.tag != "rss" or channel is None:
        raise ValueError
    version = next(
        (
            node.tag.split("}")[0] + "}"
            for node in channel
            if re.fullmatch(r"\{https?://wordpress\.org/export/1\.[0-2]/\}wxr_version", node.tag)
        ),
        None,
    )
    if not version:
        raise ValueError
    for item in channel.iterfind("item"):
        kind = item.findtext(version + "post_type")
        status = item.findtext(version + "status")
        if (
            kind not in ("page", "post")
            or status not in ("publish", "draft", "pending", "future")
            or item.findtext(version + "post_password")
        ):
            yield {}
            continue
        yield {
            "type": kind or "",
            "slug": item.findtext(version + "post_name") or "",
            "url": item.findtext("link") or "",
            "source_status": status,
            "source_id": item.findtext(version + "post_id") or "",
            "source_site": channel.findtext(version + "base_blog_url")
            or channel.findtext("link")
            or "",
            "title": item.findtext("title") or "",
            "body": item.findtext("{http://purl.org/rss/1.0/modules/content/}encoded") or "",
            "excerpt": item.findtext(version[:-1] + "excerpt/}encoded") or "",
        }


def _rows(source: str, kind: str) -> Iterator[object]:
    if kind == "wxr":
        yield from _wxr(source)
    elif kind == "json":
        items = json.loads(source)
        if isinstance(items, dict):
            items = items.get("items")
        if not isinstance(items, list):
            raise ValueError
        yield from items
    elif kind == "csv":
        rows = csv.DictReader(StringIO(source, newline=""), strict=True)
        fields = rows.fieldnames or []
        if (
            "title" not in fields
            or not {"body", "content"}.intersection(fields)
            or len(set(fields)) != len(fields)
        ):
            raise ValueError
        yield from rows
    else:
        raise ValueError


def _slug(raw: str, index: int, kind: str) -> str:
    value = unicodedata.normalize("NFKD", unquote(raw)).lower()
    ascii_value = value.encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_value)[:255].strip("-")
    return slug or f"{kind}-{index + 1}"


def _candidate(item: object, index: int) -> dict[str, Any]:
    rejected = {"index": index, "issue": "invalid"}
    if not isinstance(item, dict) or None in item:
        return rejected
    if not item:
        return {"index": index, "issue": "skipped"}
    kind = item.get("type") or item.get("content_type_id") or "post"
    if kind not in ("post", "page") or restricted(item):
        return {"index": index, "issue": "skipped"}
    fields = item.get("fields", item)
    if not isinstance(fields, dict):
        return rejected
    if fields is not item and restricted(fields):
        return {"index": index, "issue": "skipped"}
    title = fields.get("title")
    body = fields.get("body", fields.get("content"))
    excerpt = fields.get("excerpt", "")
    raw_slug = item.get("slug") or title
    for value in [title, body, raw_slug, excerpt]:
        if not isinstance(value, str) or len(value) > MAX_FIELD or "\0" in value:
            return rejected
        value.encode("utf-8")
    if not isinstance(title, str) or not isinstance(raw_slug, str) or not title.strip():
        return rejected
    rendered = Article().render(body)
    if not rendered:
        return rejected
    clean = {"title": title.strip(), "body": rendered}
    if excerpt and kind == "post":
        text = Article()
        text.render(excerpt)
        clean["excerpt"] = " ".join(text.text).strip()
    return {"index": index, "type": kind, "slug": _slug(raw_slug, index, kind), "fields": clean}


def parse_export(data: str, kind: str) -> tuple[str, list[dict[str, Any]]]:
    """Use only a small allowlist of content fields, never source ACLs, dates or authors."""
    if len(data.encode("utf-8")) > MAX_BYTES:
        raise HTTPException(413, "too_large")
    source = data.lstrip("\ufeff").strip()
    if kind == "auto":
        kind = (
            "wxr" if source.startswith("<") else "json" if source.startswith(("[", "{")) else "csv"
        )
    result = []
    try:
        if "\0" in source:
            raise ValueError
        for index, item in enumerate(_rows(source, kind)):
            if index >= MAX_ROWS:
                raise HTTPException(413, "too_many")
            result.append(_candidate(item, index))
        if not result:
            raise ValueError
    except (ValueError, RecursionError, ElementTree.ParseError, csv.Error, AssertionError) as exc:
        raise HTTPException(422, "invalid_export") from exc
    return kind, result
