"""After publication, check a slice of redirects.csv against your own HTTPS origin.

Only the target paths in rows marked linked are checked. No source URL,
redirect, cookie, proxy setting or response body is consumed. The command
does not connect to the CMS database or change the published site.
"""

import argparse
import csv
import http.client
import ipaddress
import re
import ssl
import threading
import time
from collections import Counter
from contextlib import closing
from itertools import islice
from pathlib import Path
from urllib.parse import urlsplit

from app.services import domain_proof as proof

# Match wp_reports.FIELDS without initializing application models, settings or a database.
FIELDS = ("kind", "wp_id", "source_url", "target_url", "state", "reason", "content_id", "version")
MAX_ROWS = 500
INTERVAL = 1.0
TIMEOUT = 10
SLUG = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,253}[a-z0-9])?")


def _host(origin: str) -> str:
    if urlsplit(origin).path not in ("", "/"):
        raise ValueError("Expected an origin, not a path")
    return urlsplit(proof.site_url(origin)).netloc


def _status(host: str, path: str, context: ssl.SSLContext) -> int:
    """Use the importer's public-address checks and pinned TLS connection."""
    end = time.monotonic() + TIMEOUT
    address = proof._resolve(host, end)
    with closing(http.client.HTTPSConnection(host, context=context, timeout=TIMEOUT)) as connection:
        connection.auto_open = False  # never resolve the name again in http.client
        stream = proof._open_tls(host, address, context, end)
        connection.sock = stream
        if ipaddress.ip_address(stream.getpeername()[0]) != ipaddress.ip_address(address):
            raise proof.PolicyError("Unexpected connection address")
        stream.settimeout(proof._remaining(end))
        stop = threading.Timer(proof._remaining(end), proof._interrupt, args=(stream,))
        stop.daemon = True
        stop.start()
        try:
            connection.request(
                "GET",
                path,
                headers={
                    "Accept": "text/html",
                    "User-Agent": "MDHAPS/1",
                    "Connection": "close",
                },
            )
            with closing(connection.getresponse()) as response:
                proof._remaining(end)
                return response.status
        finally:
            stop.cancel()


def _rows(source: Path, offset: int, limit: int) -> list[list[str]]:
    if not 1 <= limit <= MAX_ROWS or offset < 0 or offset > 1_000_000:
        raise ValueError("Invalid slice")
    if not source.is_file() or source.stat().st_size > 512 * 1024 * 1024:
        raise ValueError("Invalid input file")
    with source.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.reader(file, strict=True)
        if tuple(next(reader, [])) != FIELDS:
            raise ValueError("Expected redirects.csv")
        rows = []
        for row in islice(reader, offset, offset + limit):
            if len(row) != len(FIELDS) or any(len(cell) > 2048 or "\0" in cell for cell in row):
                raise ValueError("Invalid CSV row")
            rows.append(row)
        return rows


def _valid_path(kind: str, path: str) -> bool:
    prefix = {"page": "/", "post": "/blog/"}.get(kind)
    return bool(prefix and path.startswith(prefix) and SLUG.fullmatch(path[len(prefix) :]))


def _cell(value: str) -> str:
    # The operator may have edited the export in a spreadsheet.
    return "'" + value if value.lstrip().startswith(("=", "+", "-", "@")) else value


def check(
    origin: str, source: Path, output: Path, *, offset: int = 0, limit: int = 100
) -> Counter[str]:
    host = _host(origin)
    rows = _rows(source, offset, limit)
    context = ssl.create_default_context()
    cache: dict[str, tuple[str, str]] = {}
    counts: Counter[str] = Counter()
    earliest = 0.0
    paused = False
    # Exclusive create prevents accidentally replacing the source or a prior report.
    with output.open("x", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file)
        writer.writerow([*FIELDS, "http_status", "check"])
        for row in rows:
            kind, _, _, path, state, *_ = row
            code = ""
            if state != "linked":
                outcome = "map_issue"
            elif not _valid_path(kind, path):
                outcome = "invalid_path"
            elif path in cache:
                code, outcome = cache[path]
            elif paused:
                outcome = "paused"
            else:
                if (delay := earliest - time.monotonic()) > 0:
                    time.sleep(delay)
                earliest = time.monotonic() + INTERVAL
                try:
                    status = _status(host, path, context)
                    code = str(status)
                    paused = status in (429, 503)
                    if status == 404:
                        outcome = "not_found"
                    elif 300 <= status < 400:
                        outcome = "redirect"
                    elif status == 200:
                        outcome = "ok"
                    else:
                        outcome = "http_error"
                except proof.PolicyError:
                    paused = True
                    outcome = "blocked"
                except (proof.ExportError, OSError, http.client.HTTPException):
                    outcome = "unavailable"
                cache[path] = code, outcome
            counts[outcome] += 1
            writer.writerow([*map(_cell, row), code, outcome])
            file.flush()
    return counts


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--origin", required=True, help="Your published site, e.g. https://www.example.org"
    )
    parser.add_argument("--input", required=True, type=Path, help="Exported redirects.csv")
    parser.add_argument("--output", required=True, type=Path, help="A new CSV report")
    parser.add_argument("--offset", type=int, default=0, help="Rows to skip, excluding the header")
    parser.add_argument(
        "--limit", type=int, default=100, help=f"Rows to check, 1–{MAX_ROWS} (default 100)"
    )
    args = parser.parse_args(argv)
    try:
        results = check(args.origin, args.input, args.output, offset=args.offset, limit=args.limit)
    except FileExistsError:
        parser.error("Choose a new output path. Existing files are never replaced.")
    except (ValueError, csv.Error, OSError):
        parser.error("Check the public HTTPS origin, input CSV, output path and slice.")
    print(f"Checked {results.total()} rows. OK {results['ok']}.")
    return 0 if results.total() == results["ok"] and results.total() else 1


if __name__ == "__main__":
    raise SystemExit(main())
