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


def test_apply_targets_and_integrity_at_64_editors():
    report = complete()
    report["runs"][3]["metrics"]["list"]["p95_ms"] = 4200
    assert not evaluate(report)["ok"]
    bad = complete()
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


def mixed():
    from large_catalog import TEXT

    report = complete()
    docs = dict.fromkeys(TEXT, 80000)
    docs["en"] = 100000
    report["meta"].update(
        search=True,
        analytics=True,
        readers=[1, 10, 50],
        search_documents=docs,
        themes=["default", "studio"],
    )
    for row in report["runs"]:
        readers = [1, 10, 50][row["run"] - 1]
        count = 1600 if readers == 1 else readers * 220
        row.update(
            readers=readers,
            min_reads=count // readers,
            search_pending=0,
            search_verified=row["editors"],
            analytics={"views": count, "searches": 900},
        )
        for op, n in [
            ("read", count * 3 // 4),
            ("studio", count // 4),
            ("collect", count),
            ("search", 900),
        ]:
            row["metrics"][op] = dict(count=n, errors=0, p95_ms=200, peak=1)
    return report


@pytest.mark.parametrize(
    "field,bad",
    [
        ("analytics.views", 1),
        ("analytics.searches", 899),
        ("readers", 49),
        ("min_reads", 100),
        ("search_pending", 1),
        ("search_verified", 63),
        ("metrics.search.p95_ms", 1501),
        ("metrics.form.p95_ms", 1501),
        ("metrics.read.p95_ms", 1501),
        ("metrics.studio.p95_ms", 1501),
        ("metrics.search.errors", 1),
        ("metrics.collect.count", 20),
        ("metrics.form.count", 10),
    ],
)
def test_mixed_traffic_evidence(field, bad):
    report = mixed()
    assert evaluate(report)["ok"]
    row = report["runs"][-1]
    *parents, key = field.split(".")
    for part in parents:
        row = row[part]
    row[key] = bad
    assert not evaluate(report)["ok"]


def test_mixed_must_include_all_services_and_languages():
    report = mixed()
    report["meta"]["search"] = False
    assert not evaluate(report)["ok"]
    report = mixed()
    del report["meta"]["search_documents"]["ar"]
    assert not evaluate(report)["ok"]


def test_release_workflow_requires_mixed_services_launch_and_upgrade_checks():
    # Historical non-mixed measurements remain readable, but cannot pass CI.
    old = complete()
    old["meta"].update(target_2_forecast="no_blockers_found", launch_s=[1, 0.2])
    assert not evaluate(old, require_mixed=True)["ok"]
    report = mixed()
    meta = report["meta"]
    meta.update(target_2_forecast="no_blockers_found", launch_s=[5, 0.2])
    assert evaluate(report, require_mixed=True)["ok"]
    for samples in (None, [], [4], [4, False], [1, math.inf], [0, 0]):
        meta["launch_s"] = samples
        assert not evaluate(report, require_mixed=True)["ok"]
    meta["launch_s"] = [4, 0.1]
    for status in ("unknown", "blocked", None):
        meta["target_2_forecast"] = status
        assert not evaluate(report, require_mixed=True)["ok"]


@pytest.mark.parametrize("workers", [0, 1, 2])
def test_separate_theme_api_does_not_change_browser_api(tmp_path, monkeypatch, workers):
    import scale_mixed
    import scale_stack

    started = {}
    stopped = []
    for theme in ("default", "studio"):
        build = tmp_path / theme / ".next"
        build.mkdir(parents=True)
        (build / "BUILD_ID").write_text("fixture", encoding="utf8")

    def spawn(folder, name, command, cwd, env):
        started[name] = command, env
        return name

    async def ready(url, proc):
        assert url.startswith("http://127.0.0.1:")

    for module in (scale_stack, scale_mixed):
        monkeypatch.setattr(module, "start", spawn)
        monkeypatch.setattr(module, "stop", stopped.append)
        monkeypatch.setattr(module, "ready", ready)
        monkeypatch.setattr(module, "THEME", tmp_path / "default")
    env = {"REVALIDATE_SECRET": "fixture", "SYNC_EXTERNAL_WORKER": "true"}
    servers = scale_stack.Servers(tmp_path, env, render_workers=workers)
    with scale_mixed.studio(tmp_path, env, render_origin=servers.render_origin):
        with servers.running():
            api = scale_stack.API
            target = "http://127.0.0.1:65395" if workers else api
            for name in ("site", "studio"):
                assert started[name][1]["MDHAPS_API_URL"] == target + "/api"
                assert started[name][1]["NEXT_PUBLIC_API_URL"] == api
            if workers:
                cmd, config = started["render-api"]
                assert cmd[cmd.index("--workers") + 1] == str(workers)
                assert cmd[cmd.index("--host") + 1] == "127.0.0.1"
                assert config["SYNC_EXTERNAL_WORKER"] == "true"
                assert config["DB_POOL_SIZE"] == "8"
                assert "DB_POOL_SIZE" not in started["api"][1]
            else:
                assert "render-api" not in started
    assert sorted(stopped) == sorted(started)
