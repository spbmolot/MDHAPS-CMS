"""Download public WordPress REST records into local files for the MDHAPS import wizard."""

from __future__ import annotations

import argparse
import hashlib
import http.client
import io
import ipaddress
import json
import os
import re
import socket
import ssl
import stat
import sys
import tempfile
import time
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, TypeGuard
from urllib.parse import quote, unquote, urlencode, urlsplit

MIB = 1024 * 1024
MAX_PART = 8 * MIB
MAX_ROWS = 1000
MAX_RESPONSE = 32 * MIB
MAX_IMAGE = 8 * MIB
MAX_MANIFEST = 32 * MIB
FIELDS = (
    "id,type,status,slug,link,date,date_gmt,modified_gmt,featured_media,"
    "title.rendered,content.rendered,content.protected,excerpt.rendered,excerpt.protected"
)
FORMATS = {"JPEG": "jpg", "PNG": "png", "GIF": "gif", "WEBP": "webp"}
Record = dict[str, Any]


class ExportError(Exception):
    """An actionable failure without response bodies or potentially sensitive URLs."""


@dataclass(frozen=True)
class Query:
    site: str
    types: list[str]
    per_page: int
    after: str | None
    before: str | None
    limit: int | None
    media: bool
    media_limit: int


def _public(address: str) -> bool:
    ip = ipaddress.ip_address(address)
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return ip.is_global and not ip.is_multicast and not ip.is_reserved


def _integer(value: object) -> TypeGuard[int]:
    return isinstance(value, int) and not isinstance(value, bool)


def _unsafe_url(value: str) -> bool:
    return len(value) > 4096 or bool(re.search(r"[\x00-\x20\x7f\\?#]", value))


def site_url(value: str) -> str:
    """Take a site root, never an endpoint, credential, query string or redirect target."""
    problem = "Use a public HTTPS site root without credentials, query, fragment or custom port"
    if _unsafe_url(value):
        raise ValueError(problem)
    url = urlsplit(value)
    if (
        url.scheme != "https"
        or not url.hostname
        or url.username is not None
        or url.netloc.endswith(":")
        or url.port not in (None, 443)
    ):
        raise ValueError(problem)
    host = url.hostname.encode("idna").decode("ascii").lower()
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        if (
            not re.fullmatch(
                r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{0,61}[a-z0-9]", host
            )
            or host.endswith((".localhost", ".local", ".internal"))
            or len(host) > 253
        ):
            raise ValueError(problem) from None
    else:
        if "%" in host or not _public(host):
            raise ValueError(problem)
        if address.version == 6:
            host = f"[{host}]"
    if url.netloc.encode("idna").decode("ascii").lower() not in {host, host + ":443"}:
        raise ValueError(problem)
    path = url.path.rstrip("/")
    if path and (
        not re.fullmatch(r"(?:/[\w.-]+)+", path) or any(p in {".", ".."} for p in path.split("/"))
    ):
        raise ValueError(
            "Use the WordPress installation path without traversal or encoded segments"
        )
    if path.lower().endswith(("/wp-json", "/wp-json/wp/v2")):
        raise ValueError("Enter the WordPress site root without /wp-json")
    return "https://" + host + quote(path)


def _date(value: str) -> str:
    date = datetime.fromisoformat(value)
    if date.tzinfo is None:
        date = date.replace(tzinfo=UTC)
    return date.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def _bytes(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class Remote:
    """One fixed origin. No cookies, proxy environment, credentials, Link headers or redirects."""

    def __init__(self, site: str, timeout: int, retries: int) -> None:
        root = urlsplit(site)
        self.host = root.hostname or ""
        self.base = root.path
        self.origin = "https://" + root.netloc
        self.timeout = timeout
        self.retries = retries
        self.context = ssl.create_default_context()

    def get(self, path: str, *, image: bool = False) -> tuple[bytes, dict[str, str]]:
        max_size = MAX_IMAGE if image else MAX_RESPONSE
        if not path.startswith("/") or path.startswith("//"):
            raise ExportError("Invalid request path")
        for attempt in range(self.retries + 1):
            conn = http.client.HTTPSConnection(
                self.host, timeout=self.timeout, context=self.context
            )
            delay = min(2**attempt, 30)
            try:
                addresses = socket.getaddrinfo(self.host, 443, type=socket.SOCK_STREAM)
                if not addresses or any(not _public(str(row[4][0])) for row in addresses):
                    raise ExportError("Only publicly reachable hosts are allowed")
                conn.connect()
                # DNS may have changed between resolution and connection.
                if conn.sock is None or not _public(conn.sock.getpeername()[0]):
                    raise ExportError("Refusing a non-public connection")
                conn.request(
                    "GET",
                    path,
                    headers={
                        "Accept": "image/*" if image else "application/json",
                        "Accept-Encoding": "identity",
                        "User-Agent": "MDHAPS-WordPress-Export/1",
                    },
                )
                response = conn.getresponse()
                status = response.status
                if status == 200:
                    headers = {k.lower(): v for k, v in response.getheaders()}
                    mime = headers.get("content-type", "").split(";")[0].strip().lower()
                    if headers.get("content-encoding", "identity").lower() != "identity":
                        raise ExportError("Expected an uncompressed response")
                    if image and mime not in {"image/jpeg", "image/png", "image/gif", "image/webp"}:
                        raise ExportError("Unsupported image response")
                    if not image and mime != "application/json":
                        raise ExportError("Expected a WordPress JSON response")
                    data = response.read(max_size + 1)
                    if len(data) > max_size:
                        raise ExportError("Response too large. Reduce --per-page or skip --media")
                    if response.length:
                        raise OSError("Truncated response")
                    return data, headers
                error = f"HTTP {status}"
                if status not in (408, 425, 429, 500, 502, 503, 504):
                    raise ExportError(
                        error + " (redirects disabled)" if 300 <= status < 400 else error
                    )
                retry = response.getheader("Retry-After", "")
                if retry and re.fullmatch("[0-9]{1,6}", retry):
                    delay = min(max(delay, int(retry)), 30)
            except ssl.SSLCertVerificationError as exc:
                raise ExportError("TLS certificate verification failed") from exc
            except (OSError, http.client.HTTPException):
                error = "Network error"
            finally:
                conn.close()
            if attempt == self.retries:
                raise ExportError(f"{error}. Retry the same command with --resume")
            print(f"{error}. Retry {attempt + 1}/{self.retries} in {delay}s", file=sys.stderr)
            time.sleep(delay)
        raise ExportError("No request attempts")

    def api(self, endpoint: str, **params: str | int) -> tuple[Any, dict[str, str]]:
        path = f"{self.base}/wp-json/wp/v2/{endpoint}?" + urlencode({"context": "view", **params})
        data, headers = self.get(path)
        try:
            return json.loads(data.decode("utf-8")), headers
        except (ValueError, RecursionError) as exc:
            raise ExportError("Invalid JSON response") from exc

    def image_path(self, value: str) -> str | None:
        # Only ordinary WordPress uploads. No query tokens, arbitrary same-origin
        # endpoints, encoded separators or alternate origins supplied by a page.
        if _unsafe_url(value) or value.startswith("//"):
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


def _regular(path: Path) -> bool:
    # Also refuse Windows directory junctions on Python versions without is_junction().
    if path.is_symlink():
        return False
    return not path.exists() or not (
        getattr(path.stat(), "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )


def _read(path: Path, maximum: int) -> bytes:
    if not _regular(path) or not path.is_file() or path.stat().st_size > maximum:
        raise ExportError(f"Missing or unsafe file: {path.name}")
    return path.read_bytes()


def _write_once(path: Path, data: bytes) -> None:
    if path.exists() or path.is_symlink():
        if _read(path, len(data)) != data:
            raise ExportError(f"Refusing to overwrite {path.name}")
        return  # Identical image or an interrupted write before the last checkpoint.
    with path.open("xb") as target:
        target.write(data)


@contextmanager
def _lock(folder: Path, resume: bool) -> Iterator[None]:
    folder.mkdir(parents=True, exist_ok=True)
    if not _regular(folder) or not _regular(folder / "media"):
        raise ExportError("Use a real output directory without links")
    if not resume and any(folder.iterdir()):
        raise ExportError("Use an empty directory or --resume. Existing files were not changed")
    lock = folder / ".export.lock"
    if not _regular(lock):
        raise ExportError("Unsafe lock file")
    with lock.open("a+b" if resume else "x+b") as handle:
        try:
            if sys.platform == "win32":
                import msvcrt

                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise ExportError("Another export is using this directory") from exc
        yield


def _checkpoint(folder: Path, state: Record) -> None:
    data = _bytes(state)
    if len(data) > MAX_MANIFEST:
        raise ExportError("Manifest too large. Use a smaller date range")
    with tempfile.NamedTemporaryFile(dir=folder, delete=False) as target:
        tmp = Path(target.name)
        target.write(data)
        target.flush()
        os.fsync(target.fileno())
    try:
        os.replace(tmp, folder / "manifest.json")
    finally:
        tmp.unlink(missing_ok=True)


def _parts(rows: list[Record]) -> Iterator[tuple[bytes, int]]:
    # Count encoded bytes including brackets, commas and any multibyte text.
    current: list[bytes] = []
    size = 2
    for row in rows:
        data = _bytes(row)
        if len(data) + 2 > MAX_PART:
            raise ExportError(f"WordPress ID {row['id']} exceeds the 8 MiB import limit")
        if current and (size + len(data) + 1 > MAX_PART or len(current) == MAX_ROWS):
            yield b"[" + b",".join(current) + b"]", len(current)
            current, size = [], 2
        size += len(data) + bool(current)
        current.append(data)
    if current:
        yield b"[" + b",".join(current) + b"]", len(current)


def _part(index: int) -> str:
    return f"part-{index:06d}.json"


def _restore(folder: Path, query: Query, remote: Remote) -> Record:
    try:
        state: Record = json.loads(_read(folder / "manifest.json", MAX_MANIFEST))
        if state["version"] != 1 or state["query"] != asdict(query):
            raise ExportError("Resume requires the same site, filters and limits")
        count = 0
        for index, part in enumerate(state["parts"], 1):
            name = _part(index)
            data = _read(folder / name, MAX_PART)
            if part["file"] != name or part["sha256"] != _sha(data):
                raise ExportError(f"File changed: {name}")
            rows = json.loads(data)
            if not isinstance(rows, list) or not 1 <= len(rows) == part["rows"] <= MAX_ROWS:
                raise ExportError(f"Wrong row count: {name}")
            count += len(rows)
        if count != state["count"] or not isinstance(state["complete"], bool):
            raise ExportError("Inconsistent manifest")
        seen = 0
        for kind in query.types:
            cursor = state["progress"][kind]
            if any(
                not _integer(cursor[k]) or cursor[k] < 0
                for k in ("pages", "last", "total", "skipped")
            ):
                raise ExportError("Invalid resume cursor")
            scanned = min(cursor["pages"] * query.per_page, cursor["total"])
            if (
                cursor["pages"] > max(1, (cursor["total"] + query.per_page - 1) // query.per_page)
                or cursor["skipped"] > scanned
                or bool(scanned) != bool(cursor["last"])
                or (
                    state["complete"]
                    and count != query.limit
                    and (not cursor["pages"] or scanned != cursor["total"])
                )
            ):
                raise ExportError("Inconsistent resume cursor")
            seen += scanned - cursor["skipped"]
        if count != (min(seen, query.limit) if query.limit else seen):
            raise ExportError("Inconsistent record count in manifest")
        for url, path in state["images"].items():
            match = re.fullmatch(r"media/([a-f0-9]{64})\.(jpg|png|gif|webp)", path)
            if not match or not query.media or not remote.image_path(url):
                raise ExportError("Invalid file in media map")
            if _sha(_read(folder / path, MAX_IMAGE)) != match[1]:
                raise ExportError(f"File changed: {path}")
        if query.media and state["complete"]:
            if _read(folder / "media-map.json", MAX_MANIFEST) != _bytes(state["images"]):
                raise ExportError("File changed: media-map.json")
        return state
    except (KeyError, ValueError, TypeError, AttributeError, RecursionError) as exc:
        raise ExportError("Invalid manifest or export file") from exc


class Images(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.urls: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "img" and len(self.urls) < 100:
            values = dict(attrs)
            self.urls.append(values.get("src") or values.get("data-src") or "")


def _extension(data: bytes) -> str:
    from PIL import Image

    try:
        with Image.open(io.BytesIO(data), formats=list(FORMATS)) as picture:
            if picture.width * picture.height > 25_000_000 or not picture.format:
                raise ExportError("Image dimensions exceed 25 MP")
            extension = FORMATS[picture.format]
            picture.verify()
            return extension
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as exc:
        raise ExportError("Invalid image") from exc


def _images(row: Record, remote: Remote, folder: Path, mapping: dict[str, str], limit: int) -> None:
    parser = Images()
    parser.feed(row["content"]["rendered"])
    parser.feed(row["excerpt"]["rendered"])
    parser.close()
    featured = None
    media_id = row.get("featured_media")
    if media_id and len(mapping) < limit:
        try:
            image, _ = remote.api(f"media/{media_id}", _fields="id,media_type,source_url")
            if (
                isinstance(image, dict)
                and image.get("id") == media_id
                and image.get("media_type") == "image"
                and isinstance(image.get("source_url"), str)
            ):
                featured = remote.image_path(image["source_url"])
        except ExportError as exc:
            print(f"Skipping attachment {media_id}: {exc}", file=sys.stderr)
    paths = [featured, *(remote.image_path(src) for src in parser.urls)]
    for path in dict.fromkeys(paths):
        if not path:
            continue
        url = remote.origin + path
        if url not in mapping:
            if len(mapping) >= limit:
                continue
            try:
                data, _ = remote.get(quote(path, safe="/()%"), image=True)
                extension = _extension(data)
            except ExportError as exc:
                print(f"Skipping image for ID {row['id']}: {exc}", file=sys.stderr)
                continue
            name = f"media/{_sha(data)}.{extension}"
            _write_once(folder / name, data)
            mapping[url] = name
        if path == featured:
            row["featured_image_url"] = url


def public_record(item: Record, kind: str, remote: Remote) -> Record | None:
    if item.get("status") != "publish" or item.get("type") != kind[:-1] or item.get("password"):
        return None
    result = {"id": item["id"], "type": item["type"], "status": "publish"}
    for key in ("title", "content", "excerpt"):
        block = item.get(key, {})
        if not isinstance(block, dict) or block.get("protected", False) is not False:
            return None
        rendered = block.get("rendered", "")
        if not isinstance(rendered, str) or (key != "excerpt" and "rendered" not in block):
            raise ExportError(f"Missing rendered {key} for WordPress ID {item['id']}")
        result[key] = {"rendered": rendered}
        if key != "title":
            result[key]["protected"] = False
    for key in ("slug", "date", "date_gmt", "modified_gmt"):
        if isinstance(item.get(key), str):
            result[key] = item[key]
    # Keep stable source identity for plain WordPress permalinks and installations
    # whose REST responses omit link. Never copy arbitrary query or fragment data.
    key = "page_id" if kind == "pages" else "p"
    result["source_site"] = remote.origin + remote.base
    fallback = f"{remote.origin}{remote.base}/?{key}={item['id']}"
    link = item.get("link")
    result["link"] = (
        link
        if isinstance(link, str)
        and len(link) <= 2048
        and link.startswith(remote.origin + "/")
        and not _unsafe_url(link)
        else fallback
    )
    media = item.get("featured_media")
    if _integer(media) and media >= 0:
        result["featured_media"] = media
    return result


def _page(remote: Remote, query: Query, kind: str, cursor: Record) -> list[Record]:
    page = cursor["pages"] + 1
    params = {k: v for k, v in (("after", query.after), ("before", query.before)) if v}
    rows, headers = remote.api(
        kind,
        status="publish",
        page=page,
        per_page=query.per_page,
        _fields=FIELDS,
        orderby="id",
        order="asc",
        **params,
    )
    try:
        total = int(headers["x-wp-total"])
        pages = int(headers["x-wp-totalpages"])
    except (ValueError, KeyError) as exc:
        raise ExportError("Missing or invalid X-WP-Total / X-WP-TotalPages headers") from exc
    expected = min(query.per_page, total - (page - 1) * query.per_page)
    if (
        not isinstance(rows, list)
        or len(rows) != expected
        or pages != (total + query.per_page - 1) // query.per_page
        or (page > 1 and cursor["total"] != total)
    ):
        raise ExportError(
            "WordPress collection changed or pagination is inconsistent. Restart in a new directory"
        )
    cursor.update(pages=page, total=total)
    return rows


def export(query: Query, folder: Path, *, resume: bool, retries: int, timeout: int) -> Record:
    remote = Remote(query.site, timeout, retries)
    with _lock(folder, resume):
        if resume:
            state = _restore(folder, query, remote)
        else:
            state = {
                "version": 1,
                "query": asdict(query),
                "complete": False,
                "count": 0,
                "progress": {
                    kind: {"pages": 0, "last": 0, "total": 0, "skipped": 0} for kind in query.types
                },
                "parts": [],
                "images": {},
            }
            _checkpoint(folder, state)
        if query.media:
            (folder / "media").mkdir(exist_ok=True)
        for kind in query.types:
            cursor = state["progress"][kind]
            while not cursor["pages"] or cursor["pages"] * query.per_page < cursor["total"]:
                if query.limit and state["count"] >= query.limit:
                    break
                kept = []
                for item in _page(remote, query, kind, cursor):
                    if (
                        not isinstance(item, dict)
                        or not _integer(item.get("id"))
                        or item["id"] <= cursor["last"]
                    ):
                        raise ExportError(f"Expected unique, increasing WordPress IDs in {kind}")
                    cursor["last"] = item["id"]
                    row = public_record(item, kind, remote)
                    if row is None:
                        cursor["skipped"] += 1
                        continue
                    if query.media:
                        _images(row, remote, folder, state["images"], query.media_limit)
                    kept.append(row)
                    state["count"] += 1
                    if query.limit and state["count"] >= query.limit:
                        break
                for data, count in _parts(kept):
                    name = _part(len(state["parts"]) + 1)
                    _write_once(folder / name, data)
                    state["parts"].append({"file": name, "sha256": _sha(data), "rows": count})
                _checkpoint(folder, state)
                print(
                    f"{kind} page {cursor['pages']}/{max(1, (cursor['total'] + query.per_page - 1) // query.per_page)}: "
                    f"{state['count']} exported, "
                    f"{cursor['skipped']} skipped in {kind}, {len(state['images'])} images",
                    file=sys.stderr,
                )
        if {p.name for p in folder.glob("part-*.json")} != {p["file"] for p in state["parts"]}:
            raise ExportError("Unexpected part files. Inspect this directory before importing")
        if query.media:
            _write_once(folder / "media-map.json", _bytes(state["images"]))
        if not state["complete"]:
            state["complete"] = True
            _checkpoint(folder, state)
        return state


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Copy public WordPress REST posts and pages to local UTF-8 JSON arrays.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""Examples (from core/api):
  python -m scripts.export_wordpress https://example.org --output ./wp-export
  python -m scripts.export_wordpress https://example.org --output ./wp-export --resume
  python -m scripts.export_wordpress https://example.org/blog --output ./news --types posts \\
    --after 2024-01-01 --before 2025-01-01 --limit 500 --media

Upload only part-*.json to the WordPress REST importer (at most 1,000 records
and 8 MiB per file, checkpointed per REST page). Keep manifest.json for --resume.
Repeat the same filters when resuming. Use a new directory if the site changes.
This is a live public export, not a database snapshot. No redirects or logins.
--media writes media-map.json and verified JPEG, PNG, WebP or GIF files from
same-site wp-content/uploads (8 MiB and 25 MP each). External, signed, unsafe
and unavailable images are skipped. Review rendered HTML before publishing.""",
    )
    parser.add_argument("site", help="HTTPS WordPress root, e.g. https://example.org/blog")
    parser.add_argument("--output", "-o", required=True, type=Path, help="Empty output directory")
    parser.add_argument(
        "--types", choices=("posts", "pages"), nargs="+", default=["posts", "pages"]
    )
    parser.add_argument(
        "--per-page", type=int, default=100, help="Records per REST request: 1–100 (default 100)"
    )
    parser.add_argument(
        "--after", type=_date, help="Published after date or ISO 8601 time (default zone UTC)"
    )
    parser.add_argument(
        "--before", type=_date, help="Published before date or ISO 8601 time (default zone UTC)"
    )
    parser.add_argument(
        "--limit", type=int, help="Maximum exported records across both types (default all)"
    )
    parser.add_argument(
        "--media", action="store_true", help="Also download featured images and inline img src"
    )
    parser.add_argument(
        "--media-limit", type=int, default=1000, help="Saved image URLs: 1–1000 (default 1000)"
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Verify checksums and resume after the last saved page",
    )
    parser.add_argument(
        "--retries", type=int, default=3, help="Transient retries per request: 0–8 (default 3)"
    )
    parser.add_argument(
        "--timeout", type=int, default=30, help="Socket timeout in seconds: 1–300 (default 30)"
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    if args.after and args.before and args.after >= args.before:
        parser.error("--after must precede --before")
    if (
        not 1 <= args.per_page <= 100
        or (args.limit is not None and args.limit < 1)
        or not 1 <= args.media_limit <= 1000
    ):
        parser.error("Use --per-page 1–100, --media-limit 1–1000 and a positive --limit")
    if not 0 <= args.retries <= 8 or not 1 <= args.timeout <= 300:
        parser.error("Use --retries 0–8 and --timeout 1–300")
    try:
        site = site_url(args.site)
    except ValueError:
        parser.error(
            "Use a public HTTPS site root without credentials, query, fragment or custom port"
        )
    query = Query(
        site,
        list(dict.fromkeys(args.types)),
        args.per_page,
        args.after,
        args.before,
        args.limit,
        args.media,
        args.media_limit,
    )
    try:
        result = export(
            query, args.output, resume=args.resume, retries=args.retries, timeout=args.timeout
        )
    except ExportError as exc:
        print(f"Export stopped: {exc}", file=sys.stderr)
        return 1
    except (OSError, UnicodeError) as exc:
        print(f"Export stopped: {type(exc).__name__}. Check files and encoding", file=sys.stderr)
        return 1
    print(
        f"Done. {result['count']} records in {len(result['parts'])} part files, {len(result['images'])} images"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
