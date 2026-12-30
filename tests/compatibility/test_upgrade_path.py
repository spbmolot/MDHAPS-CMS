"""Regression tests for the isolated database upgrade drill."""

import json
import sys
from contextlib import nullcontext
from pathlib import Path

import pytest

import upgrade_path as runner
import upgrade_probe as probe


def release(version, digest="test"):
    return runner.Release(Path("unused"), version, digest, None)


BASE = release("1.3.1")
MIDDLE = release("1.4.0")
LAST = release("1.9.1")
CANDIDATE = release("2.0.0-rc.1")


def test_path_from_two_distinct_releases_and_optional_intermediate():
    assert runner.paths(BASE, [MIDDLE], LAST, CANDIDATE, True) == [
        [BASE, MIDDLE, LAST, CANDIDATE],
        [LAST, CANDIDATE],
        [BASE, CANDIDATE],
    ]


def test_baseline_only_ci_must_never_appear_twice():
    assert runner.paths(BASE, [], BASE, LAST, True) == [[BASE, LAST]]
    with pytest.raises(RuntimeError, match="identical"):
        runner.paths(BASE, [], release("1.3.1", "altered"), LAST)


@pytest.mark.parametrize(
    "via,last,target",
    [
        ([MIDDLE, MIDDLE], LAST, CANDIDATE),
        ([LAST], MIDDLE, CANDIDATE),
        ([], LAST, MIDDLE),
        ([], CANDIDATE, CANDIDATE),
        ([], LAST, LAST),
        ([], LAST, release("3.0.0")),
        ([], release("1.9.0-rc.1"), CANDIDATE),
        ([release("1.5.0-beta.1")], LAST, CANDIDATE),
        ([], LAST, release("2.0.0-beta.01")),
    ],
)
def test_paths_reject_duplicate_or_descending_versions(via, last, target):
    with pytest.raises(RuntimeError):
        runner.paths(BASE, via, last, target)


@pytest.mark.parametrize(
    "flag,source,expected",
    [
        ("postgresql", LAST, "Both engines"),
        ("both", BASE, "separate last 1.x"),
        ("both", LAST, "actual 2.x candidate"),
    ],
)
def test_require_2_rejects_partial_drill_before_starting_databases(
    monkeypatch, capsys, flag, source, expected
):
    releases = iter((BASE, source, LAST))
    monkeypatch.setattr(runner, "release", lambda *args: next(releases))
    monkeypatch.setattr(
        sys, "argv", ["upgrade_path.py", "--latest-1x", "unused", "--engine", flag, "--require-2"]
    )
    with pytest.raises(SystemExit) as stopped:
        runner.main()
    assert stopped.value.code == 2
    assert expected in capsys.readouterr().err


def test_production_environment_cannot_leak_into_the_drill(tmp_path, monkeypatch):
    for key in (
        "DATABASE_URL",
        "PGHOST",
        "PGPASSWORD",
        "REDIS_URL",
        "JWT_SECRET_KEY",
        "SECRET_KEY",
        "THEME_REVALIDATE_URL",
        "PLUGIN_HOST_URL",
        "MDHAPS_OFFSITE_DIR",
        "UPLOADS_DIR",
    ):
        monkeypatch.setenv(key, "external-setting")
    root = tmp_path / "mdhaps-upgrade-test" / "sqlite-0" / "source"
    root.parent.mkdir(parents=True)
    env = runner.database(root, {})
    assert "external-setting" not in env.values()
    assert env["DATABASE_URL"] == "sqlite+aiosqlite:///" + (root / "site.db").as_posix()
    monkeypatch.setenv("CONFIG_DIR", env["CONFIG_DIR"])
    probe.require_lab_database(env["DATABASE_URL"])
    with pytest.raises(FileExistsError):
        runner.database(root, {})


@pytest.mark.parametrize(
    "url",
    [
        "sqlite+aiosqlite:///site.db",
        "postgresql+asyncpg://postgres:password@127.0.0.1:5450/users",
        "postgresql+asyncpg://postgres:" + "a" * 48 + "@10.1.1.1:5432/upgrade_" + "f" * 20,
        "postgresql+asyncpg://postgres:" + "a" * 48 + "@127.0.0.1:5432/upgrade_" + "f" * 20 + "?host=remote",
    ],
)
def test_probe_refuses_non_lab_dsns(url, tmp_path, monkeypatch):
    root = tmp_path / "mdhaps-upgrade-case" / "postgresql-1" / "restored"
    root.mkdir(parents=True)
    monkeypatch.setenv("CONFIG_DIR", str(root / "config"))
    monkeypatch.setenv("PGDATABASE", "upgrade_" + "f" * 20)
    with pytest.raises(RuntimeError):
        probe.require_lab_database(url)


def test_diff_rejects_changed_ids_and_fields_without_dumping_values():
    with pytest.raises(RuntimeError, match="leads") as caught:
        runner.unchanged({"leads": {"abc": "sample"}}, {"leads": {"def": "private"}})
    assert "private" not in str(caught.value)


def test_preflight_keeps_only_diagnostic_codes(monkeypatch):
    raw = {
        "format": 1,
        "tool_version": CANDIDATE.version,
        "target": {"cms": CANDIDATE.version, "api": CANDIDATE.version},
        "database": {"revision": "028", "read_only": True},
        "status": "blocked",
        "warnings": [],
        "blockers": [{"code": "schema_upgrade_required", "text": "private"}],
        "unknowns": [],
    }
    monkeypatch.setattr(runner.Release, "python", lambda *args, **kw: json.dumps(raw))
    result = runner.preflight(CANDIDATE, {})
    assert result["blockers"] == ["schema_upgrade_required"]
    assert "private" not in str(result)
    assert result["target"] == CANDIDATE.version
    for container, key, value in [
        (raw, "tool_version", "2.0.0"),
        (raw["target"], "cms", "2.0.0"),
        (raw["target"], "api", "2.0.0"),
        (raw["database"], "read_only", False),
    ]:
        previous = container[key]
        container[key] = value
        with pytest.raises(RuntimeError, match="mismatch"):
            runner.preflight(CANDIDATE, {})
        container[key] = previous
    with pytest.raises(RuntimeError, match="mismatch"):
        runner.preflight(LAST, {})


def test_checkpoints_require_new_report_file(tmp_path, monkeypatch):
    report = tmp_path / "already.json"
    report.write_text("previous")
    monkeypatch.setattr(sys, "argv", ["upgrade_path.py", "--latest-ref", "v1.3.1", "--report", str(report)])
    with pytest.raises(SystemExit):
        runner.main()
    assert report.read_text() == "previous"


def test_published_source_never_treats_beta_or_current_as_the_previous_release():
    tags = ["v1.3.1", "v1.9.0-beta.1", "v1.9.0-rc.1", "v1.09.0", "v2.0.0"]
    assert runner.published_source("2.0.0-beta.1", tags) == "v1.3.1"
    tags.extend(["v1.9.1", "v1.10.0", "v1.9.0"])
    assert runner.published_source("2.0.0", tags) == "v1.10.0"
    assert runner.published_source("1.9.1", tags) == "v1.9.0"
    with pytest.raises(RuntimeError, match="trusted"):
        runner.published_source("2.0.0", ["v1.9.0"])


def test_require_2_rejects_earlier_1x_even_if_distinct(monkeypatch, capsys):
    releases = iter((BASE, release("1.9.0"), CANDIDATE))
    monkeypatch.setattr(runner, "release", lambda *args: next(releases))
    monkeypatch.setattr(sys, "argv", ["upgrade_path.py", "--latest-1x", "unused", "--require-2"])
    with pytest.raises(SystemExit) as stopped:
        runner.main()
    assert stopped.value.code == 2
    assert "at least 1.9.1" in capsys.readouterr().err


@pytest.mark.parametrize(
    "latest,strict,expected",
    [
        ("1.3.1", False, False),
        ("1.8.0", False, False),
        ("1.9.0", False, False),
        ("1.9.1", False, True),
        ("1.9.1", True, True),
    ],
)
def test_two_ready_requires_the_last_1x_and_all_routes(
    monkeypatch, tmp_path, latest, strict, expected
):
    # Exercise CLI orchestration with disposable substitutes. A real drill
    # performs the same ordered calls on both database engines.
    tag = "v" + latest
    candidate = release("2.0.0-beta.1")
    (tmp_path / "package.json").write_text(json.dumps({"version": candidate.version}))
    report = tmp_path / "drill.json"
    args = ["upgrade_path.py", "--candidate", str(tmp_path), "--report", str(report)]
    args += (
        ["--latest-ref", tag, "--require-2", "--parallel"]
        if strict
        else ["--latest-published", "--direct"]
    )
    monkeypatch.setattr(sys, "argv", args)
    monkeypatch.setattr(runner, "run", lambda *a, **kw: "v1.3.1\n" + tag)
    monkeypatch.setattr(
        runner,
        "release",
        lambda source, folder: candidate if source == tmp_path else release(source[1:]),
    )
    monkeypatch.setattr(runner, "database_cluster", lambda *a: nullcontext({}))
    monkeypatch.setattr(runner, "redis_server", lambda *a: nullcontext(None))

    def exercise(work, engine, pg, route, redis):
        return {
            "engine": engine,
            "route": [r.version for r in route],
            "preflight_after": {"status": "no_blockers_found", "blockers": [], "unknowns": []},
        }

    monkeypatch.setattr(runner, "exercise", exercise)
    runner.main()
    data = json.loads(report.read_text())
    assert data["two_ready"] is expected
    assert data["coverage"]["parallel_engines"] is strict
    assert data["candidate"] == candidate.version
    assert data["latest_1x"] == latest
    for name in ("postgresql", "sqlite"):
        routes = [r["route"] for r in data["runs"] if r["engine"] == name]
        assert ["1.3.1", candidate.version] in routes
        if latest == "1.3.1":
            assert len(routes) == 1
        else:
            assert len(routes) == 3
            assert ["1.3.1", latest, candidate.version] in routes
            assert [latest, candidate.version] in routes
