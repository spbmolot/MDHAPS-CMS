"""Immutable audit indexes. Run `python -m tests.test_audit_indexes` for a local comparison."""
from statistics import median
from time import perf_counter_ns

import pytest

from app.db.catalog_changes import Watermark
from app.services.audit_report import Inputs, _Index, finish, merge_entries
from app.services.site_audit import Audit, Catalog

LANGUAGES = ("en", "ru", "ar", "de", "fr", "es", "pt", "ja", "zh", "hi")


def _report(edited=False, previous=None):
    rows = {}
    for i in range(1 if previous else 128):
        uid = str(i)
        title = "updated" if edited and i == 0 else str(i // 2)
        rows["post", uid] = {"id": uid, "slug": uid, "title": title, "status": "published"}
    entries = merge_entries(previous, {"0"}, rows) if previous else rows
    audit = Audit(Catalog(False, "", set(LANGUAGES), entries, set(), set()))
    for key, row in rows.items():
        audit.add_title(("", row["title"]), key)
        for code in LANGUAGES:
            # Every article shares the same Russian title. This large group
            # must stay intact when only the source title changes.
            audit.add_title((code, "shared" if code == "ru" else row["id"]), key)
    return finish(
        Inputs("", False, {}, [], ()),
        audit,
        Watermark(2 if edited else 1),
        previous,
        {"0"} if previous else set(),
        {row["id"]: key for key, row in rows.items()},
    )


def _changed_parts(before, after):
    return sum(a is not b for a, b in zip(before._parts, after._parts, strict=True))


def test_one_language_edit_preserves_other_buckets_and_prior_readers():
    before = _report()
    original = before.select("metadata", "", None, False, 1)
    after = _report(True, before)
    full = _report(True)
    assert after.by_source == full.by_source
    assert after.audit.titles == full.audit.titles
    assert after.audit.catalog.entries == full.audit.catalog.entries
    assert after.select(None, "", "ru", False, 2) == full.select(None, "", "ru", False, 2)
    assert before.select("metadata", "", None, False, 1) == original
    assert before.audit.catalog.entries["post", "0"]["title"] == "0"
    assert after.audit.catalog.entries["post", "0"]["title"] == "updated"
    assert len(before.audit.titles["", "0"]) == 2
    assert len(after.audit.titles["", "0"]) == 1
    shared = before.audit.titles["ru", "shared"]
    assert isinstance(shared, frozenset) and len(shared) == 128
    assert after.audit.titles["ru", "shared"] is shared
    assert 1 <= _changed_parts(before.audit.titles, after.audit.titles) <= 2
    assert _changed_parts(before.title_keys, after.title_keys) == 1
    assert _changed_parts(before.audit.catalog.entries, after.audit.catalog.entries) == 1
    with pytest.raises(TypeError):
        before.audit.add_title(("en", "later"), ("post", "0"))


def test_removing_and_reusing_a_slug_keeps_old_snapshot():
    prior = _report()
    old = prior.audit.catalog.entries
    reused, renamed = ("post", "0"), ("post", "1")
    latest = merge_entries(prior, {"0", "1"}, {reused: dict(old[renamed], slug="0")})
    assert renamed not in latest and latest[reused]["id"] == "1"
    assert old[renamed]["id"] == "1" and old[reused]["id"] == "0"
    assert len(latest) == len(old) - 1


def test_colliding_keys_share_one_new_bucket_without_losing_other_owners():
    index = _Index()
    seen = {}
    for i in range(len(index._parts) + 1):
        key = ("en", str(i))
        bucket = hash(key) % len(index._parts)
        if bucket in seen:
            other = seen[bucket]
            break
        seen[bucket] = key
    initial = index.replacing((), [(key, 1), (other, 2)])
    newer = initial.replacing([key], [(other, 3), (key, 4)])
    latest = newer.replacing([other], [])
    assert _changed_parts(initial, newer) == 1
    assert dict(initial) == {key: 1, other: 2}
    assert dict(newer) == {key: 4, other: 3}
    assert dict(latest) == {key: 4}


def _compare_title_updates():
    """Time only copying, editing and releasing the title map. No service or SQL."""
    titles = {}
    for n in range(100_000):
        owner = (("post", str(n)),)
        for j, code in enumerate(("", *LANGUAGES)):
            if j <= 1 or (n + 3 * (j - 1)) % 5:
                titles[code, str(n)] = owner
    assert len(titles) == 920_000
    index = _Index().replacing((), titles.items())
    removed = [("", str(n)) for n in range(16)]
    updates = {("", "new-" + token[1]): titles[token] for token in removed}

    def flat():
        result = titles.copy()
        for token in removed:
            del result[token]
        result.update(updates)
        return result

    def partitioned():
        return index.replacing(removed, updates.items())

    timings = {flat: [], partitioned: []}
    for build in timings:
        result = build()
        assert len(result) == len(titles)
        assert all(token not in result for token in removed)
        assert all(result[token] == owners for token, owners in updates.items())
        del result
    for i in range(22):
        for build in (flat, partitioned) if i % 2 else (partitioned, flat):
            start = perf_counter_ns()
            result = build()
            del result
            if i >= 2:
                timings[build].append((perf_counter_ns() - start) / 1e6)
    for build, samples in timings.items():
        print(f"{build.__name__}: median={median(samples):.3f}ms p95={sorted(samples)[18]:.3f}ms")


if __name__ == "__main__":
    _compare_title_updates()
