"""Regression tests for the isolated database upgrade drill."""

import json
import sys
from pathlib import Path

import pytest

import upgrade_path as runner
import upgrade_probe as probe


def release(version, digest="test"):
    return runner.Release(Path("unused"), version, digest, None)


BASE = release("1.3.1")
MIDDLE = release("1.4.0")
LAST = release("1.9.0")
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
        "target": {"cms": "2.0.0"},
        "database": {"revision": "028"},
        "status": "blocked",
        "warnings": [],
        "blockers": [{"code": "schema_upgrade_required", "text": "private"}],
        "unknowns": [],
    }
    monkeypatch.setattr(runner.Release, "python", lambda *args, **kw: json.dumps(raw))
    result = runner.preflight(CANDIDATE, {})
    assert result["blockers"] == ["schema_upgrade_required"]
    assert "private" not in str(result)
    with pytest.raises(RuntimeError, match="mismatch"):
        runner.preflight(LAST, {})


def test_checkpoints_require_new_report_file(tmp_path, monkeypatch):
    report = tmp_path / "already.json"
    report.write_text("previous")
    monkeypatch.setattr(sys, "argv", ["upgrade_path.py", "--latest-ref", "v1.3.1", "--report", str(report)])
    with pytest.raises(SystemExit):
        runner.main()
    assert report.read_text() == "previous"
