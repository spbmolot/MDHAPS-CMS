"""Checks that do not require Docker, fixtures, domain names or production credentials."""
import csv
import io

import pytest

from wordpress_baseline import write_pilots
from wordpress_lab import source
from wordpress_scale import verify_ledger


def report():
    return {
        "job": {"phase": "recheck", "status": "ready", "site": "https://private.invalid"},
        "by_kind": {
            "post": {"unchanged": 99, "conflict": 1},
            "page": {"missing": 2, "skipped": 1},
            "link": {"linked": 98, "not_found": 2},
            "image": {"unavailable": 1, "imported": 36},
        },
        "redirects": {"cycle": 1, "chain": 2, "linked": 199, "not_found": 4},
        "batches": [{"job_id": "private-identity", "created_at": "sensitive"}],
    }


def test_baseline_omits_private_fields_and_leaves_unknown_projects_blank():
    output = io.StringIO()
    write_pilots([None, report(), None], output)
    assert not any(name in output.getvalue() for name in ("private", "sensitive", "invalid"))
    rows = list(csv.DictReader(io.StringIO(output.getvalue())))
    assert len(rows) == 3
    assert rows[0]["posts"] == rows[2]["pages"] == ""
    assert rows[0]["phase"] == rows[2]["phase"] == "pending"
    assert rows[1] == {
        "pilot": "pilot-2",
        "phase": "recheck",
        "posts": "100",
        "pages": "3",
        "image_references": "37",
        "link_references": "100",
        "redirect_rows": "206",
        "batches": "1",
        "conflicts": "1",
        "skipped": "1",
        "missing_sources": "2",
        "unavailable_images": "1",
        "links_without_target": "2",
        "redirect_cycles": "1",
        "redirect_chains": "2",
        "redirects_without_target": "4",
    }


@pytest.mark.parametrize("value", [True, -1, "=1", 0.2, None, {}])
def test_invalid_counters_do_not_produce_partial_files(value):
    bad = report()
    bad["by_kind"]["post"]["conflict"] = value
    output = io.StringIO()
    with pytest.raises(ValueError):
        write_pilots([report(), bad, None], output)
    assert output.getvalue() == ""


def test_partial_job_is_not_an_inventory():
    bad = report()
    bad["job"]["status"] = "paused"
    with pytest.raises(ValueError):
        write_pilots([bad], io.StringIO())


@pytest.mark.parametrize("posts,pages", [(0, 12), (60, 8), (99989, 12), (60, 501)])
def test_invalid_fixture_sizes_do_not_start_containers(posts, pages):
    with pytest.raises(ValueError), source(posts, pages):
        pytest.fail("Unexpected live fixture")


def ledger():
    return [
        {
            "number": i + 1,
            "phase": phase,
            "collection": collection,
            "page": page,
            "first_id": first,
            "last_id": first + count - 1,
            "counts": {"recorded": count},
        }
        for i, (phase, (collection, page, first, count)) in enumerate(
            (phase, part)
            for phase in ("inventory", "apply", "recheck")
            for part in (("posts", 1, 9, 50), ("posts", 2, 59, 10), ("pages", 1, 69, 12))
        )
    ]


def test_ledger_checks_collection_boundaries_and_restarts():
    rows = ledger()
    verify_ledger(rows, 60, 12)
    for invalid in (rows[1:], rows[:-1], [*rows, rows[-1]], rows[::-1]):
        with pytest.raises(RuntimeError):
            verify_ledger(invalid, 60, 12)


@pytest.mark.parametrize(
    "change",
    [
        {"first_id": 58},
        {"page": 1},
        {"phase": "recheck"},
        {"collection": "pages"},
        {"counts": {"recorded": 9}},
    ],
)
def test_ledger_detects_a_damaged_checkpoint(change):
    rows = ledger()
    rows[4].update(change)
    with pytest.raises(RuntimeError, match="checkpoint 5"):
        verify_ledger(rows, 60, 12)
