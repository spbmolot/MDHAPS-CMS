"""Immutable report generations. Merge changed sources without rescanning unrelated HTML."""
from bisect import bisect_left, bisect_right
from collections import defaultdict
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from operator import itemgetter
from types import MappingProxyType
from typing import TypeVar
from uuid import uuid4

from app.db.catalog_changes import Watermark
from app.services.site_audit import SECTIONS, Audit, Key

Value = TypeVar("Value")


@dataclass(frozen=True, slots=True, eq=False)
class _Index(Mapping[Key, Value]):
    """Read-only snapshots for unordered indexes keyed by pairs of strings.

    About 450 titles per bucket for a catalogue of 100k articles in ten languages.
    Each update copies a short directory and the touched buckets once. There is
    no chain of older reports to retain or walk. Empty buckets share one proxy.
    """

    _parts: tuple[MappingProxyType[Key, Value], ...] = (MappingProxyType({}),) * 2048

    def __getitem__(self, key: Key) -> Value:
        return self._parts[hash(key) % len(self._parts)][key]

    def __iter__(self) -> Iterator[Key]:
        for part in self._parts:
            yield from part

    def __len__(self) -> int:
        return sum(map(len, self._parts))

    def replacing(
        self, removed: Iterable[Key], rows: Iterable[tuple[Key, Value]]
    ) -> "_Index[Value]":
        changed: dict[int, dict[Key, Value]] = {}

        def writable(key: Key) -> dict[Key, Value]:
            index = hash(key) % len(self._parts)
            if index not in changed:
                changed[index] = self._parts[index].copy()
            return changed[index]

        for key in removed:
            writable(key).pop(key, None)
        for key, value in rows:
            writable(key)[key] = value
        if not changed:
            return self
        parts = list(self._parts)
        for index, values in changed.items():
            parts[index] = MappingProxyType(values)
        return _Index(tuple(parts))


@dataclass
class Inputs:
    domain: str
    studio: bool
    schema: dict
    locales: list[tuple]
    signature: tuple


@dataclass
class Report:
    inputs: Inputs
    audit: Audit
    by_id: dict[str, Key]
    watermark: Watermark
    grouped: dict[str, list[dict]]
    flagged: dict[str | None, int]
    lookup: dict[str, str]
    by_source: dict[str, list[dict]]
    title_keys: _Index[tuple[Key, ...]]
    generation: str = field(default_factory=lambda: uuid4().hex)
    updated_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())

    def select(self, group, term, locale, published, page):
        start = (page - 1) * 40
        catalog = self.audit.catalog
        if not term and locale is None and not published:
            checked = len(self.by_id)
            counts = {k: len(v) for k, v in self.grouped.items()}
            issues = self.grouped[group] if group else self.audit.issues
            flagged = self.flagged[group]
            total = len(issues)
            hits = issues[start : start + 40]
        else:
            counts = dict.fromkeys(SECTIONS, 0)
            hits = []
            checked = flagged = total = 0
            # lookup is ordered by id. Keep only the requested slice per group.
            per_group = {name: [] for name in SECTIONS}
            for uid, haystack in self.lookup.items():
                if term and term not in haystack:
                    continue
                if published and catalog.entries[self.by_id[uid]]["status"] != "published":
                    continue
                checked += 1
                touched = False
                for issue in self.by_source.get(uid, ()):
                    if locale is not None and issue["locale"] != locale:
                        continue
                    name = issue["group"]
                    counts[name] += 1
                    if not group or group == name:
                        total += 1
                        touched = True
                        if counts[name] <= start + 40:
                            per_group[name].append(issue)
                flagged += touched
            for name, rows in per_group.items():
                if group and name != group:
                    continue
                if start < len(rows):
                    hits.extend(rows[start : start + 40 - len(hits)])
                start = max(0, start - counts[name])
                if len(hits) == 40:
                    break
        return {
            "checked": checked,
            "flagged": flagged,
            "counts": counts,
            "languages": sorted(catalog.languages),
            "total": total,
            "page": page,
            "limit": 40,
            "issues": [
                {**issue, "entry": catalog.entries[self.by_id[issue["id"]]]} for issue in hits
            ],
        }


def affected(previous: Report, ids: set[str], current: dict[Key, dict]) -> set[str]:
    """A change of address or visibility can break or repair other articles."""
    old = previous.audit
    keys = current.keys() | {previous.by_id[i] for i in ids if i in previous.by_id}
    dirty = ids.copy()
    for target in keys:
        if current.get(target, {}).get("status") == old.catalog.entries.get(target, {}).get(
            "status"
        ):
            continue
        for sources in (old.reverse, old.missing):
            for key in sources.get(target, ()):
                dirty.add(old.catalog.entries[key]["id"])
    return dirty


def merge_entries(previous: Report, dirty: set[str], changed: dict[Key, dict]) -> Mapping[Key, dict]:
    entries = previous.audit.catalog.entries
    assert isinstance(entries, _Index)
    removed = (previous.by_id[uid] for uid in dirty if uid in previous.by_id)
    return entries.replacing(removed, changed.items())


def replace_issues(old, sources, rows, flagged):
    """Splice sorted runs, preserving all prior-generation rows outside this batch."""
    updated = defaultdict(list)
    for row in rows:
        updated[row["id"]].append(row)
    result = []
    cursor = 0
    changed = False
    uid = itemgetter("id")
    for source in sources:
        first = bisect_left(old, source, lo=cursor, key=uid)
        end = bisect_right(old, source, lo=first, key=uid)
        replacement = updated.get(source, [])
        if end - first == len(replacement) and old[first:end] == replacement:
            continue
        changed = True
        result.extend(old[cursor:first])
        result.extend(replacement)
        flagged += bool(replacement) - (end > first)
        cursor = end
    if not changed:
        return old, flagged
    result.extend(old[cursor:])
    return result, flagged


def _owners(keys):
    if isinstance(keys, tuple):
        return keys
    return (next(iter(keys)),) if len(keys) == 1 else frozenset(keys)


def merge_titles(previous: Report, delta: Audit, removed: set[Key], title_keys: dict):
    old = previous.audit
    # An edit in one language leaves the other translated title groups intact.
    changed = set()
    touched = set()
    for key in removed | title_keys.keys():
        difference = set(previous.title_keys.get(key, ())) ^ set(title_keys.get(key, ()))
        if difference:
            changed.add(key)
            touched.update(difference)
    peers = set(title_keys)
    if not changed:
        # Status or body-only edits need the duplicate checks for the rescanned
        # sources, but cannot affect the counts shown on their peers.
        delta.titles = old.titles
        return previous.title_keys, peers

    inverse = previous.title_keys.replacing(
        changed, ((key, tuple(title_keys[key])) for key in changed if key in title_keys)
    )
    assert isinstance(old.titles, _Index)
    updates = {}
    # Process each title bucket once even when many members were edited.
    for token in touched:
        remaining = set(old.titles.get(token, ())) - removed
        remaining.update(delta.titles.get(token, ()))
        if remaining:
            updates[token] = _owners(remaining)
            peers.update(remaining)
    delta.titles = old.titles.replacing(touched, updates.items())
    return inverse, peers


def finish(
    source: Inputs,
    delta: Audit,
    watermark: Watermark,
    previous: Report | None,
    ids: set[str],
    scanned: dict[str, Key] | None = None,
) -> Report:
    scanned_titles = defaultdict(list)
    for title, keys in delta.titles.items():
        for key in keys:
            scanned_titles[key].append(title)
    if previous is not None:
        old = previous.audit
        removed = {previous.by_id[i] for i in ids if i in previous.by_id}
        # Only mutate containers belonging to the next generation. Readers may
        # still be paging through the last complete report in another thread.
        graph = old.graph.copy()
        reverse = old.reverse.copy()
        missing = old.missing.copy()
        title_keys, peers = merge_titles(previous, delta, removed, scanned_titles)
        missing_index = old.missing_by_source.copy()
        lost = {target for source_key in removed for target in missing_index.pop(source_key, ())}
        missing_index.update(delta.missing_by_source)
        delta.missing_by_source = missing_index
        for key in lost:
            remaining = missing[key] - removed
            if remaining:
                missing[key] = remaining
            else:
                del missing[key]
        for target, origins in delta.missing.items():
            missing[target] = missing.get(target, set()) | origins
        delta.missing = missing
        destinations = {target for key in removed for target in graph.pop(key, {})}
        for target in destinations | delta.reverse.keys():
            origins = [k for k in reverse.get(target, ()) if k not in removed]
            origins.extend(delta.reverse.get(target, ()))
            if origins:
                reverse[target] = origins
            else:
                reverse.pop(target, None)
        graph.update(delta.graph)
        delta.graph = graph
        delta.reverse = reverse
        replaced = ids.copy()
        for key in peers:
            uid = delta.catalog.entries[key]["id"]
            if uid not in ids:
                replaced.add(uid)
                delta.issues.extend(
                    issue
                    for issue in previous.by_source.get(uid, ())
                    if issue["code"] != "duplicate_title"
                )
        delta.duplicates({key: title_keys[key] for key in peers})
        sources = sorted(replaced)
    else:
        delta.duplicates()
        delta.titles = _Index().replacing(
            (), ((title, _owners(keys)) for title, keys in delta.titles.items())
        )
        title_keys = _Index().replacing(
            (), ((key, tuple(tokens)) for key, tokens in scanned_titles.items())
        )
    del scanned_titles
    if previous is None:
        by_id = scanned if scanned is not None else {
            row["id"]: k for k, row in delta.catalog.entries.items()
        }
        lookup = {uid: "" for uid in sorted(by_id)}
        changed = by_id.keys()
    else:
        by_id = previous.by_id.copy()
        lookup = previous.lookup.copy()
        updated = scanned if scanned is not None else {
            row["id"]: key for key, row in delta.catalog.entries.items() if row["id"] in ids
        }
        for uid in ids - updated.keys():
            by_id.pop(uid, None)
            lookup.pop(uid, None)
        if not updated.keys() <= by_id.keys():
            lookup = {uid: lookup.get(uid, "") for uid in sorted(lookup.keys() | updated.keys())}
        by_id.update(updated)
        changed = updated.keys()
    for uid in changed:
        row = delta.catalog.entries[by_id[uid]]
        lookup[uid] = (row["title"] + " " + row["slug"]).casefold()
    if not isinstance(delta.catalog.entries, _Index):
        delta.catalog.entries = _Index().replacing((), delta.catalog.entries.items())
    grouped = {name: [] for name in SECTIONS}
    updates = defaultdict(list)
    for issue in delta.issues:
        grouped[issue["group"]].append(issue)
    delta.issues = []
    flagged = {}
    for name, issues in grouped.items():
        issues.sort(key=lambda i: (i["id"], i["locale"], i["path"], i["code"]))
        for issue in issues:
            updates[issue["id"]].append(issue)
        if previous:
            grouped[name], flagged[name] = replace_issues(
                previous.grouped[name], sources, issues, previous.flagged[name]
            )
        else:
            flagged[name] = len({i["id"] for i in issues})

    if previous and all(grouped[name] is previous.grouped[name] for name in grouped):
        # A status-only change often leaves every issue identical. Keep the
        # immutable slices rather than copying millions of references.
        delta.issues = previous.audit.issues
        by_source = previous.by_source
    else:
        for rows in grouped.values():
            delta.issues.extend(rows)
        if previous:
            by_source = previous.by_source.copy()
            for uid in sources:
                by_source.pop(uid, None)
            by_source.update(updates)
        else:
            by_source = updates
    flagged[None] = len(by_source)
    return Report(source, delta, by_id, watermark, grouped, flagged, lookup, by_source, title_keys)
