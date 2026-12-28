"""Download public WordPress REST records into local files for the MDHAPS import wizard."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import secrets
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
from urllib.parse import quote

from dotenv import dotenv_values

from app.services.cms_sources import HIDDEN
from app.services.domain_proof import (
    MAX_IMAGE,
    PROOF_TTL,
    ExportError,
    PolicyError,
    ProofError,
    Remote,
    instructions,
    methods,
    site_url,
    unsafe_url,
    verify,
)

MIB = 1024 * 1024
MAX_PART = 8 * MIB
MAX_ROWS = 1000
MAX_MANIFEST = 32 * MIB
FIELDS = (
    "id,type,status,slug,link,date,date_gmt,modified_gmt,featured_media,"
    "title.rendered,content.rendered,content.protected,excerpt.rendered,excerpt.protected"
)
FORMATS = {"JPEG": "jpg", "PNG": "png", "GIF": "gif", "WEBP": "webp"}
Record = dict[str, Any]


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


def _integer(value: object) -> TypeGuard[int]:
    return isinstance(value, int) and not isinstance(value, bool)


def _date(value: str) -> str:
    date = datetime.fromisoformat(value)
    if date.tzinfo is None:
        date = date.replace(tzinfo=UTC)
    return date.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def _bytes(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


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
    with os.fdopen(
        os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_BINARY", 0), 0o600),
        "wb",
    ) as target:
        target.write(data)


def _destination(folder: Path, resume: bool) -> None:
    # Exported records must not be served by this installation before review.
    api = Path(__file__).resolve().parent.parent
    root = api.parent.parent
    public = [root / "content" / "uploads", root / "public", root / "core" / "admin" / "public"]
    public.extend((root / "themes").glob("*/public"))
    configured = os.getenv("UPLOADS_DIR") or dotenv_values(api / ".env").get("UPLOADS_DIR")
    if configured:
        public.extend((Path(configured), api / configured))
    destination = folder.resolve()
    if any(destination.is_relative_to(directory.resolve()) for directory in public):
        raise ExportError("Choose a private output directory outside public uploads and site roots")
    if not _regular(folder) or not _regular(folder / "media"):
        raise ExportError("Use a real output directory without links")
    if not resume and folder.exists() and any(folder.iterdir()):
        raise ExportError("Use an empty directory or --resume. Existing files were not changed")
    if resume and not (folder / "manifest.json").is_file():
        raise ExportError("Cannot resume without a manifest")


@contextmanager
def _lock(folder: Path, resume: bool) -> Iterator[None]:
    _destination(folder, resume)
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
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
        self.hidden: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in HIDDEN:
            self.hidden.append(tag)
        elif not self.hidden and tag == "img" and len(self.urls) < 100:
            values = dict(attrs)
            self.urls.append(values.get("src") or values.get("data-src") or "")

    def handle_endtag(self, tag: str) -> None:
        if self.hidden and self.hidden[-1] == tag:
            self.hidden.pop()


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


def image_paths(
    row: Record, remote: Remote, *, include_featured: bool = True
) -> tuple[str | None, list[str | None]]:
    """Collect local upload paths without saving any files or exposing remote errors."""
    parser = Images()
    try:
        parser.feed(row["content"]["rendered"])
        parser.feed(row["excerpt"]["rendered"])
        parser.close()
    except (AssertionError, ValueError) as exc:
        raise ExportError("Invalid HTML in public record") from exc
    featured = None
    media_id = row.get("featured_media")
    if media_id and include_featured:
        try:
            image, _ = remote.api(f"media/{media_id}", _fields="id,media_type,source_url")
            if (
                isinstance(image, dict)
                and image.get("id") == media_id
                and image.get("media_type") == "image"
                and isinstance(image.get("source_url"), str)
            ):
                featured = remote.image_path(image["source_url"])
        except (PolicyError, ProofError):
            raise
        except ExportError:
            pass
    return featured, [featured, *(remote.image_path(src) for src in parser.urls)]


def _images(row: Record, remote: Remote, folder: Path, mapping: dict[str, str], limit: int) -> None:
    featured, paths = image_paths(row, remote, include_featured=len(mapping) < limit)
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
            except (PolicyError, ProofError):
                raise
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
        and not unsafe_url(link)
        else fallback
    )
    media = item.get("featured_media")
    if _integer(media) and media >= 0:
        result["featured_media"] = media
    return result


def read_page(remote: Remote, query: Query, kind: str, cursor: Record) -> list[Record]:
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


def export(
    query: Query,
    folder: Path,
    *,
    resume: bool,
    remote: Remote,
) -> Record:
    if remote.site != query.site or not remote.verified:
        raise ProofError("Verify control of this site before exporting")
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
                for item in read_page(remote, query, kind, cursor):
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
        allow_abbrev=False,
        description="Copy public WordPress REST posts and pages to local UTF-8 JSON arrays.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""Examples (from core/api):
  python -m scripts.export_wordpress https://example.org --confirm-rights --verify file --output ./wp-export
  python -m scripts.export_wordpress https://example.org --confirm-rights --verify file --output ./wp-export --resume
  python -m scripts.export_wordpress https://example.org/blog --confirm-rights --verify dns --output ./news --types posts \\
    --after 2024-01-01 --before 2025-01-01 --limit 500 --media

Upload only part-*.json to the WordPress REST importer (at most 1,000 records
and 8 MiB per file, checkpointed per REST page). Keep manifest.json for --resume.
Confirm rights and prove site control again on every run, including --resume.
Repeat the same filters when resuming. Use a new directory if the site changes.
This is a live public export, not a database snapshot. No redirects or logins.
--media writes media-map.json and verified JPEG, PNG, WebP or GIF files from
same-site wp-content/uploads (8 MiB and 25 MP each). External, signed, unsafe
and unavailable images are skipped. Review rendered HTML before publishing.""",
    )
    parser.add_argument("site", help="HTTPS WordPress root, e.g. https://example.org/blog")
    parser.add_argument(
        "--confirm-rights",
        action="store_true",
        required=True,
        help="I may migrate this site and its content and process the included personal data",
    )
    parser.add_argument(
        "--verify",
        choices=methods,
        required=True,
        help="Publish a new proof of control, then press Enter within 15 minutes",
    )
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
        "--timeout", type=int, default=30, help="Request deadline in seconds: 1–300 (default 30)"
    )
    return parser


def _challenge(remote: Remote, method: str) -> None:
    # This code exists only for this invocation. Never trust a manifest, command-line
    # token or stale public marker as authorization for another export.
    token = secrets.token_urlsafe(32)
    spec = instructions(remote.site, method, token)
    expires = time.monotonic() + PROOF_TTL
    print(
        f"Publish this {method} proof within 15 minutes. Keep it available throughout the export.\n"
        f"Target: {spec['target']}\nValue: {spec['value']}\n"
        "Remove the proof after the export. Never supply passwords or API keys.",
        file=sys.stderr,
    )
    try:
        input("Press Enter when ready to verify. ")
    except (KeyboardInterrupt, EOFError) as exc:
        raise ProofError("Verification cancelled") from exc
    if time.monotonic() >= expires:
        raise ProofError("Challenge expired. Run the command again")
    verify(remote, method, token, deadline=expires)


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
        remote = Remote(query.site, args.timeout, args.retries)
        _destination(args.output, args.resume)
        _challenge(remote, args.verify)
        result = export(query, args.output, resume=args.resume, remote=remote)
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
