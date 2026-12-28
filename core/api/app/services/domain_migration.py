"""In-memory domain import. All network operations run on a worker thread."""

import hashlib
import json
import re
import time
from collections.abc import Iterator
from itertools import chain, zip_longest
from typing import Any
from urllib.parse import quote, unquote, urlsplit

from fastapi import HTTPException

from app.services import domain_proof as proof
from app.services import transfer_images as images
from app.services import transfer_stage as stage
from app.services.cms_migration import LIMIT, parse_migration
from scripts import export_wordpress as wp


def budget_for(owner: str, state: stage.State) -> stage.RequestBudget:
    host_key = hashlib.sha256(urlsplit(state["site"]).netloc.encode()).hexdigest()
    return stage.RequestBudget(owner, state, host_key)


def verified(budget: stage.RequestBudget) -> proof.Remote:
    state = budget.state
    remote = proof.Remote(
        state["site"],
        timeout=10,
        retries=0,
        max_response=LIMIT,
        before_request=budget.before_request,
    )
    remaining = state.get("proof_until", state["expires"]) - time.time()
    if remaining <= 0:
        raise proof.ProofError("The challenge has expired")
    proof.verify(remote, state["method"], state["token"], deadline=time.monotonic() + remaining)
    return remote


def identify(budget: stage.RequestBudget) -> tuple[str, str | None]:
    remote = verified(budget)
    try:
        return remote.detect(), remote.feed_path
    except (proof.ProofError, proof.PolicyError):
        raise
    except proof.ExportError:
        # A site can expose an API or feed without an HTML homepage.
        return "unknown", None


def feed_location(site: str, path: str | None) -> str:
    """Accept only an installation-relative, public feed path. No arbitrary query or credentials."""
    try:
        if not path or re.search(r"%[0-7]", path):
            raise ValueError
        decoded = unquote(path, errors="strict")
        if not re.fullmatch(r"/(?:[\w.-]+/)*[\w.-]*", decoded) or any(
            segment in (".", "..") for segment in decoded.split("/")
        ):
            raise ValueError
        canonical = quote(decoded)
        if not canonical.startswith(urlsplit(site).path + "/"):
            raise ValueError
        return canonical
    except (ValueError, UnicodeError) as exc:
        raise HTTPException(422, "invalid_site") from exc


def collect_images(
    remote: proof.Remote,
    row: dict[str, Any],
    state: stage.State,
    fields: dict[str, str],
    visited: set[str],
) -> None:
    if len(visited) >= images.MAX_COUNT:
        return
    featured, paths = wp.image_paths(row, remote)
    for path in dict.fromkeys(paths):
        if not path:
            continue
        url = remote.origin + path
        if url not in visited and len(visited) < images.MAX_COUNT:
            visited.add(url)
            try:
                data, headers = remote.get(
                    quote(path, safe="/()%"), image=True, max_bytes=images.MAX_BYTES
                )
                picture = images.clean(data, headers["content-type"].split(";")[0].strip().lower())
            except (proof.PolicyError, proof.ProofError):
                raise
            except (proof.ExportError, HTTPException) as exc:
                # Unavailable or malformed pictures stay unmapped and show a warning.
                if isinstance(exc, HTTPException) and exc.detail not in (
                    "invalid_media",
                    "too_large",
                ):
                    raise
                continue
            state["links"][url] = images.add(state, picture, fields)
        if path == featured and url in state["links"]:
            row["featured_image_url"] = url


def _collection(
    remote: proof.Remote, query: wp.Query, kind: str, counts: dict[str, int]
) -> Iterator[tuple[str, dict[str, Any]]]:
    cursor = {"pages": 0, "total": 0}
    last = 0
    while not cursor["pages"] or cursor["pages"] * query.per_page < cursor["total"]:
        items = wp.read_page(remote, query, kind, cursor)
        counts["total"] = cursor["total"]
        for item in items:
            if (
                not isinstance(item, dict)
                or not isinstance(item.get("id"), int)
                or isinstance(item["id"], bool)
                or item["id"] <= last
            ):
                raise proof.ExportError("Invalid collection")
            last = item["id"]
            yield kind, item


def wordpress(remote: proof.Remote, state: stage.State, fields: dict[str, str]) -> str:
    limit = state["limit"]
    selection = state.get("wp_type") or "both"
    query = wp.Query(
        remote.site,
        ["posts", "pages"] if selection == "both" else [selection],
        min(limit, 100),
        None,
        None,
        limit,
        state["media"],
        images.MAX_COUNT,
    )
    rows: list[str] = []
    visited: set[str] = set()
    size = 2
    counts = {kind: {"total": 0, "included": 0, "skipped": 0} for kind in query.types}
    # Alternate the two collections, then fill unused slots from the longer one.
    # The first pair also obtains both WordPress totals when the limit is one.
    streams = [_collection(remote, query, kind, counts[kind]) for kind in query.types]
    for entry in chain.from_iterable(zip_longest(*streams)):
        if entry is None:
            continue
        kind, item = entry
        row = wp.public_record(item, kind, remote)
        if row is None:
            counts[kind]["skipped"] += 1
            continue
        if query.media:
            collect_images(remote, row, state, fields, visited)
        record = json.dumps(row, ensure_ascii=False, separators=(",", ":"))
        size += len(record.encode()) + int(bool(rows))
        if size > LIMIT:
            raise HTTPException(413, "too_large")
        rows.append(record)
        counts[kind]["included"] += 1
        if len(rows) == limit:
            break
    for tally in counts.values():
        tally["remaining"] = tally["total"] - tally["included"] - tally["skipped"]
    state["wp_counts"] = counts
    return "[" + ",".join(rows) + "]"


def download(budget: stage.RequestBudget) -> tuple[dict[str, Any], dict[str, str]]:
    remote = verified(budget)
    # Keep private bytes and links out of the per-request progress snapshots.
    result: dict[str, Any] = {
        "images": {},
        "size": 0,
        "links": {},
        "id": budget.state["id"],
        "limit": budget.state["limit"],
        "media": budget.state["media"],
    }
    fields: dict[str, str] = {}
    if budget.state["kind"] == "wordpress":
        result["wp_type"] = budget.state.get("wp_type")
        data = wordpress(remote, result, fields)
        if data == "[]":
            return {"wp_counts": result["wp_counts"], "error": "wp_empty"}, {}
        expected = "wp_rest"
    else:
        body, _ = remote.get(budget.state["feed_path"], feed=True, max_bytes=LIMIT)
        data = body.decode("utf-8-sig")
        expected = "auto"
    kind, _ = parse_migration(data, expected)
    if expected == "auto" and kind not in {"atom", "rss", "jsonfeed"}:
        raise HTTPException(422, "invalid_export")
    fields["export"] = data
    return {**result, "format": kind}, fields
