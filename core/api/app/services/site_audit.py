"""Static checks on saved CMS data. No visitor-controlled URL is ever requested."""
import re
from collections import defaultdict, deque
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from html.parser import HTMLParser
from posixpath import normpath
from typing import Any
from urllib.parse import unquote, urljoin, urlsplit

from app.services.localization import overlay_translation_fields

Key = tuple[str, str]
TitleOwners = tuple[Key] | set[Key] | frozenset[Key]
DETAIL = {"blog": "post", "services": "service", "specialists": "specialist"}
LANGUAGES = {"ru", "en", "de", "es", "fr", "pt", "zh", "hi", "ar", "ja"}
SECTIONS = ("links", "metadata", "headings", "languages")
RELEVANT_TAG = re.compile(r"<(?:a|img|video|source|h[1-6])\b|<!", re.IGNORECASE)
TEXT_BLOCKS = re.compile(r"(?:<(p|li|div|blockquote)>[^<]*</\1>)+", re.IGNORECASE)


def text(*values) -> str:
    return next((v.strip() for v in values if isinstance(v, str) and v.strip()), "")


@dataclass(frozen=True)
class Reference:
    path: str
    value: str
    relation: str = ""


class Markup(HTMLParser):
    """Extract references and heading structure without rendering the HTML."""

    def __init__(self) -> None:
        super().__init__()
        self.links: list[str] = []
        self.headings: list[int] = []
        self.empty = False
        self.in_heading = False
        self.has_text = False

    def parse_starttag(self, i):
        # HTMLParser has already found a tag boundary outside comments, scripts
        # and quoted attributes. Consecutive plain-text blocks cannot contribute
        # links or headings. Any attributes, nesting or missing closing tag
        # falls back to normal HTML parsing.
        if not self.in_heading:
            plain = TEXT_BLOCKS.match(self.rawdata, i)
            if plain:
                return plain.end()
        return super().parse_starttag(i)

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "a" and "href" in attributes:
            self.links.append(text(attributes["href"]))
        if tag in ("img", "video", "source") and "src" in attributes:
            self.links.append(text(attributes["src"]))
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self.headings.append(int(tag[-1]))
            self.in_heading = True
            self.has_text = False

    def handle_data(self, data):
        if self.in_heading and data.strip():
            self.has_text = True

    def handle_endtag(self, tag):
        if self.in_heading and tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self.empty |= not self.has_text
            self.in_heading = False


def background_images(
    design: dict[str, Any], path: str
) -> Iterator[tuple[str, str, str, dict[str, str]]]:
    """Inspect only explicit upload references, even in partially edited drafts."""
    for device in ("", "tablet", "mobile"):
        settings = design.get(device) if device else design
        image = settings.get("backgroundImage") if isinstance(settings, dict) else None
        if isinstance(image, str):
            prefix = f"{path}.{device}" if device else path
            yield f"{prefix}.backgroundImage", "backgroundImage", image, {"type": "image"}


def scalar_values(data, spec, path="", name="", depth=0) -> Iterator[tuple[str, str, str, dict]]:
    """Walk both schema-defined fields and legacy HTML kept outside the current schema."""
    if depth > 32:
        return
    if isinstance(data, str):
        yield path, name, data, spec
    elif isinstance(data, dict):
        children = {item["name"]: item for item in spec.get("children") or []}
        for key, value in data.items():
            child_path = f"{path}.{key}" if path else key
            if key == "_design":
                if isinstance(data.get("type"), str) and isinstance(value, dict):
                    yield from background_images(value, child_path)
                continue
            yield from scalar_values(value, children.get(key, {}), child_path, key, depth + 1)
    elif isinstance(data, list):
        blocks = {block["name"]: block for block in spec.get("block_types") or []}
        for i, item in enumerate(data):
            child = spec.get("item") or {}
            if blocks and isinstance(item, dict):
                child = blocks.get(text(item.get("type")), {})
            yield from scalar_values(item, child, f"{path}[{i}]", name, depth + 1)


def inspect_values(
    fields: dict[str, Any], schema: list[dict[str, Any]]
) -> tuple[list[Reference], list[tuple[str, str]]]:
    references, headings = [], []
    for path, name, value, spec in scalar_values(fields, {"children": schema}):
        kind = spec.get("type")
        if kind == "relation" and spec.get("relation_type") and value.strip():
            references.append(Reference(path, value.strip(), spec["relation_type"]))
        elif "<" in value and (
            kind == "richtext" or name in {"body", "content", "html", "text", "description"}
        ):
            if not RELEVANT_TAG.search(value):
                continue
            parser = Markup()
            try:
                parser.feed(value)
                parser.close()
            except (AssertionError, ValueError):
                # A malformed declaration in pasted markup should not stop a site audit.
                headings.append((path, "markup"))
                continue
            references.extend(Reference(path, link) for link in parser.links)
            if parser.headings.count(1):
                headings.append((path, "extra_h1"))
            if parser.empty or (parser.in_heading and not parser.has_text):
                headings.append((path, "empty_heading"))
            if any(b > a + 1 for a, b in zip([1, *parser.headings], parser.headings, strict=False)):
                headings.append((path, "heading_gap"))
        elif value.strip() and (
            kind in {"image", "file"}
            or name in {"url", "href", "link", "src"}
            or name.endswith("_url")
        ):
            references.append(Reference(path, value.strip()))
    return references, headings


def heading_fallback(kind: str, fields: dict[str, Any]) -> dict[str, Any]:
    """Retain the source facts needed by H1 checks without keeping its text or artwork."""
    result: dict[str, Any] = {}
    if text(fields.get("title")):
        result["title"] = "x"
    if kind != "page":
        return result

    # Keep body and content separate until after overlay_translation_fields.
    # An empty paragraph shadows the other field but does not supply body text.
    for name in ("body", "content"):
        value = text(fields.get(name))
        if value:
            result[name] = "x" if value.replace("<p></p>", "").strip() else "<p></p>"

    blocks = fields.get("blocks")
    if isinstance(blocks, list):
        # Positions affect both the opening cover and the reported field path.
        covers: list[dict[str, Any] | None] = [None] * len(blocks)
        for i, block in enumerate(blocks):
            if not isinstance(block, dict) or block.get("type") != "hero":
                continue
            cover: dict[str, Any] = {"type": "hero"}
            if text(block.get("title")):
                cover["title"] = "x"
            design = block.get("_design")
            if isinstance(design, dict):
                visibility: dict[str, Any] = {}
                if isinstance(design.get("hidden"), bool):
                    visibility["hidden"] = design["hidden"]
                for device in ("tablet", "mobile"):
                    layer = design.get(device)
                    if isinstance(layer, dict) and isinstance(layer.get("hidden"), bool):
                        visibility[device] = {"hidden": layer["hidden"]}
                cover["_design"] = visibility
            covers[i] = cover
        result["blocks"] = covers
    return result


def missing_page_heading(fields: dict[str, Any], studio: bool) -> str | None:
    """Return the first missing H1 source across desktop, tablet and phone."""
    title = text(fields.get("title"))
    blocks = fields.get("blocks")
    if not isinstance(blocks, list):
        blocks = []
    if not studio:
        # Default only promotes an opening cover on pages without body text.
        if title:
            return None
        if text(fields.get("body"), fields.get("content")).replace("<p></p>", "").strip():
            return "title"
        blocks = blocks[:1]

    # Studio promotes the first visible cover independently at each width.
    # Other covers have H2s. Both themes fall back to the page title.
    pending = {"desktop", "tablet", "mobile"}
    for index, block in enumerate(blocks):
        if not isinstance(block, dict) or block.get("type") != "hero":
            continue
        design = block.get("_design")
        hidden = False
        for device in ("desktop", "tablet", "mobile"):
            layer = design
            if device != "desktop" and isinstance(design, dict):
                layer = design.get(device)
            if isinstance(layer, dict) and isinstance(layer.get("hidden"), bool):
                hidden = layer["hidden"]
            if not hidden and device in pending:
                if not text(block.get("title")):
                    return f"blocks[{index}].title"
                pending.remove(device)
        if not pending:
            return None
    return None if title else "title"


def route(key: Key) -> str:
    kind, slug = key
    prefix = {"service": "services/", "specialist": "specialists/", "post": "blog/"}.get(kind, "")
    return "/" + prefix + slug


@dataclass
class Catalog:
    studio: bool
    site: str
    languages: set[str]
    entries: Mapping[Key, dict]
    forms: set[str]
    media: set[str]
    prefixes: set[str] = field(init=False)

    def __post_init__(self):
        self.prefixes = LANGUAGES if self.studio else self.languages | LANGUAGES

    def resolve(
        self, key: Key, ref: Reference, *, remember_missing: bool = False
    ) -> tuple[Key | None, str]:
        """An existing draft is a real dependency, even when its public URL is broken."""
        if ref.relation:
            target = (ref.relation, ref.value)
        else:
            raw = ref.value
            if not raw or "\\" in raw or not raw.isprintable():
                return None, "invalid_link"
            if raw.startswith(("#", "?")):
                return None, ""
            try:
                parts = urlsplit(raw)
                if parts.scheme in {"tel", "mailto"}:
                    return None, "" if parts.path else "invalid_link"
                if parts.scheme not in {"", "http", "https"} or parts.username is not None:
                    return None, "invalid_link"
                if parts.scheme or raw.startswith("//"):
                    if not parts.hostname or " " in parts.netloc:
                        return None, "invalid_link"
                    _ = parts.port
                    if parts.netloc.lower() != self.site:
                        return None, ""  # external, syntax only
                if raw.startswith("/") and not raw.startswith("//"):
                    path = normpath(unquote(parts.path))
                else:
                    path = normpath(unquote(urlsplit(urljoin(route(key), raw)).path or "/"))
            except (ValueError, UnicodeError):
                return None, "invalid_link"
            parts = path.strip("/").split("/") if path.strip("/") else []
            # Studio has a fixed set of page prefixes, independent of enabled
            # content locales. Service and specialist pages use ?lang= instead.
            prefixed = bool(parts and parts[0] in self.prefixes)
            if prefixed:
                parts.pop(0)
            if not parts:
                if not self.studio:
                    return None, ""
                target = ("page", "home")
            elif parts[0] == "uploads":
                return None, "" if path in self.media else "broken_link"
            elif parts[0] == "forms" and len(parts) == 2:
                return None, "" if parts[1] in self.forms else "broken_link"
            elif len(parts) == 2 and parts[0] in DETAIL:
                if self.studio:
                    if prefixed or parts[0] == "blog":
                        return None, "broken_link"
                elif parts[0] != "blog":
                    return None, "broken_link"
                target = (DETAIL[parts[0]], parts[1])
            elif len(parts) == 1:
                if not self.studio and parts[0] in {"blog", "about", "search"}:
                    return None, ""
                target = ("page", parts[0])
            else:
                return None, "broken_link"
        item = self.entries.get(target)
        if not item:
            return (
                target if remember_missing else None,
                "broken_relation" if ref.relation else "broken_link",
            )
        return target, "" if item["status"] == "published" else "draft_link"


@dataclass
class Audit:
    catalog: Catalog
    collect_edges: bool = True
    issues: list[dict] = field(default_factory=list)
    # Most titles are unique. A singleton tuple is smaller than one set per
    # language per source. Promote to a set only when a duplicate appears.
    titles: Mapping[tuple[str, str], TitleOwners] = field(default_factory=dict)
    graph: dict[Key, dict[Key, set]] = field(
        default_factory=lambda: defaultdict(lambda: defaultdict(set))
    )
    reverse: dict[Key, list[Key]] = field(default_factory=lambda: defaultdict(list))
    missing: dict[Key, set[Key]] = field(default_factory=lambda: defaultdict(set))
    missing_by_source: dict[Key, set[Key]] = field(default_factory=lambda: defaultdict(set))

    def add_title(self, token: tuple[str, str], key: Key) -> None:
        if not isinstance(self.titles, dict):
            raise TypeError("Cannot add a title to a completed audit")
        existing = self.titles.get(token)
        if existing is None:
            self.titles[token] = (key,)
        elif isinstance(existing, set):
            existing.add(key)
        else:
            self.titles[token] = {existing[0], key}

    def issue(
        self, key: Key, group: str, code: str, locale: str = "", path: str = "", detail: str = ""
    ) -> None:
        # Never echo whole URLs containing credentials, private preview tokens or query strings.
        self.issues.append(
            {
                "id": self.catalog.entries[key]["id"],
                "group": group,
                "code": code,
                "locale": locale,
                "path": path[:256],
                "detail": detail[:220],
            }
        )

    def visit(
        self,
        key: Key,
        fields: dict[str, Any],
        schema: list[dict[str, Any]],
        meta: dict[str, Any] | None = None,
        locale: str = "",
        *,
        base: dict[str, Any] | None = None,
        revision: bool = False,
        checks: bool = True,
    ) -> None:
        refs, headings = inspect_values(fields, schema)
        for ref in refs:
            target, problem = self.catalog.resolve(key, ref, remember_missing=self.collect_edges)
            if target and target not in self.catalog.entries:
                self.missing[target].add(key)
                self.missing_by_source[key].add(target)
                target = None
            if self.collect_edges and target and target != key:
                if target not in self.graph[key]:
                    self.reverse[target].append(key)
                self.graph[key][target].add(
                    (locale, ref.path, "relation" if ref.relation else "link", revision)
                )
            if checks and problem:
                shown = ref.value.split("?", 1)[0].split("#", 1)[0]
                if not ref.relation and (not shown.startswith("/") or shown.startswith("//")):
                    shown = ""
                self.issue(key, "links", problem, locale, ref.path, shown)
        if not checks:
            return
        for path, code in headings:
            self.issue(key, "headings", code, locale, path)
        meta = meta or {}
        title = text(meta.get("title"), fields.get("meta_title"), fields.get("title"))
        if not locale and text(meta.get("title")) == text(fields.get("title")):
            title = text(fields.get("meta_title"), fields.get("title"))
        description = text(
            meta.get("description"), fields.get("meta_description"), fields.get("excerpt")
        )
        if not title:
            self.issue(key, "metadata", "no_title", locale, "meta.title")
        else:
            self.add_title((locale, " ".join(title.casefold().split())), key)
            if len(title) > 65:
                self.issue(key, "metadata", "long_title", locale, "meta.title", str(len(title)))
        if not description:
            self.issue(key, "metadata", "no_description", locale, "meta.description")
        elif len(description) > 170:
            self.issue(
                key,
                "metadata",
                "long_description",
                locale,
                "meta.description",
                str(len(description)),
            )

        if key[0] == "page":
            effective = overlay_translation_fields(base or {}, fields)
            missing = missing_page_heading(effective, self.catalog.studio)
            if missing:
                self.issue(key, "headings", "missing_h1", locale, missing)
        elif not text(fields.get("title")):
            # For non-page records only the title can supply H1. Most translated
            # articles already have it, so avoid overlaying the entire document.
            effective = overlay_translation_fields(base or {}, {"title": fields.get("title")})
            if not text(effective.get("title")):
                self.issue(key, "headings", "missing_h1", locale, "title")

    def duplicates(self, changed=None):
        # When a title group changes, every remaining member may need a
        # different duplicate count. Its other languages must be kept too.
        if changed is None:
            pairs = (
                (key, token)
                for token, keys in self.titles.items()
                if len(keys) > 1
                for key in sorted(keys)
            )
        else:
            pairs = ((key, token) for key, tokens in changed.items() for token in tokens)
        for key, token in pairs:
            count = len(self.titles[token])
            if count > 1:
                self.issue(key, "metadata", "duplicate_title", token[0], "meta.title", str(count))

    def impact(
        self,
        root: Key,
        private: "Audit | None" = None,
        *,
        limit: int | None = None,
        incoming_page: int = 1,
        outgoing_page: int = 1,
    ) -> dict:
        """Breadth-first traversal, merging private edges only for the requesting user."""
        graphs = (self, private) if private else (self,)

        def annotated(item, source, target):
            evidence = sorted(
                ref for graph in graphs for ref in graph.graph.get(source, {}).get(target, ())
            )
            return {
                **self.catalog.entries[item],
                "count": len(evidence),
                "locales": sorted({locale for locale, *_ in evidence if locale}),
                "working_copy": any(work for *_, work in evidence),
                "references": [
                    {"locale": loc, "path": path, "kind": kind, "revision": work}
                    for loc, path, kind, work in evidence[:8]
                ],
            }

        seen = {root}
        queue = deque([(root, 0)])
        affected = []
        direct = 0
        start = (incoming_page - 1) * (limit or 0)
        while queue:
            target, depth = queue.popleft()
            for origin in (k for graph in graphs for k in graph.reverse.get(target, ())):
                if origin in seen:
                    continue
                seen.add(origin)
                queue.append((origin, depth + 1))
                direct += depth == 0
                if limit is not None and not start <= len(seen) - 2 < start + limit:
                    continue
                affected.append(
                    {
                        **annotated(origin, origin, target),
                        "depth": depth + 1,
                        "via": self.catalog.entries[target]["id"],
                        "via_title": self.catalog.entries[target].get("title", target[1]),
                    }
                )
        targets = list(dict.fromkeys(k for graph in graphs for k in graph.graph.get(root, {})))
        start = (outgoing_page - 1) * (limit or 0)
        visible = targets if limit is None else targets[start : start + limit]
        return {
            "root": self.catalog.entries[root],
            "affected": affected,
            "affected_total": len(seen) - 1,
            "direct_total": direct,
            "outgoing_total": len(targets),
            "outgoing": [annotated(key, root, key) for key in visible],
        }
