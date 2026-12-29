import copy
import math

import pytest

from scale_gate import OPS, evaluate
from scale_scenario import percentile


def trial(n, repeat):
    return dict(
        editors=n,
        run=repeat,
        seconds=1800,
        elapsed_s=1800.03,
        active_editors=n,
        min_saves=10,
        metrics={
            op: dict(count=1000, errors=0, p95_ms=250, peak=n if op == "list" else 1)
            for op in OPS
        },
        queue=dict(peak=15, oldest_s=30, drained=True, end={"pending": 0}),
        seo=dict(verified=n, final_state="ready", generations=30),
        integrity=dict(
            confirmed_changes=3000,
            lost_changes=0,
            latest_mismatches=0,
            confirmed_forms=1000,
            lost_forms=0,
            extra_forms=0,
        ),
        outage=dict(backlog=14, stopped_at_s=900, restart_at_s=930, recovered_s=4),
    )


def complete():
    return dict(
        profile="full",
        meta=dict(posts=100000, translations=820000, languages=10),
        runs=[trial(n, i) for n in (32, 64) for i in (1, 2, 3)],
    )


def test_gate_diagnostic_cannot_replace_release_measurement():
    report = complete()
    assert evaluate(report)["ok"]
    report["runs"][0]["metrics"]["other"] = dict(count=100000, errors=0, p95_ms=1)
    assert not evaluate(report)["ok"]
    report = complete()
    report["profile"] = "quick"
    assert not evaluate(report)["ok"]
    report = complete()
    report["runs"].pop()
    assert not evaluate(report)["ok"]
    assert not evaluate({})["ok"]
    assert not evaluate({"runs": []}, strict=False)["ok"]


@pytest.mark.parametrize(
    "key,bad",
    [
        ("seconds", 1799),
        ("elapsed_s", 40),
        ("active_editors", 31),
        ("min_saves", 0),
        ("min_saves", 200),
        ("metrics.list.peak", 31),
        ("elapsed_s", math.inf),
        ("metrics.open.errors", 0.2),
        ("metrics.publish.p95_ms", True),
        ("queue.drained", "false"),
        ("outage.backlog", -1),
        ("outage.recovered_s", -2),
        ("outage.stopped_at_s", -1),
        ("outage.restart_at_s", 1900),
        ("integrity.lost_changes", 1),
        ("integrity.lost_forms", 1),
        ("integrity.extra_forms", 1),
        ("integrity.confirmed_forms", 0),
        ("integrity.latest_mismatches", 1),
        ("outage.recovered_s", None),
        ("outage.backlog", 0),
        ("outage.restart_at_s", 910),
        ("queue.end.pending", 1),
        ("seo.verified", 31),
        ("seo.generations", 1),
        ("metrics.list.p95_ms", 1000.01),
        ("metrics.save.p95_ms", 1501),
        ("metrics.publish.p95_ms", 3001),
        ("metrics.form.p95_ms", math.nan),
        ("metrics.read.errors", 8),
        ("metrics.seo.count", 0),
    ],
)
def test_gate_rejects_an_individual_failed_trial(key, bad):
    report = complete()
    row = report["runs"][2]
    *parents, field = key.split(".")
    for part in parents:
        row = row[part]
    row[field] = bad
    assert not evaluate(report)["ok"]


def test_report_stress_separately_without_relaxing_integrity():
    report = complete()
    report["runs"][3]["metrics"]["list"]["p95_ms"] = 4200
    assert evaluate(report)["ok"]
    bad = copy.deepcopy(report)
    bad["runs"][3]["integrity"]["lost_forms"] = 1
    assert not evaluate(bad)["ok"]
    assert percentile(range(1, 101), 95) == 95
    assert percentile([], 95) is None


def test_public_samples_have_live_translations_and_new_urls():
    from large_catalog import TEXT, fields
    from scale_read import articles
    import json

    samples = list(articles())
    assert [row[0] for row in samples] == list(TEXT)
    for j, (code, slug, title) in enumerate(samples):
        i = int(slug.split("-")[1])
        assert 1 < i < 100000 and i % 10 > 1
        assert (i + 3 * j) % 5 and (i + j) % 13
        assert json.loads(fields(i, code))["title"] == title
