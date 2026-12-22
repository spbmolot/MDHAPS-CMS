"""Immutable report generations. Merge changed sources without rescanning unrelated HTML."""
from bisect import bisect_left, bisect_right
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import UTC, datetime
from operator import itemgetter
from uuid import uuid4

from app.db.catalog_changes import Watermark
from app.services.site_audit import SECTIONS, Audit, Key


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
    title_keys: dict[Key, list[tuple[str, str]]]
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


def replace_issues(old, sources, rows, flagged):
    """Splice sorted runs, preserving all prior-generation rows outside this batch."""
    updated = defaultdict(list)
    for row in rows:
        updated[row["id"]].append(row)
    result = []
    cursor = 0
    uid = itemgetter("id")
    for source in sources:
        first = bisect_left(old, source, lo=cursor, key=uid)
        result.extend(old[cursor:first])
        cursor = bisect_right(old, source, lo=first, key=uid)
        if cursor != first:
            flagged -= 1
        if source in updated:
            result.extend(updated[source])
            flagged += 1
    result.extend(old[cursor:])
    return result, flagged


def finish(
    source: Inputs, delta: Audit, watermark: Watermark, previous: Report | None, ids: set[str]
) -> Report:
    title_keys = defaultdict(list)
    for title, keys in delta.titles.items():
        for key in keys:
            title_keys[key].append(title)
    if previous is not None:
        old = previous.audit
        removed = {previous.by_id[i] for i in ids if i in previous.by_id}
        # Only mutate containers belonging to the next generation. Readers may
        # still be paging through the last complete report in another thread.
        graph = old.graph.copy()
        reverse = old.reverse.copy()
        missing = old.missing.copy()
        titles = old.titles.copy()
        inverse = previous.title_keys.copy()
        touched = set(delta.titles)
        for key in removed:
            for token in inverse.pop(key, ()):
                touched.add(token)
                remaining = titles[token] - {key}
                if remaining:
                    titles[token] = remaining
                else:
                    del titles[token]
        inverse.update(title_keys)
        title_keys = inverse
        for token, keys in delta.titles.items():
            titles[token] = titles.get(token, set()) | keys
        delta.titles = titles
        for key, origins in old.missing.items():
            if not origins.isdisjoint(removed):
                remaining = origins - removed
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
        peers = {key for token in touched for key in titles.get(token, ())}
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
    if previous is None:
        by_id = {row["id"]: k for k, row in delta.catalog.entries.items()}
        lookup = {uid: "" for uid in sorted(by_id)}
        changed = by_id.keys()
    else:
        by_id = previous.by_id.copy()
        lookup = previous.lookup.copy()
        updated = {row["id"]: key for key, row in delta.catalog.entries.items() if row["id"] in ids}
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
    grouped = {name: [] for name in SECTIONS}
    by_source = previous.by_source.copy() if previous else defaultdict(list)
    if previous:
        for uid in sources:
            by_source.pop(uid, None)
    for issue in delta.issues:
        grouped[issue["group"]].append(issue)
    delta.issues = []
    flagged = {}
    for name, issues in grouped.items():
        issues.sort(key=lambda i: (i["id"], i["locale"], i["path"], i["code"]))
        for issue in issues:
            by_source[issue["id"]].append(issue)
        if previous:
            grouped[name], flagged[name] = replace_issues(
                previous.grouped[name], sources, issues, previous.flagged[name]
            )
        else:
            flagged[name] = len({i["id"] for i in issues})
        delta.issues.extend(grouped[name])
    flagged[None] = len(by_source)
    return Report(source, delta, by_id, watermark, grouped, flagged, lookup, by_source, title_keys)
