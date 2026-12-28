"""Convert imported articles without fetching anything or accepting author-supplied HTML attributes."""

import re
from html import escape
from html.parser import HTMLParser
from urllib.parse import unquote, urljoin, urlsplit, urlunsplit

from app.services.cms_sources import HIDDEN
from app.services.content_import import ALLOWED, MAX_FIELD

_INLINE = {"s", "u", "sup", "sub", "a"}
_BLOCKS = {"div", "section", "article", "main", "figure", "figcaption", "header", "footer"}
_INVALID = re.compile(r"[\x00-\x20\x7f\\<>]")
_SENSITIVE = re.compile(
    r"(?:^|[?&;])(?:access_token|token|auth|password|key|api_key|sig|signature|x-amz-signature|"
    r"secret|client_secret|api_secret|access_key|auth_token|id_token|refresh_token|apikey|"
    r"preview_nonce|_wpnonce)=",
    re.I,
)
_SHORTCODE = re.compile(
    r"\[/?(?:gallery|caption|contact-form-7|embed|audio|video|wp_[\w-]+|vc_[\w-]+|et_pb_[\w-]+)\b",
    re.I,
)


def safe_url(raw: object, base: str = "", *, contact: bool = False) -> str:
    if not isinstance(raw, str) or len(raw) > 2048:
        return ""
    value = raw.strip()
    if not value or _INVALID.search(value) or value.startswith("//"):
        return ""
    try:
        value.encode()
        if contact and re.fullmatch(r"(?:mailto:[^?@]+@[^?@]+|tel:\+?[0-9().-]+)", value, re.I):
            return value if not re.search("%0a|%0d", value, re.I) else ""
        if base:
            value = urljoin(base, value)
        url = urlsplit(value)
        if len(value) > 2048 or any(
            _SENSITIVE.search(unquote(s)) for s in (url.query, url.fragment)
        ):
            return ""
        if not url.scheme and not url.netloc and value.startswith(("/", "#")):
            return value
        if url.scheme not in ("http", "https") or not url.hostname or url.username is not None:
            return ""
        if url.port is not None and url.port < 1:
            return ""
        return urlunsplit(
            (url.scheme, url.netloc.lower(), url.path or "/", url.query, url.fragment)
        )
    except (ValueError, UnicodeError):
        return ""


def canonical(url: str) -> str:
    """Preserve meaningful queries (notably WordPress ?p=123). Ignore only tracking tags."""
    if not url:
        return ""
    parsed = urlsplit(url)
    query = "&".join(
        part
        for part in parsed.query.split("&")
        if not part.lower().startswith(("utm_", "fbclid=", "gclid="))
    )
    return urlunsplit((parsed.scheme, parsed.netloc, parsed.path.rstrip("/") or "/", query, ""))


class MigrationArticle(HTMLParser):
    def __init__(self, source: str, targets: dict[str, str], media: dict[str, str]) -> None:
        super().__init__()
        self.source = source
        self.targets = targets
        self.media = media
        self.images: dict[str, None] = {}
        self.references: set[str] = set()
        self.warnings: set[str] = set()
        self.tags: list[tuple[str, str]] = []
        self.hidden: list[str] = []
        self.parts: list[str] = []
        self.length = 0
        self.has_content = False

    def append(self, part: str) -> None:
        self.length += len(part)
        if self.length > MAX_FIELD:
            raise ValueError("article too long")
        self.parts.append(part)

    def link(self, raw: str) -> str:
        if raw.startswith("#"):
            return safe_url(raw)
        href = safe_url(raw, self.source, contact=True)
        if href.startswith(("mailto:", "tel:")):
            return href
        if href and len(self.references) < 128:
            self.references.add(canonical(href))
        target = self.targets.get(canonical(href))
        if target:
            fragment = urlsplit(href).fragment
            return target + ("#" + fragment if fragment else "")
        if (
            not href
            or not urlsplit(href).netloc
            or (self.source and urlsplit(href).netloc == urlsplit(self.source).netloc)
        ):
            self.warnings.add("links")
        return href

    def image(self, raw: str, alt: str = "") -> None:
        src = safe_url(raw, self.source)
        if not src or src.startswith("#") or (len(self.images) >= 128 and src not in self.images):
            self.warnings.add("media")
            return
        self.images[src] = None
        if src not in self.media:
            self.warnings.add("media")
            return
        # Values are validated local rasters from the library or the current private stage.
        local = escape(self.media[src], quote=True)
        self.append(f'<img src="{local}" alt="{escape(alt[:500], quote=True)}">')
        self.has_content = True

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in HIDDEN:
            self.hidden.append(tag)
            self.warnings.add("markup")
            return
        if self.hidden:
            return
        values = {name: value or "" for name, value in attrs}
        if tag == "img":
            self.image(values.get("src") or values.get("data-src", ""), values.get("alt", ""))
            return
        if tag == "br":
            self.append("<br>")
            return
        if tag in _BLOCKS:
            self.boundary()
            return
        if tag not in ALLOWED | _INLINE | {"h1", "h5", "h6"} or len(self.tags) >= 48:
            self.warnings.add("markup")
            return
        clean = {"h1": "h2", "h5": "h4", "h6": "h4"}.get(tag, tag)
        if tag == "a":
            href = self.link(values.get("href", ""))
            if not href:
                self.tags.append((tag, ""))
                return
            self.append(f'<a href="{escape(href, quote=True)}">')
        else:
            self.append(f"<{clean}>")
        self.tags.append((tag, clean))

    def boundary(self) -> None:
        if self.parts and not self.parts[-1].endswith((">", "\n")):
            self.append("<br>")

    def handle_endtag(self, tag: str) -> None:
        if self.hidden:
            if self.hidden[-1] == tag:
                self.hidden.pop()
        elif tag in _BLOCKS:
            self.boundary()
        elif any(original == tag for original, _ in self.tags):
            while self.tags:
                original, clean = self.tags.pop()
                if clean:
                    self.append(f"</{clean}>")
                if original == tag:
                    break

    def handle_data(self, data: str) -> None:
        if not self.hidden:
            if data.strip():
                self.has_content = True
            self.append(escape(data, quote=False))

    def render(self, body: str, featured: str = "") -> str:
        if _SHORTCODE.search(body):
            self.warnings.add("shortcode")
        self.feed(body)
        self.close()
        self.hidden.clear()
        if self.tags:
            self.handle_endtag(self.tags[0][0])
        if featured and safe_url(featured, self.source) not in self.images:
            # Use the lead image even on schemas without a dedicated cover field.
            pos = len(self.parts)
            self.image(featured)
            if len(self.parts) > pos:
                self.parts.insert(0, self.parts.pop())
        if not self.has_content:
            return ""
        html = "".join(self.parts).strip()
        if "<" not in html or not re.search(r"<(?:p|h[2-4]|pre|ul|ol|blockquote)\b", html):
            html = "<p>" + html.replace("\r\n", "\n").replace("\n", "<br>") + "</p>"
        if len(html) > MAX_FIELD:
            raise ValueError("article too long")
        return html
