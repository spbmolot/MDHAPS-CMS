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
        saves = row["editors"] * 200
        row["min_saves"] = 200
        for op in ("list", "open", "save"):
            row["metrics"][op]["count"] = saves
        for op in ("publish", "unpublish"):
            row["metrics"][op]["count"] = saves // 4
        row["integrity"]["confirmed_changes"] = saves + 2 * (saves // 4)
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


def test_strict_mixed_requires_sustained_saves_from_every_editor():
    report = mixed()
    assert evaluate(report)["ok"]
    report["runs"][-1]["min_saves"] = 199
    assert evaluate(report)["failures"] == ["64/3 insufficient mixed traffic"]
    assert evaluate(report, strict=False)["ok"]


@pytest.mark.parametrize("studio", [1, 10850])
def test_balanced_total_cannot_hide_a_missing_theme_workload(studio):
    report = mixed()
    metrics = report["runs"][-1]["metrics"]
    metrics["studio"]["count"] = studio
    metrics["read"]["count"] = 11000 - studio
    assert evaluate(report)["failures"] == ["64/3 theme traffic mix"]


def test_partial_reader_cycle_and_failed_page_are_counted_as_attempts():
    report = mixed()
    row = report["runs"][0]
    # The first three reads in a four-page cycle go to the default theme.
    row["metrics"]["read"].update(count=1203, errors=1)
    row["metrics"]["collect"]["count"] = row["analytics"]["views"] = 1602
    row["min_reads"] = 1602
    assert evaluate(report)["ok"]
    row["metrics"]["read"]["count"] += 1
    row["metrics"]["collect"]["count"] = row["analytics"]["views"] = 1603
    assert evaluate(report)["failures"] == ["32/1 theme traffic mix"]


@pytest.mark.parametrize("version,verified", [(12, 0), (123, 1)])
def test_seo_verification_requires_exact_final_link(monkeypatch, version, verified):
    import asyncio

    import scale_scenario as scenario

    phase = scenario.Phase(None, None, None, [None], 2000, 120, 1)
    key = scenario.uid(scenario.draft(0))

    async def request(client, path, **kwargs):
        if path == scenario.AUDIT + "/status":
            return {"audit_status": {"state": "ready", "mode": "incremental"}}
        if path == scenario.AUDIT:
            return {"issues": [{"id": key, "detail": scenario.marker(0, version)}]}
        assert path == "/api/content/post/" + scenario.draft(0)
        body = f'<a href="{scenario.marker(0, 123)}">scale</a>'
        return {"id": key, "status": "draft", "fields": {"body": body}}

    monkeypatch.setattr(scenario, "request", request)
    assert asyncio.run(phase.check_seo())["verified"] == verified


def test_unacknowledged_view_and_clickhouse_mismatch_are_separate_failures():
    report = mixed()
    row = report["runs"][-1]
    row["metrics"]["collect"]["errors"] = 1
    row["analytics"]["views"] -= 1
    result = evaluate(report)
    assert not result["ok"]
    assert result["failures"] == ["64/3 view delivery"]
    sample = result["trials"][-1]
    assert sample["page_reads"] == sample["collect_attempts"] == 11000
    assert sample["collect_confirmed"] == sample["views_recorded"] == 10999

    row["analytics"]["views"] -= 1
    assert evaluate(report)["failures"] == [
        "64/3 view delivery",
        "64/3 analytics reconciliation",
    ]
    row["metrics"]["collect"]["errors"] = 0
    assert evaluate(report)["failures"] == ["64/3 analytics reconciliation"]


def test_safe_fault_sample_and_slowest_time():
    import asyncio
    import httpx
    from scale_scenario import Timings

    timings = Timings()

    async def fail():
        raise httpx.ReadError("private request URL")

    async def exercise():
        for _ in range(15):
            await timings.timed("collect", fail)

    asyncio.run(exercise())
    row = timings.results()["collect"]
    assert row["count"] == row["errors"] == 15
    assert row["reasons"] == {"ReadError": 15}
    assert row["slowest_finished"] and len(row["error_samples"]) == 12
    assert "private" not in str(row)


def test_scale_lab_port_range():
    from scale_stack import lab_ports

    assert lab_ports("65389") == tuple(range(65389, 65396))
    assert lab_ports("41420") == tuple(range(41420, 41427))
    assert lab_ports("65529")[-1] == 65535
    for value in ("-1", "0", "1023", "65530", "1000.5", "remote:3000", " 4000"):
        with pytest.raises(ValueError):
            lab_ports(value)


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
    report["meta"].update(target_2_forecast="no_blockers_found", launch_s=[5, 0.2])
    assert evaluate(report)["ok"]
    assert not evaluate(report, require_mixed=True)["ok"]
    report = modern_report()
    meta = report["meta"]
    for samples in (None, [], [4], [4, False], [1, math.inf], [0, 0]):
        meta["launch_s"] = samples
        assert not evaluate(report, require_mixed=True)["ok"]
    meta["launch_s"] = [4, 0.1]
    for status in ("unknown", "blocked", None):
        meta["target_2_forecast"] = status
        assert not evaluate(report, require_mixed=True)["ok"]


@pytest.mark.parametrize("windows", [False, True])
@pytest.mark.parametrize("workers", [0, 1, 2])
def test_separate_theme_api_does_not_change_browser_api(
    tmp_path, monkeypatch, workers, windows
):
    import scale_mixed
    import scale_stack

    monkeypatch.setattr(scale_stack, "WINDOWS", windows)
    monkeypatch.setattr(scale_stack, "RENDER_PORT", 41426)
    checked = {}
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
        checked[proc] = url

    for module in (scale_stack, scale_mixed):
        monkeypatch.setattr(module, "start", spawn)
        monkeypatch.setattr(module, "stop", stopped.append)
        monkeypatch.setattr(module, "ready", ready)
    monkeypatch.setattr(scale_stack, "THEME", tmp_path / "default")
    env = {"REVALIDATE_SECRET": "fixture", "SYNC_EXTERNAL_WORKER": "true"}
    servers = scale_stack.Servers(tmp_path, env, render_workers=workers)
    with scale_mixed.studio(tmp_path, env, render_origin=servers.studio_render_origin):
        with servers.running():
            api = scale_stack.API
            split = windows and workers == 2
            targets = {
                "site": scale_stack.origin(41426) if workers else api,
                "studio": servers.render_origin
                if not split
                else scale_stack.origin(41427),
            }
            for name, target in targets.items():
                assert started[name][1]["MDHAPS_API_URL"] == target + "/api"
                assert started[name][1]["NEXT_PUBLIC_API_URL"] == api
            planned = {}
            if workers:
                planned["render-api"] = ("site", 1 if split else workers)
            if split:
                planned["studio-render-api"] = ("studio", 1)
            assert servers.render_apis == list(planned)
            assert set(started) == {"api", "worker", "studio", "site", *planned}
            assert "DB_POOL_SIZE" not in started["api"][1]
            for name, (theme, count) in planned.items():
                cmd, config = started[name]
                port = int(cmd[cmd.index("--port") + 1])
                assert scale_stack.origin(port) == targets[theme]
                assert checked[name] == targets[theme] + "/api/health"
                assert cmd[cmd.index("--workers") + 1] == str(count)
                assert cmd[cmd.index("--host") + 1] == "127.0.0.1"
                assert config["SYNC_EXTERNAL_WORKER"] == "true"
                assert config["DB_POOL_SIZE"] == "8"
                assert config["DB_POOL_MAX_OVERFLOW"] == "2"
    assert sorted(stopped) == sorted(started)


def test_render_port_bound_is_specific_to_windows_split(monkeypatch):
    import scale_stack

    monkeypatch.setattr(scale_stack, "WINDOWS", True)
    monkeypatch.setattr(scale_stack, "RENDER_PORT", 65534)
    assert scale_stack.render_listeners(2) == ((65534, 1), (65535, 1))
    monkeypatch.setattr(scale_stack, "RENDER_PORT", 65535)
    assert scale_stack.render_listeners(0) == ()
    assert scale_stack.render_listeners(1) == ((65535, 1),)
    with pytest.raises(ValueError, match="65528"):
        scale_stack.render_listeners(2)
    with pytest.raises(ValueError):
        scale_stack.render_listeners(3)
    monkeypatch.setattr(scale_stack, "WINDOWS", False)
    assert scale_stack.render_listeners(2) == ((65535, 2),)


def test_studio_listener_conflict_stops_before_creating_a_lab(monkeypatch, tmp_path):
    from types import SimpleNamespace
    from contextlib import nullcontext

    import scale_stack

    for name in ("default", "studio"):
        folder = tmp_path / name / ".next"
        folder.mkdir(parents=True)
        (folder / "BUILD_ID").write_text("fixture", encoding="utf8")
    checked = []

    def bind(address):
        checked.append(address)
        if len(checked) == 8 and address[1] == 41427:
            raise OSError("Studio API port busy")

    def no_setup(*args, **kwargs):
        pytest.fail("Should check all ports before allocating the lab")

    monkeypatch.setattr(scale_stack, "WINDOWS", True)
    monkeypatch.setattr(scale_stack, "THEME", tmp_path / "default")
    monkeypatch.setattr(scale_stack, "API_DIR", tmp_path / "api")
    monkeypatch.setattr(scale_stack, "RENDER_PORT", 41426)
    monkeypatch.setattr(scale_stack, "TemporaryDirectory", no_setup)
    monkeypatch.setattr(
        scale_stack,
        "socket",
        SimpleNamespace(socket=lambda: nullcontext(SimpleNamespace(bind=bind))),
    )
    with pytest.raises(OSError, match="Studio API port busy"):
        with scale_stack.stack(2000, mixed=True, render_workers=2):
            pytest.fail("Should not have started")
    assert checked[-2:] == [("127.0.0.1", 41426), ("127.0.0.1", 41427)]


def test_second_render_listener_failure_releases_every_process(monkeypatch, tmp_path):
    import scale_stack

    started, stopped = [], []

    def spawn(folder, name, command, cwd, env):
        started.append(name)
        return name

    async def ready(url, proc):
        if proc == "studio-render-api":
            raise RuntimeError("second listener unavailable")

    monkeypatch.setattr(scale_stack, "WINDOWS", True)
    monkeypatch.setattr(scale_stack, "RENDER_PORT", 41426)
    monkeypatch.setattr(scale_stack, "start", spawn)
    monkeypatch.setattr(scale_stack, "stop", stopped.append)
    monkeypatch.setattr(scale_stack, "ready", ready)
    service = scale_stack.Servers(
        tmp_path, {"REVALIDATE_SECRET": "fixture"}, render_workers=2
    )
    with pytest.raises(RuntimeError, match="second listener unavailable"):
        with service.running():
            pytest.fail("Must check both listeners before yielding")
    assert started[-2:] == ["render-api", "studio-render-api"]
    assert stopped == started[::-1]


def modern_report():
    from large_catalog import TEXT

    report = mixed()
    report["meta"].update(
        view_ids=True,
        public_read_locales=list(TEXT),
        target_2_forecast="no_blockers_found",
        launch_s=[5, 0.2],
    )
    for row in report["runs"]:
        views = row["analytics"]["views"]
        row["outage"].update(search_backlog=8, search_recovered_s=2.5)
        row["seo"].update(
            mode_polls={"incremental": row["metrics"]["seo"]["count"]},
            final_mode="incremental",
        )
        row["view_ids"] = dict(
            confirmed=views, matched=views, missing=0, unconfirmed=0, duplicates=0
        )
    assert evaluate(report, require_mixed=True)["ok"]
    return report


@pytest.mark.parametrize(
    "key", ["confirmed", "matched", "missing", "unconfirmed", "duplicates"]
)
def test_report_rejects_unreconciled_view_ids(key):
    report = modern_report()
    report["runs"][4]["view_ids"][key] += 1
    assert "64/2 view identity reconciliation" in evaluate(report)["failures"]


def test_report_rejects_missing_identity_proof_and_partial_language_checkpoint():
    report = modern_report()
    del report["runs"][2]["view_ids"]
    assert not evaluate(report)["ok"]
    report = modern_report()
    for codes in ([], ["en"] * 10, report["meta"]["public_read_locales"][1:]):
        report["meta"]["public_read_locales"] = codes
        assert "public language verification" in evaluate(report)["failures"]


def test_release_cannot_skip_view_proof_by_omitting_all_markers():
    report = modern_report()
    del report["meta"]["view_ids"]
    for row in report["runs"]:
        del row["view_ids"]
    result = evaluate(report, require_mixed=True)
    assert "32/1 view identity reconciliation" in result["failures"]
    del report["meta"]["public_read_locales"]
    result = evaluate(report, require_mixed=True)
    assert "public language verification" in result["failures"]
    assert "32/1 view identity reconciliation" in result["failures"]
    assert evaluate(report)["ok"]


@pytest.mark.parametrize(
    "counts",
    [
        {"list": 1},
        {"list": 1, "open": 1},
        {"publish": 1, "unpublish": 1},
        {"publish": 12800, "unpublish": 12800},
        {"unpublish": 1},
        {"unpublish": 12800},
    ],
)
def test_matching_acknowledgements_cannot_replace_editor_cycles(counts):
    report = modern_report()
    row = report["runs"][-1]
    ops = row["metrics"]
    for key, count in counts.items():
        ops[key]["count"] = count
    row["integrity"]["confirmed_changes"] = sum(
        ops[key]["count"] for key in ("save", "publish", "unpublish")
    )
    assert evaluate(report, require_mixed=True)["failures"] == ["64/3 editor workload"]


def test_editor_cycles_allow_partial_turns_and_failed_operations():
    report = modern_report()
    ops = report["runs"][0]["metrics"]
    # One failed open, one failed preliminary unpublish and one failed save.
    # Successful saves and the number of acknowledged changes stay the same.
    ops["list"]["count"] += 3
    for key, extra in (("open", 3), ("save", 1), ("unpublish", 1)):
        ops[key]["count"] += extra
        ops[key]["errors"] = 1
    assert evaluate(report, require_mixed=True)["ok"]


def test_queue_and_seo_counters_must_be_coherent():
    report = modern_report()
    row = report["runs"][0]
    row["queue"]["end"]["pending"] = False
    assert evaluate(report, require_mixed=True)["failures"] == ["32/1 worker recovery"]
    row["queue"]["end"]["pending"] = 0
    for count in (math.nan, row["metrics"]["seo"]["count"] + 1):
        row["seo"]["generations"] = count
        assert evaluate(report, require_mixed=True)["failures"] == [
            "32/1 incremental SEO"
        ]


@pytest.mark.parametrize(
    "missing,invalid",
    [
        ("search_backlog", False),
        ("search_backlog", 0),
        ("search_recovered_s", math.inf),
        ("search_recovered_s", 0),
    ],
)
def test_release_requires_the_search_backlog_to_drain(missing, invalid):
    report = modern_report()
    outage = report["runs"][0]["outage"]
    outage.pop(missing)
    for updates in ({}, {missing: invalid}):
        outage.update(updates)
        assert evaluate(report, require_mixed=True)["failures"] == [
            "32/1 search recovery"
        ]


def test_release_requires_consistent_incremental_audit_samples():
    report = modern_report()
    row = report["runs"][0]
    count = row["metrics"]["seo"]["count"]
    seo = row["seo"]
    seo["mode_polls"] = {"full": 1, "incremental": count - 1}
    assert evaluate(report, require_mixed=True)["ok"]
    for field, invalid in (
        ("mode_polls", {}),
        ("mode_polls", {"full": count}),
        ("mode_polls", {"incremental": count + 1}),
        ("mode_polls", {"full": True, "incremental": count - 1}),
        ("mode_polls", {"unknown": 1, "incremental": count - 1}),
        ("final_mode", "full"),
        ("final_mode", None),
    ):
        original = seo[field]
        seo[field] = invalid
        assert evaluate(report, require_mixed=True)["failures"] == ["32/1 SEO mode"]
        seo[field] = original


def test_release_check_needs_both_sidecars(monkeypatch, tmp_path, capsys):
    import json
    import sys

    import scale_gate
    from scale_read import articles
    from scale_run import write

    report = modern_report()
    path = tmp_path / "full.json"
    path.write_text(json.dumps(report))
    monkeypatch.setattr(sys, "argv", ["scale_gate", "--require-mixed", str(path)])
    assert scale_gate.main() == 1
    preflight = tmp_path / "preflight-2.0.0.json"
    forecast = dict(
        forecast=True,
        target={"cms": "2.0.0", "api": "2.0.0"},
        status="no_blockers_found",
        blockers=[],
        unknowns=[],
        database={"dialect": "postgresql"},
        content=100001,
        translations=820000,
    )
    preflight.write_text(json.dumps(forecast))
    assert scale_gate.main() == 1
    samples = tmp_path / "public-read.json"
    rows = [
        dict(
            locale=code,
            slug=slug,
            timings_ms=dict(html=151, post=7, translation=10, navigation=5),
        )
        for code, slug, _ in articles()
    ]
    samples.write_text(json.dumps(rows[:-1]))
    assert scale_gate.main() == 1
    samples.write_text(json.dumps(rows))
    assert scale_gate.main() == 1  # Unbound files are not sufficient.

    def bind(before, public):
        report["meta"]["evidence_sha256"] = {
            preflight.name: write(preflight, before),
            samples.name: write(samples, public),
        }
        write(path, report)

    bind(forecast, rows)
    assert scale_gate.main() == 0
    # A valid but different sample or forecast must not be accepted.
    write(
        samples,
        [dict(rows[0], timings_ms=dict(rows[0]["timings_ms"], html=180)), *rows[1:]],
    )
    assert scale_gate.main() == 1
    write(samples, rows)
    write(preflight, dict(forecast, elapsed=24))
    assert scale_gate.main() == 1
    for bad in (
        {"status": "no_blockers_found"},
        dict(forecast, forecast=False),
        dict(forecast, target={"cms": "2.0.0", "api": "1.9.0"}),
        dict(forecast, status="blocked"),
        dict(forecast, blockers=[{"code": "schema_drift"}]),
        dict(forecast, unknowns=[{"code": "unknown"}]),
        dict(forecast, content=100000),
        dict(forecast, translations=819999),
    ):
        bind(bad, rows)
        assert scale_gate.main() == 1
    preflight.write_text(json.dumps(forecast))
    for first in (
        {"locale": rows[0]["locale"]},
        dict(rows[0], locale=rows[1]["locale"]),
        dict(rows[0], slug=rows[1]["slug"]),
        dict(rows[0], timings_ms={"html": 25}),
        *(
            dict(rows[0], timings_ms=dict(rows[0]["timings_ms"], post=value))
            for value in (True, 0, -2, math.nan, math.inf, None)
        ),
    ):
        bind(forecast, [first, *rows[1:]])
        assert scale_gate.main() == 1
    capsys.readouterr()


def test_studio_is_checked_before_building_a_large_lab(tmp_path, monkeypatch):
    import scale_stack

    monkeypatch.setattr(scale_stack, "THEME", tmp_path / "default")
    with pytest.raises(ValueError, match="Studio"):
        with scale_stack.stack(100000, mixed=True):
            pytest.fail("missing Studio was accepted")
    studio = tmp_path / "studio"
    (studio / ".next").mkdir(parents=True)
    (studio / ".next" / "BUILD_ID").write_text("build")
    (studio / ".env").touch()
    with pytest.raises(ValueError, match="Studio"):
        with scale_stack.stack(100000, mixed=True):
            pytest.fail("Studio with a local environment was accepted")


@pytest.mark.parametrize(
    "system, workers, listeners",
    [
        ("Windows-Server", 0, []),
        ("Windows-Server", 1, [1]),
        ("Windows-Server", 2, [1, 1]),
        ("Linux-x86_64", 2, [2]),
    ],
)
def test_report_checks_measured_listener_plan(system, workers, listeners):
    report = modern_report()
    meta = report["meta"]
    meta.update(
        system=system,
        render_workers=workers,
        render_listener_workers=listeners,
        editor_processes=2,
        api_processes=3 + workers,
    )
    assert evaluate(report, require_mixed=True)["ok"]
    meta["api_processes"] += 1
    assert "render API layout" in evaluate(report, require_mixed=True)["failures"]
    meta["api_processes"] -= 1
    for bad in (
        None,
        [True] * workers if workers else [False],
        [1, 1] if listeners == [2] else [2],
    ):
        meta["render_listener_workers"] = bad
        assert "render API layout" in evaluate(report, require_mixed=True)["failures"]
