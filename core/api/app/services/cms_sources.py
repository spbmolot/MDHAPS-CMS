"""Offline, source-specific readers. Final HTML and URL policies live in migration_article.

Adapters return one result per source record, including placeholders for skipped
or invalid rows. Never return whole CMS records, user data, or access metadata.
"""

import csv
import json
import re
from collections.abc import Iterable
from html import escape
from html.parser import HTMLParser
from io import StringIO
from typing import Any
from urllib.parse import urljoin, urlsplit
from xml.etree import ElementTree as ET

Record = dict[str, Any]
ATOM = "{http://www.w3.org/2005/Atom}"
XHTML = "{http://www.w3.org/1999/xhtml}"
XML_BASE = "{http://www.w3.org/XML/1998/namespace}base"
RSS_BODY = "{http://purl.org/rss/1.0/modules/content/}encoded"
WXR = re.compile(r"\{https?://wordpress\.org/export/1\.[012]/\}wxr_version")
JOOMLA = ("articles", "article", "com_content.article")
FEED_VERSIONS = ("https://jsonfeed.org/version/1", "https://jsonfeed.org/version/1.1")
PARTIAL = "partial_content"
SIMPLE = "simplified_format"

# Discard the complete subtree, including prefills, form results and tracking pixels.
# Void inputs have no subtree and are never emitted by the HTML allowlist.
HIDDEN = frozenset(
    {
        "script",
        "style",
        "iframe",
        "object",
        "svg",
        "template",
        "noscript",
        "form",
        "textarea",
        "select",
        "datalist",
        "output",
    }
)


def _unique(pairs: list[tuple[str, Any]]) -> Record:
    result: Record = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result


def _invalid_number(value: str) -> None:
    raise ValueError("Invalid JSON number")


def _check_depth(value: Any, depth: int = 0) -> None:
    if depth > 64:
        raise ValueError("JSON is too deeply nested")
    for child in value.values() if isinstance(value, dict) else value:
        if isinstance(child, list | dict):
            _check_depth(child, depth + 1)


def _loads(data: str) -> Any:
    try:
        parsed = json.loads(data, object_pairs_hook=_unique, parse_constant=_invalid_number)
        if isinstance(parsed, list | dict):
            _check_depth(parsed)
        return parsed
    except RecursionError as exc:
        raise ValueError("JSON is too deeply nested") from exc


def _string(value: object) -> str:
    return value.strip() if isinstance(value, str) else ""


def _id(value: object) -> str:
    return str(value) if isinstance(value, int) and not isinstance(value, bool) else _string(value)


def _object(value: object) -> Record:
    return value if isinstance(value, dict) else {}


def _family(item: Record) -> str:
    kind = _string(item.get("type"))
    if kind.startswith("node--"):
        return "drupal"
    if kind in JOOMLA and "attributes" in item:
        return "joomla"
    if any(k in item for k in ("content_text", "content_html")):
        return "jsonfeed"
    if any(k in item for k in ("lexical", "mobiledoc")) or (
        "html" in item and any(k in item for k in ("visibility", "status", "slug"))
    ):
        return "ghost"
    if any(isinstance(item.get(k), dict) for k in ("title", "content", "excerpt", "guid")):
        return "wp_rest"
    return ""


def _json_source(data: str) -> tuple[str, list[Any]]:
    root = _loads(data)
    doc = _object(root)
    if sum(k in doc for k in ("db", "data", "items")) > 1:
        raise ValueError("Ambiguous CMS envelope")
    if "db" in doc or "posts" in _object(doc.get("data")):
        # Ghost exports optionally wrap the {meta,data} object in db[].
        databases = doc.get("db", [doc])
        if not isinstance(databases, list) or len(databases) != 1:
            raise ValueError("Expected one Ghost database")
        posts = _object(_object(databases[0]).get("data")).get("posts")
        if not isinstance(posts, list) or not posts:
            raise ValueError("Missing Ghost posts")
        kind, records = "ghost", posts
    elif "data" in doc:
        resources = doc["data"]
        records = resources if isinstance(resources, list) else [resources]
        families = {_family(_object(row)) for row in records} & {"drupal", "joomla"}
        if len(families) != 1:
            raise ValueError("Unknown or mixed JSON:API resources")
        kind = families.pop()
    elif "items" in doc and "version" in doc:
        if doc["version"] not in FEED_VERSIONS or not isinstance(doc["items"], list):
            raise ValueError("Unknown JSON feed version")
        kind, records = "jsonfeed", doc["items"]
    elif isinstance(root, list) or "items" in doc:
        records = root if isinstance(root, list) else doc["items"]
        if not isinstance(records, list):
            raise ValueError("Expected a list")
        kind = "wp_rest" if any(_family(_object(row)) == "wp_rest" for row in records) else "json"
    elif _family(doc) == "wp_rest":
        kind, records = "wp_rest", [doc]
    else:
        raise ValueError("Unknown JSON export")
    if not records:
        raise ValueError("Empty export")
    for raw in records:
        row = _object(raw)
        family = _family(row)
        if family and family != kind:
            raise ValueError("Mixed or incomplete CMS export")
        if kind == "json":
            # Do not let a malformed CMS envelope fall through to generic fields.
            fields = _object(row.get("fields"))
            if _family(fields) or any(
                k in obj
                for obj in (row, fields)
                for k in (
                    "attributes",
                    "data",
                    "db",
                    "posts",
                    "items",
                    "jsonapi",
                    "_links",
                    "html",
                    "featured_media",
                )
            ):
                raise ValueError("Nested CMS data")
        elif "fields" in row or (
            kind == "wp_rest"
            and not family
            and (isinstance(row.get("body"), str) or isinstance(row.get("content"), str))
        ):
            raise ValueError("Mixed CMS and plain JSON")
    return kind, records


def _xml_source(data: str) -> tuple[str, list[ET.Element]]:
    if re.search(r"<!\s*(?:DOCTYPE|ENTITY)\b", data, re.IGNORECASE):
        raise ValueError("DTD and entity declarations are forbidden")
    try:
        root = ET.fromstring(data)
    except (ET.ParseError, LookupError, RecursionError) as exc:
        raise ValueError("Invalid XML") from exc
    if root.tag in (ATOM + "feed", ATOM + "entry"):
        entries = root.findall(ATOM + "entry") if root.tag == ATOM + "feed" else [root]
        if entries:
            for entry in entries:
                if entry is not root and root.get(XML_BASE):
                    entry.set(XML_BASE, _join(root.get(XML_BASE, ""), entry.get(XML_BASE, "")))
            return "atom", entries
    if root.tag == "rss" and len(root.findall("channel")) == 1:
        channel = root.find("channel")
        assert channel is not None
        items = channel.findall("item")
        if items and any(WXR.fullmatch(child.tag) for child in channel):
            return "wxr", items
        if any("wordpress.org/export/" in el.tag for el in root.iter()):
            raise ValueError("Incomplete WordPress export")
        if items and root.get("version", "2.0") == "2.0":
            return "rss", items
    raise ValueError("Unsupported or empty XML feed")


def _clean(data: str) -> str:
    if not isinstance(data, str) or "\0" in data:
        raise ValueError("Invalid source")
    source = data.lstrip("\ufeff").strip()
    if not source:
        raise ValueError("Empty source")
    return source


def detect(data: str) -> str:
    """Classify the document from its structure, never from its extension."""
    source = _clean(data)
    if source.startswith("<"):
        return _xml_source(source)[0]
    if source.startswith(("[", "{")):
        return _json_source(source)[0]
    try:
        reader = csv.reader(StringIO(source, newline=""), strict=True)
        columns = next(reader, [])
        if (
            "title" in columns
            and {"body", "content"}.intersection(columns)
            and len(columns) == len(set(columns))
            and next(reader, None) is not None
        ):
            return "csv"
    except csv.Error as exc:
        raise ValueError("Invalid CSV") from exc
    raise ValueError("Unknown export format")


class _Plain(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self.hidden: list[str] = []
        self.image = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in HIDDEN:
            self.hidden.append(tag)
        elif tag == "img" and not self.hidden:
            values = dict(attrs)
            if _string(values.get("src")) or _string(values.get("data-src")):
                self.image = True
        elif tag in ("p", "br", "li", "div", "h1", "h2", "h3", "h4"):
            self.parts.append(" ")

    def handle_endtag(self, tag: str) -> None:
        if self.hidden and self.hidden[-1] == tag:
            self.hidden.pop()

    def handle_data(self, data: str) -> None:
        if not self.hidden:
            self.parts.append(data)


def _inspect(value: str) -> tuple[str, bool]:
    parser = _Plain()
    parser.feed(value)
    parser.close()
    return " ".join("".join(parser.parts).split()), parser.image


def _plain(value: str) -> str:
    return _inspect(value)[0]


def _text(raw: str) -> str:
    return "<p>" + escape(raw, quote=False).replace("\n", "<br>") + "</p>" if raw.strip() else ""


def _join(base: str, url: str) -> str:
    try:
        return urljoin(base, url)
    except ValueError:
        return ""


def _row(
    title: str,
    body: str,
    *,
    kind: str = "post",
    slug: str = "",
    url: str = "",
    excerpt: str = "",
    source_id: object = None,
    status: object = None,
    image: str = "",
    warnings: Iterable[str] = (),
    optional_title: bool = False,
) -> Record:
    issues = list(warnings)
    # Only the final sanitizer knows whether an image maps to an uploaded file.
    text, has_image = _inspect(body)
    if not text and not has_image:
        raise ValueError("Empty content")
    if optional_title and not title.strip():
        title = text[:100].strip()
        issues.append("missing_title")
    if not title.strip():
        raise ValueError("Empty title")
    if url:
        try:
            parsed = urlsplit(url)
            absolute = parsed.scheme in ("http", "https") and parsed.hostname
            relative = url.startswith("/") and not url.startswith("//")
            if parsed.username is not None or not (absolute or relative):
                url = ""
            elif not slug:
                slug = parsed.path.rstrip("/").rsplit("/", 1)[-1]
        except ValueError:
            url = ""
    for field in (title, body, slug):
        field.encode("utf-8")
        if "\0" in field:
            raise ValueError("Invalid field")
    result: Record = {"type": kind, "title": title.strip(), "slug": slug, "body": body}
    for key, value in (
        ("url", url),
        ("source_id", _id(source_id)),
        ("source_status", _id(status)),
        ("excerpt", excerpt),
        ("featured_image_url", image),
    ):
        if value:
            value.encode("utf-8")
            if "\0" in value:
                raise ValueError("Invalid metadata")
            result[key] = value
    if issues:
        result["warnings"] = list(dict.fromkeys(issues))
    return result


def restricted(item: Record) -> bool:
    if any(
        item.get(k) not in (None, "", False, 0, "0", "false")
        for k in (
            "private",
            "is_private",
            "protected",
            "password_protected",
            "is_password_protected",
        )
    ):
        return True
    for key in ("password", "post_password"):
        password = item.get(key)
        if password is not False and password not in (None, ""):
            return True
    if item.get("visibility", "public") not in ("public", None, ""):
        return True
    return any(
        _string(item.get(key)).lower()
        in (
            "private",
            "trash",
            "trashed",
            "deleted",
            "auto-draft",
            "inherit",
            "password",
            "protected",
            "password-protected",
            "members",
            "members-only",
        )
        for key in ("status", "post_status", "source_status")
    )


def _wp(item: Record) -> Record:
    kind = _string(item.get("type"))
    if kind and kind not in ("page", "post"):
        return {}
    if item.get("status", "publish") not in ("publish", "draft", "pending", "future"):
        return {}
    title, content, excerpt = (_object(item.get(k)) for k in ("title", "content", "excerpt"))
    if any(restricted(obj) for obj in (title, content, excerpt)):
        return {}
    if not kind:
        raise ValueError("Missing WordPress type")
    result = _row(
        _plain(_string(title.get("rendered"))) or _string(title.get("raw")),
        _string(content.get("rendered", content.get("raw"))),
        kind=kind,
        slug=_string(item.get("slug")),
        url=_string(item.get("link")),
        excerpt=_string(excerpt.get("rendered", excerpt.get("raw"))),
        source_id=item.get("id"),
        status=item.get("status"),
        image=_string(item.get("featured_image_url")),
    )
    if site := _string(item.get("source_site")):
        site.encode("utf-8")
        if "\0" in site:
            raise ValueError("Invalid source site")
        result["source_site"] = site
    return result


def _drupal(item: Record) -> Record:
    kind = _string(item.get("type"))
    if not kind.startswith("node--"):
        return {}
    attrs = _object(item.get("attributes"))
    if restricted(attrs) or attrs.get("status", True) not in (True, 1, "1", "true", "published"):
        return {}
    if attrs.get("moderation_state", "published") not in ("published", None):
        return {}
    body = _object(attrs.get("body"))
    text = _string(body.get("processed", body.get("value")))
    if "processed" not in body and body.get("format") == "plain_text":
        text = _text(text)
    path = _object(attrs.get("path"))
    nid = _id(attrs.get("drupal_internal__nid"))
    return _row(
        _string(attrs.get("title")),
        text,
        kind="page" if kind in ("node--page", "node--basic_page") else "post",
        url=_string(path.get("alias")) or ("/node/" + nid if nid.isdecimal() else ""),
        excerpt=_string(body.get("summary")),
        source_id=item.get("id") or nid,
        status="published" if "status" in attrs else "",
    )


def _joomla(item: Record) -> Record:
    attrs = _object(item.get("attributes"))
    if (
        item.get("type") not in JOOMLA
        or restricted(attrs)
        or attrs.get("state", 1) not in (1, "1")
        or attrs.get("access", 1) not in (1, "1")
    ):
        return {}
    # Joomla's core serializer returns 'text'. Some exports keep its two source columns.
    intro = _string(attrs.get("introtext"))
    full = _string(attrs.get("fulltext"))
    body = _string(attrs.get("text")) or "\n".join(value for value in (intro, full) if value)
    return _row(
        _string(attrs.get("title")),
        body,
        slug=_string(attrs.get("alias")),
        url=_string(attrs.get("url")),
        excerpt=intro if full else _string(attrs.get("metadesc")),
        source_id=item.get("id") or attrs.get("id"),
        status=attrs.get("state"),
    )


def _feed(item: Record) -> Record:
    raw = _string(item.get("content_html")) or _text(_string(item.get("content_text")))
    return _row(
        _string(item.get("title")),
        raw,
        optional_title=True,
        url=_string(item.get("url")),
        excerpt=escape(_string(item.get("summary")), quote=False),
        source_id=item.get("id"),
        image=_string(item.get("image")),
    )


class _Private(Exception):
    """Do not import member-only fragments of a public Ghost page."""


def _card(kind: str, card: Record, issues: list[str]) -> str:
    if kind in ("paywall", "members-only", "email-only"):
        raise _Private
    if kind == "html":
        return _string(card.get("html"))
    if kind == "markdown":
        return _text(_string(card.get("markdown")))
    if kind in ("codeblock", "code"):
        return "<pre><code>" + escape(_string(card.get("code"))) + "</code></pre>"
    if kind == "image":
        src = escape(_string(card.get("src")), quote=True)
        alt = escape(_string(card.get("alt")), quote=True)
        return f'<img src="{src}" alt="{alt}">'
    issues.append(PARTIAL)
    return ""


def _lexical(node: Record, issues: list[str], depth: int = 0) -> str:
    if depth > 32:
        raise ValueError("Ghost document too deep")
    kind = _string(node.get("type"))
    if kind in ("text", "extended-text"):
        value = node.get("text")
        if not isinstance(value, str):
            raise ValueError("Broken text node")
        text = escape(value, quote=False)
        flags = node.get("format", 0)
        if isinstance(flags, int) and not isinstance(flags, bool):
            for mask, tag in ((1, "strong"), (2, "em"), (16, "code")):
                if flags & mask:
                    text = f"<{tag}>{text}</{tag}>"
        return text
    if kind == "linebreak":
        return "<br>"
    if kind not in (
        "root",
        "heading",
        "paragraph",
        "quote",
        "list",
        "listitem",
        "link",
        "extended-link",
        "autolink",
    ):
        return _card(kind, node, issues)
    children = node.get("children")
    if not isinstance(children, list):
        raise ValueError("Broken Ghost tree")
    text = "".join(_lexical(_object(child), issues, depth + 1) for child in children)
    if kind == "root":
        return text
    if kind in ("link", "extended-link", "autolink"):
        href = escape(_string(node.get("url")), quote=True)
        return f'<a href="{href}">{text}</a>'
    if kind == "heading":
        tag = _string(node.get("tag"))
        if tag not in ("h2", "h3", "h4"):
            tag = "h2"
    elif kind == "list":
        tag = "ol" if node.get("listType") == "number" or node.get("tag") == "ol" else "ul"
    else:
        tag = {"paragraph": "p", "quote": "blockquote", "listitem": "li"}[kind]
    return f"<{tag}>{text}</{tag}>"


def _markers(markers: object, issues: list[str]) -> str:
    if not isinstance(markers, list):
        raise ValueError("Expected Mobiledoc markers")
    parts = []
    for marker in markers:
        if not isinstance(marker, list) or len(marker) not in (3, 4):
            raise ValueError("Broken Mobiledoc marker")
        if len(marker) == 4 and marker[0] != 0:
            issues.append(PARTIAL)
            continue
        if not isinstance(marker[-1], str):
            raise ValueError("Broken Mobiledoc text")
        parts.append(escape(marker[-1], quote=False))
    return "".join(parts)


def _mobiledoc(doc: Record, issues: list[str]) -> str:
    sections = doc.get("sections")
    cards = doc.get("cards", [])
    if not isinstance(sections, list) or not isinstance(cards, list):
        raise ValueError("Broken Mobiledoc")
    parts = []
    remaining = 120_000
    for section in sections:
        if not isinstance(section, list) or len(section) < 2:
            raise ValueError("Broken Mobiledoc section")
        tag = _string(section[1])
        if section[0] == 1 and len(section) == 3:
            if tag not in ("p", "h2", "h3", "h4", "blockquote", "pre"):
                tag = "p"
            text = f"<{tag}>" + _markers(section[2], issues) + f"</{tag}>"
        elif section[0] == 3 and len(section) == 3 and isinstance(section[2], list):
            tag = "ol" if tag == "ol" else "ul"
            lines = "".join("<li>" + _markers(line, issues) + "</li>" for line in section[2])
            text = f"<{tag}>{lines}</{tag}>"
        elif section[0] == 10:
            index = section[1]
            if isinstance(index, bool) or not isinstance(index, int) or not 0 <= index < len(cards):
                raise ValueError("Invalid card index")
            card = cards[index]
            if not isinstance(card, list) or len(card) != 2:
                raise ValueError("Broken card")
            text = _card(_string(card[0]), _object(card[1]), issues)
        else:
            issues.append(PARTIAL)
            continue
        # Multiple sections can point at the same large card payload.
        remaining -= len(text)
        if remaining < 0:
            raise ValueError("Mobiledoc content too large")
        parts.append(text)
    return "".join(parts)


def _ghost(item: Record) -> Record:
    kind = item.get("type", "page" if item.get("page") in (1, "1") else "post")
    if kind not in ("page", "post") or item.get("status", "published") not in (
        "published",
        "draft",
        "scheduled",
    ):
        return {}
    body = _string(item.get("html"))
    warnings: list[str] = []
    if not body:
        warnings.append(SIMPLE)
        raw = item.get("lexical") or item.get("mobiledoc")
        if raw:
            doc = _object(_loads(raw) if isinstance(raw, str) else raw)
            if "root" in doc:
                body = _lexical(_object(doc["root"]), warnings)
            else:
                body = _mobiledoc(doc, warnings)
        else:
            body = _text(_string(item.get("plaintext")) or _string(item.get("markdown")))
    if re.search(r"<!--\s*(?:members-only|kg-card-begin:\s*paywall)\b", body, re.I):
        return {}
    return _row(
        _string(item.get("title")),
        body,
        kind=kind,
        slug=_string(item.get("slug")),
        url=_string(item.get("url")),
        excerpt=_string(item.get("custom_excerpt")),
        source_id=item.get("id"),
        status=item.get("status"),
        image=_string(item.get("feature_image")),
        warnings=warnings,
    )


def _restricted_xml(entry: ET.Element) -> bool:
    for element in entry:
        key = element.tag.rsplit("}", 1)[-1].lower()
        value = _string(element.text).lower()
        if key in ("password", "post_password") and value:
            return True
        if key in ("private", "protected", "draft") and value not in ("", "false", "no", "0"):
            return True
        if key == "status" and value not in ("public", "publish", "published"):
            return True
        if key == "visibility" and value != "public":
            return True
        if key == "control" and any(
            child.tag.endswith("}draft") and _string(child.text).lower() == "yes"
            for child in element
        ):
            return True
    return False


def _rss(entry: ET.Element) -> Record:
    description = _string(entry.findtext("description"))
    content = _string(entry.findtext(RSS_BODY))
    guid = entry.find("guid")
    uid = _string(entry.findtext("guid"))
    link = _string(entry.findtext("link"))
    if not link and guid is not None and guid.get("isPermaLink", "true").lower() == "true":
        link = uid
    return _row(
        _string(entry.findtext("title")),
        content or description,
        optional_title=True,
        url=link,
        source_id=uid,
        excerpt=description if content else "",
        warnings=[] if content else [PARTIAL],
    )


def _xhtml(element: ET.Element, depth: int = 0) -> str:
    if depth > 32:
        raise ValueError("Atom XHTML too deep")
    if not element.tag.startswith(XHTML):
        return ""
    tag = element.tag[len(XHTML) :]
    if tag in ("script", "style", "svg", "template", "noscript", "iframe", "object"):
        return ""
    attrs = "".join(
        f' {k}="{escape(v,quote=True)}"' for k, v in element.items() if k in ("href", "src", "alt")
    )
    text = escape(element.text or "", quote=False)
    inner = text + "".join(
        _xhtml(child, depth + 1) + escape(child.tail or "", quote=False) for child in element
    )
    return inner if tag == "div" else f"<{tag}{attrs}>{inner}</{tag}>"


def _atom_text(element: ET.Element | None) -> str:
    if element is None or "src" in element.attrib:
        return ""
    kind = element.get("type", "text").split(";", 1)[0].strip().lower()
    if kind in ("html", "text/html"):
        return _string(element.text)
    if kind in ("text", "text/plain"):
        return _text(_string(element.text))
    if kind in ("xhtml", "application/xhtml+xml"):
        return "".join(_xhtml(child) for child in element)
    return ""


def _atom(entry: ET.Element) -> Record:
    content = _atom_text(entry.find(ATOM + "content"))
    summary = _atom_text(entry.find(ATOM + "summary"))
    link = ""
    for node in entry.findall(ATOM + "link"):
        if node.get("rel", "alternate") != "alternate" or not node.get("href"):
            continue
        base = _join(entry.get(XML_BASE, ""), node.get(XML_BASE, ""))
        link = _join(base, node.get("href", ""))
        if node.get("type", "text/html") == "text/html":
            break
    return _row(
        _plain(_atom_text(entry.find(ATOM + "title"))),
        content or summary,
        url=link,
        source_id=entry.findtext(ATOM + "id"),
        excerpt=summary if content else "",
        warnings=[] if content else [PARTIAL],
    )


_READERS = {
    "ghost": _ghost,
    "drupal": _drupal,
    "joomla": _joomla,
    "wp_rest": _wp,
    "jsonfeed": _feed,
}


def rows(data: str, kind: str) -> Iterable[Record]:
    """Reject ambiguous documents; a bad row never shifts the following row's index."""
    source = _clean(data)
    if kind in ("rss", "atom"):
        xml_kind, entries = _xml_source(source)
        if xml_kind != kind:
            raise ValueError("XML format mismatch")
        read_xml = _rss if kind == "rss" else _atom
        for entry in entries:
            try:
                yield {} if _restricted_xml(entry) else read_xml(entry)
            except (ValueError, AssertionError):
                yield {"type": "post", "title": ""}
        return
    if kind not in _READERS:
        raise ValueError("Expected a supported CMS format")
    source_kind, records = _json_source(source)
    if source_kind != kind:
        raise ValueError("JSON format mismatch")
    read_json = _READERS[kind]
    for raw in records:
        try:
            if not isinstance(raw, dict):
                raise ValueError("Invalid row")
            yield {} if restricted(raw) else read_json(raw)
        except _Private:
            yield {}
        except (ValueError, AssertionError):
            yield {"type": "post", "title": ""}
