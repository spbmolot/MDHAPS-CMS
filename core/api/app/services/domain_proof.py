"""Prove control of one HTTPS site before allowing a bounded public import.

No credentials, cookies, redirect following or proxy support. Requests use a validated
numeric address while TLS and the HTTP Host header still use the original DNS name.
"""

from __future__ import annotations

import hashlib
import http.client
import ipaddress
import json
import re
import socket
import ssl
import threading
import time
from collections.abc import Callable
from contextlib import closing, suppress
from html.parser import HTMLParser
from typing import Any
from urllib.parse import quote, unquote, urlencode, urljoin, urlsplit

import dns.exception
import dns.resolver

MIB = 1024 * 1024
MAX_RESPONSE = 32 * MIB
MAX_IMAGE = 8 * MIB
MAX_HEAD = 256 * 1024
MAX_ROBOTS = 512 * 1024
MAX_PROOF = 4096
PROOF_TTL = 900
BOT = "MDHAPS"
methods = ("dns", "file", "meta", "wordpress", "api")
_JSON = {"application/json"}
_FEED = {
    "text/xml",
    "application/xml",
    "application/atom+xml",
    "application/rss+xml",
    "application/feed+json",
    "application/json",
}
_HTML = {"text/html", "application/xhtml+xml"}
_IMAGES = {"image/jpeg", "image/png", "image/gif", "image/webp"}
_INVALID = re.compile(r"[\x00-\x20\x7f\\#]")
_V6_GLOBAL = ipaddress.ip_network("2000::/3")
_EXCLUDED = tuple(
    ipaddress.ip_network(item)
    for item in (
        "192.0.0.0/24",
        "192.88.99.0/24",
        "168.63.129.16/32",
        "2001::/23",
        "2001:db8::/32",
        "2002::/16",
        "3fff::/20",
    )
)


class ExportError(Exception):
    """Never echo a response body, credentials or user-provided URLs in errors."""


class ProofError(ExportError):
    """No current proof of control of the exact source site."""


class PolicyError(ExportError):
    """An abort or a network policy failure must stop even an optional image transfer."""


def _public(address: str) -> bool:
    ip = ipaddress.ip_address(address)
    if isinstance(ip, ipaddress.IPv6Address):
        # Also reject ISATAP identifiers carrying a second address within a global prefix.
        if (
            ip not in _V6_GLOBAL
            or ip.scope_id
            or ip.packed[8:12] in (bytes.fromhex("00005efe"), bytes.fromhex("02005efe"))
        ):
            return False
    return (
        ip.is_global
        and not ip.is_multicast
        and not ip.is_reserved
        and not any(ip in network for network in _EXCLUDED)
    )


def unsafe_url(value: str) -> bool:
    return len(value) > 4096 or bool(_INVALID.search(value)) or "?" in value


def site_url(value: str) -> str:
    """Parse an installation root, normalizing IDNs and optional UTF-8 subdirectories."""
    problem = "Use a public HTTPS site root without credentials, query, fragment or custom port"
    if unsafe_url(value):
        raise ValueError(problem)
    url = urlsplit(value)
    if url.scheme != "https" or not url.hostname or url.username is not None:
        raise ValueError(problem)
    host = url.hostname.encode("idna").decode("ascii").lower()
    if (
        len(host) > 253
        or not re.fullmatch(
            r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{0,61}[a-z0-9]", host
        )
        or host.endswith((".localhost", ".local", ".internal", ".home.arpa", ".onion"))
        or url.netloc.lower() not in {url.hostname, url.hostname + ":443"}
    ):
        raise ValueError(problem)
    path = unquote(url.path, errors="strict").removesuffix("/")
    if re.search(r"%[0-7]", url.path) or (
        path
        and (
            not re.fullmatch(r"(?:/[\w.-]+)+", path)
            or any(p in {".", ".."} for p in path.split("/"))
        )
    ):
        raise ValueError("Use the installation path without traversal or encoded separators")
    if path.lower().endswith(("/wp-json", "/wp-json/wp/v2")):
        raise ValueError("Enter the site root without /wp-json")
    site = "https://" + host + quote(path)
    if len(site) > 2048:
        raise ValueError(problem)
    return site


def instructions(site: str, method: str, token: str) -> dict[str, str]:
    site = site_url(site)
    if method not in methods or not re.fullmatch(r"[A-Za-z0-9_-]{43}", token):
        raise ProofError("Invalid challenge")
    marker = "mdhaps-site-verification"
    value = f"{marker}={token}"
    if method == "dns":
        target = "_mdhaps." + urlsplit(site).netloc
    elif method == "file":
        # An echo of the requested filename cannot satisfy this challenge.
        digest = hashlib.sha256(token.encode("ascii")).hexdigest()
        target = f"{site}/.well-known/mdhaps-{digest}.txt"
    elif method == "meta":
        target = site + "/"
        value = f'<meta name="{marker}" content="{token}">'
    else:
        target = site + (
            "/wp-json/mdhaps/v1/ownership"
            if method == "wordpress"
            else "/.well-known/mdhaps-verification.json"
        )
        value = (
            token if method == "wordpress" else json.dumps({"proof": token}, separators=(",", ":"))
        )
    return {"target": target, "value": value}


def _remaining(end: float) -> float:
    remaining = end - time.monotonic()
    if remaining <= 0:
        raise TimeoutError("Request timed out")
    return remaining


def _resolve(host: str, end: float) -> str:
    # Absolute queries avoid the local resolver's search suffixes. Reject the entire
    # answer set on a mixed public/private response, including IPv6 transitions.
    try:
        answers = dns.resolver.resolve_name(host + ".", search=False, lifetime=_remaining(end))
        addresses = list(answers.addresses())
        if not addresses or not all(_public(a) for a in addresses):
            raise PolicyError("Only publicly reachable hosts are allowed")
        return min(addresses, key=lambda address: ipaddress.ip_address(address).version)
    except (ValueError, dns.exception.DNSException) as exc:
        raise ExportError("Cannot resolve the public host") from exc


def _open_tls(host: str, address: str, context: ssl.SSLContext, end: float) -> ssl.SSLSocket:
    expected = ipaddress.ip_address(address)
    family = socket.AF_INET if expected.version == 4 else socket.AF_INET6
    with socket.socket(family, socket.SOCK_STREAM) as raw:
        raw.settimeout(_remaining(end))
        raw.connect((str(expected), 443))
        if ipaddress.ip_address(raw.getpeername()[0]) != expected:
            raise PolicyError("Unexpected connection address")
        raw.settimeout(_remaining(end))
        return context.wrap_socket(raw, server_hostname=host)


def _interrupt(stream: ssl.SSLSocket) -> None:
    # A socket inactivity timeout alone does not stop a trickle of headers or bytes.
    with suppress(OSError):
        stream.shutdown(socket.SHUT_RDWR)


def _matches(rule: str, resource: str) -> bool:
    """Match robots.txt wildcard and final anchor without backtracking regexes."""
    exact = rule.endswith("$")
    parts = rule.removesuffix("$").split("*")
    if len(parts) == 1:
        return resource == parts[0] if exact else resource.startswith(parts[0])
    if not resource.startswith(parts[0]):
        return False
    start = len(parts[0])
    for part in parts[1:-1]:
        found = resource.find(part, start)
        if found < 0:
            return False
        start = found + len(part)
    return resource.endswith(parts[-1], start) if exact else parts[-1] in resource[start:]


class _Robots:
    def __init__(self, data: bytes):
        try:
            lines = data.decode("utf-8-sig").splitlines()
        except UnicodeError as exc:
            raise PolicyError("Invalid robots.txt encoding") from exc
        groups: dict[str, list[tuple[str, str]]] = {}
        names: set[str] = set()
        rules_started = False
        for line in lines:
            key, _, value = line.partition("#")[0].partition(":")
            key, value = key.strip().lower(), value.strip()
            if key == "user-agent":
                if rules_started:
                    names.clear()
                    rules_started = False
                if value.lower() in ("*", BOT.lower()):
                    names.add(value.lower())
                    groups.setdefault(value.lower(), [])
            elif key in ("disallow", "allow", "crawl-delay", "request-rate") and names:
                rules_started = True
                if value:
                    for name in names:
                        groups[name].append((key, value))
        self.delay = 1.0
        self.rules = []
        for key, value in groups.get(BOT.lower(), groups.get("*", [])):
            if key == "crawl-delay":
                if re.fullmatch(r"\d+(?:\.\d+)?", value):
                    self.delay = max(self.delay, float(value))
            elif key == "request-rate":
                if match := re.fullmatch(r"(\d{1,8})/(\d{1,8})", value):
                    self.delay = max(self.delay, int(match[2]) / max(1, int(match[1])))
            else:
                self.rules.append((unquote(value), key == "allow"))
        if self.delay > 60 or len(self.rules) > 10_000:
            raise PolicyError("Site crawl limits preclude an automated export")

    def allows(self, path: str) -> bool:
        path = unquote(path)
        _, allowed = max(
            (
                (len(rule.rstrip("$").replace("*", "")), allow)
                for rule, allow in self.rules
                if _matches(rule, path)
            ),
            default=(0, True),
        )
        return allowed


class _Head(HTMLParser):
    """Only consider an explicit head and actual elements, never arbitrary page text."""

    def __init__(self) -> None:
        super().__init__()
        self.opened = False
        self.done = False
        self.tokens: list[str] = []
        self.wordpress = False
        self.feeds: list[str] = []
        self.raw = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if self.done or self.raw:
            return
        if tag == "head" and not self.opened:
            self.opened = True
            return
        if tag == "html" and not self.opened:
            return
        if not self.opened or tag not in (
            "title",
            "meta",
            "link",
            "script",
            "style",
            "base",
            "noscript",
            "template",
        ):
            self.done = True
            return
        if tag in ("title", "script", "style", "noscript", "template"):
            self.raw = tag
            return
        values = {name: value or "" for name, value in attrs}
        if len(values) != len(attrs):
            return
        name = values.get("name", "").lower()
        content = values.get("content", "")
        if tag == "meta" and name == "mdhaps-site-verification":
            self.tokens.append(content)
        if tag == "meta" and name == "generator" and content.lower().startswith("wordpress"):
            self.wordpress = True
        if tag == "link":
            rel = values.get("rel", "").lower().split()
            if "https://api.w.org/" in rel:
                self.wordpress = True
            if "alternate" in rel and values.get("type", "").lower() in _FEED:
                self.feeds.append(values.get("href", ""))

    def handle_endtag(self, tag: str) -> None:
        if self.raw:
            if tag == self.raw:
                self.raw = ""
        elif tag in ("head", "html", "body"):
            self.done = True

    def handle_data(self, data: str) -> None:
        if not self.raw and data.lstrip("\ufeff").strip():
            self.done = True


def _head(data: bytes) -> _Head:
    parser = _Head()
    try:
        parser.feed(data.decode("utf-8", "replace"))
        parser.close()
    except (AssertionError, ValueError) as exc:
        raise ExportError("Invalid HTML head") from exc
    return parser


def _headers(response: http.client.HTTPResponse) -> dict[str, str]:
    """A single-use connection still needs unambiguous framing and media types."""
    headers: dict[str, str] = {}
    for key, value in response.getheaders():
        key = key.lower()
        if key in headers and key in {
            "content-type",
            "content-length",
            "content-encoding",
            "transfer-encoding",
            "x-wp-total",
            "x-wp-totalpages",
        }:
            raise ExportError("Ambiguous response headers")
        headers[key] = value
    if "transfer-encoding" in headers and (
        headers["transfer-encoding"].lower() != "chunked" or "content-length" in headers
    ):
        raise ExportError("Ambiguous response framing")
    if "content-length" in headers and not re.fullmatch(r"[0-9]{1,18}", headers["content-length"]):
        raise ExportError("Invalid response length")
    return headers


class Remote:
    """A single operation against one installation. Never share between users."""

    def __init__(
        self,
        site: str,
        timeout: int,
        retries: int,
        *,
        before_request: Callable[[], None] | None = None,
        max_response: int | None = None,
    ) -> None:
        root = urlsplit(site_url(site))
        self.host = root.netloc
        self.base = root.path
        self.origin = "https://" + self.host
        self.timeout = timeout
        self.retries = retries
        self.context = ssl.create_default_context()
        self.before_request = before_request
        self.max_response = (
            min(MAX_RESPONSE, max_response) if max_response is not None else MAX_RESPONSE
        )
        self.feed_path: str | None = None
        self._proof: tuple[str, str] | None = None
        self._robots: _Robots | None = None
        self._next = 0.0
        self._checked = 0.0
        self._proof_deadline: float | None = None

    @property
    def site(self) -> str:
        return self.origin + self.base

    @property
    def verified(self) -> bool:
        return self._proof is not None

    def _begin(self) -> float:
        if (delay := self._next - time.monotonic()) > 0:
            time.sleep(delay)
        if self._proof_deadline is not None and time.monotonic() >= self._proof_deadline:
            raise ProofError("The challenge has expired")
        if self.before_request:
            try:
                self.before_request()
            except ExportError as exc:
                raise PolicyError("Transfer stopped by local policy") from exc
        self._next = time.monotonic() + (self._robots.delay if self._robots else 1.0)
        end = time.monotonic() + self.timeout
        return min(end, self._proof_deadline) if self._proof_deadline is not None else end

    def _request(
        self, path: str, types: set[str], limit: int, *, prefix: bool = False, robots: bool = False
    ) -> tuple[bytes, dict[str, str]]:
        for attempt in range(self.retries + 1):
            end = self._begin()
            conn = http.client.HTTPSConnection(
                self.host, timeout=self.timeout, context=self.context
            )
            conn.auto_open = False
            delay = min(2**attempt, 30)
            watchdog = None
            try:
                address = _resolve(self.host, end)
                stream = _open_tls(self.host, address, self.context, end)
                conn.sock = stream
                if ipaddress.ip_address(stream.getpeername()[0]) != ipaddress.ip_address(address):
                    raise PolicyError("Unexpected TLS connection address")
                stream.settimeout(_remaining(end))
                watchdog = threading.Timer(_remaining(end), _interrupt, args=(stream,))
                watchdog.daemon = True
                watchdog.start()
                conn.request(
                    "GET",
                    path,
                    headers={
                        "Accept": ", ".join(sorted(types)),
                        "Accept-Encoding": "identity",
                        "User-Agent": f"{BOT}/1",
                    },
                )
                with closing(conn.getresponse()) as response:
                    _remaining(end)
                    status = response.status
                    if robots and status in (404, 410):
                        return b"", {}
                    if status == 200:
                        headers = _headers(response)
                        mime = headers.get("content-type", "").split(";")[0].strip().lower()
                        if headers.get("content-encoding", "identity").lower() != "identity":
                            raise ExportError("Expected an uncompressed response")
                        if mime not in types:
                            raise ExportError("Unexpected response type")
                        partial = prefix and mime in _HTML
                        if not partial and response.length is not None and response.length > limit:
                            raise ExportError("Response too large")
                        data = response.read(limit if partial else limit + 1)
                        _remaining(end)
                        if len(data) > limit:
                            raise ExportError("Response too large")
                        if response.length and (not partial or len(data) < limit):
                            raise OSError("Truncated response")
                        return data, headers
                    error = f"HTTP {status}"
                    if status not in (408, 425, 429, 500, 502, 503, 504):
                        raise ExportError(
                            error + " (redirects disabled)" if 300 <= status < 400 else error
                        )
                    retry = response.getheader("Retry-After", "")
                    if retry:
                        if not re.fullmatch("[0-9]{1,6}", retry) or int(retry) > 30:
                            raise PolicyError("Server requested a later retry")
                        delay = max(delay, int(retry))
                    if attempt == self.retries and (status == 429 or retry):
                        raise PolicyError("Server requested a later retry")
            except ssl.SSLCertVerificationError as exc:
                raise PolicyError("TLS certificate verification failed") from exc
            except (OSError, http.client.HTTPException):
                error = "Network error"
            finally:
                if watchdog:
                    watchdog.cancel()
                conn.close()
            if attempt == self.retries:
                raise ExportError(f"{error}. Retry the same command with --resume")
            self._next = max(self._next, time.monotonic() + delay)
        raise ExportError("No request attempts")

    def _authorize(self, path: str) -> None:
        if not self._proof:
            raise ProofError("Source ownership has not been verified")
        if time.monotonic() - self._checked >= 300:
            verify(self, *self._proof)
        if self._robots is None:
            try:
                data, _ = self._request("/robots.txt", {"text/plain"}, MAX_ROBOTS, robots=True)
                self._robots = _Robots(data)
                self._next += self._robots.delay - 1.0
            except ExportError as exc:
                raise PolicyError("Cannot safely read robots.txt") from exc
        if not self._robots.allows(path):
            raise ExportError("This path is excluded by robots.txt")

    def _in_scope(self, path: str) -> bool:
        if len(path) > 4096 or _INVALID.search(path) or not path.isascii():
            return False
        raw = path.partition("?")[0]
        if not raw.startswith(self.base + "/") or "//" in raw:
            return False
        try:
            decoded = unquote(raw, errors="strict")
        except UnicodeError:
            return False
        return not (
            re.search(r"%(?:2f|5c)", raw, re.I)
            or re.search(r"[\x00-\x1f\x7f\\%?#;]", decoded)
            or any(p in {".", ".."} for p in decoded.split("/"))
        )

    def get(
        self, path: str, *, image: bool = False, feed: bool = False, max_bytes: int | None = None
    ) -> tuple[bytes, dict[str, str]]:
        if not self._in_scope(path) or (feed and ("?" in path or image)):
            raise PolicyError("Invalid request path")
        if image and not self.image_path(path):
            raise PolicyError("Invalid image path")
        self._authorize(path)
        limit = MAX_IMAGE if image else self.max_response
        if max_bytes is not None:
            if max_bytes < 1:
                raise PolicyError("Invalid transfer limit")
            limit = min(limit, max_bytes)
        return self._request(path, _IMAGES if image else _FEED if feed else _JSON, limit)

    def detect(self) -> str:
        """Inspect just the verified home page, not arbitrary paths or linked sites."""
        path = self.base + "/"
        self._authorize(path)
        data, headers = self._request(path, _HTML | _FEED, MAX_HEAD, prefix=True)
        mime = headers["content-type"].split(";")[0].strip().lower()
        if mime in _FEED:
            self.feed_path = path
            return "feed"
        parsed = _head(data)
        for raw in parsed.feeds:
            if not raw or unsafe_url(raw) or raw.startswith("//"):
                continue
            try:
                link = urlsplit(urljoin(self.site + "/", raw))
                candidate = quote(link.path, safe="/%")
            except ValueError:
                continue
            if (
                link.scheme == "https"
                and link.netloc.lower() == self.host
                and self._in_scope(candidate)
            ):
                self.feed_path = candidate
                break
        if parsed.wordpress:
            return "wordpress"
        return "feed" if self.feed_path else "unknown"

    def api(self, endpoint: str, **params: str | int) -> tuple[Any, dict[str, str]]:
        if not re.fullmatch(r"posts|pages|media/[1-9][0-9]*", endpoint) or "context" in params:
            raise PolicyError("Only public WordPress collections and media are supported")
        path = f"{self.base}/wp-json/wp/v2/{endpoint}?" + urlencode({"context": "view", **params})
        data, headers = self.get(
            path, max_bytes=64 * 1024 if endpoint.startswith("media/") else None
        )
        try:
            return json.loads(data.decode("utf-8")), headers
        except (ValueError, RecursionError) as exc:
            raise ExportError("Invalid JSON response") from exc

    def image_path(self, value: str) -> str | None:
        # Only ordinary WordPress uploads. No query tokens, arbitrary same-origin
        # endpoints, encoded separators or alternate origins supplied by a page.
        if unsafe_url(value) or value.startswith("//"):
            return None
        try:
            url = urlsplit(value)
            if url.scheme or url.netloc:
                if url.scheme != "https" or url.netloc.lower() not in {
                    urlsplit(self.origin).netloc,
                    urlsplit(self.origin).netloc + ":443",
                }:
                    return None
            prefix = self.base + "/wp-content/uploads/"
            if not url.path.startswith(prefix) or re.search(r"%(?:2f|5c)", url.path, re.I):
                return None
            tail = unquote(url.path[len(prefix) :], errors="strict")
        except ValueError:
            return None
        if not re.fullmatch(r".+\.(?:jpe?g|png|gif|webp)", tail, re.I) or any(
            not re.fullmatch(r"[\w-][\w .()-]*", p) or p.endswith((".", " "))
            for p in tail.split("/")
        ):
            return None
        # Keep the source spelling in media-map.json so it matches the imported HTML,
        # including Unicode file names. Only the actual HTTP request needs quoting.
        return url.path


def verify(remote: Remote, method: str, token: str, *, deadline: float | None = None) -> None:
    """Only the fixed proof resource is accessible before an exact match."""
    remote._proof = None
    remote._robots = None
    remote.feed_path = None
    spec = instructions(remote.site, method, token)
    path = urlsplit(spec["target"]).path
    remote._proof_deadline = deadline
    try:
        if method == "dns":
            end = remote._begin()
            _resolve(remote.host, end)
            answer = dns.resolver.resolve(
                spec["target"] + ".", "TXT", search=False, lifetime=_remaining(end)
            )
            _remaining(end)
            ok = any(b"".join(record.strings) == spec["value"].encode("ascii") for record in answer)
        elif method == "file":
            data, _ = remote._request(path, {"text/plain"}, MAX_PROOF)
            ok = data.strip() == spec["value"].encode("ascii")
        elif method == "meta":
            data, _ = remote._request(path, _HTML, MAX_HEAD, prefix=True)
            ok = _head(data).tokens == [token]
        else:
            data, _ = remote._request(path, _JSON, MAX_PROOF)
            ok = json.loads(data.decode("utf-8"), object_pairs_hook=list) == [("proof", token)]
    except PolicyError:
        raise
    except (dns.exception.DNSException, OSError, ValueError, RecursionError, ExportError) as exc:
        raise ProofError("Source control verification failed") from exc
    finally:
        remote._proof_deadline = None
    if not ok or (deadline is not None and time.monotonic() >= deadline):
        raise ProofError("Source control verification failed")
    remote._proof = (method, token)
    remote._checked = time.monotonic()
