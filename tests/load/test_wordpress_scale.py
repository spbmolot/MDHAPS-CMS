"""Checks that do not require Docker, fixtures, domain names or production credentials."""
import csv
import io

import pytest

from wordpress_baseline import write_pilots
from wordpress_lab import source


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


@pytest.mark.parametrize("posts,pages", [(0, 12), (60, 8), (10001, 12), (60, 501)])
def test_invalid_fixture_sizes_do_not_start_containers(posts, pages):
    with pytest.raises(ValueError), source(posts, pages):
        pytest.fail("Unexpected live fixture")
