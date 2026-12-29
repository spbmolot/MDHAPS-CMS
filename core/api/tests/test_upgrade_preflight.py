"""The diagnostic command must be safe on a copy even before migrations run."""

import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest
from sqlalchemy import func, insert, inspect, select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import create_async_engine

from app.config import get_settings
from app.core.datetimes import utc_now
from app.db.core_models import Content, User
from app.db.models import (
    ContentTranslation,
    ContentType,
    EditorialRevision,
    Form,
    FormDelivery,
    Lead,
    Locale,
    Plugin,
    Section,
    Webhook,
)
from scripts.upgrade_preflight import (
    DiagnosticFailure,
    DiagnosticSettings,
    examine,
    main,
    read_only,
)

API = Path(__file__).resolve().parents[1]
TARGET = {"cms": "2.0.0", "api": "2.0.0", "sdk": "1.0.0", "pluginApi": "1.2.0"}
PRIVATE = "DO-NOT-REPORT-THIS-VALUE"


def write_json(file, data):
    file.parent.mkdir(exist_ok=True, parents=True)
    file.write_text(json.dumps(data), encoding="utf8")


def codes(report, group="blockers"):
    return {item["code"] for item in report[group]}


@pytest.fixture
async def site(api, tmp_path, monkeypatch):
    url = get_settings().database_url
    engine = create_async_engine(url)
    monkeypatch.delenv("PLUGINS_DIR", raising=False)
    monkeypatch.setenv("THEMES_DIR", str(tmp_path / "themes"))
    monkeypatch.setenv("CONFIG_DIR", str(tmp_path / "config"))
    write_json(
        tmp_path / "themes/default/theme.json",
        {"version": "1.0.0", "pageBlocks": ["quote", "container"], "requires": {"cms": "^2.0.0"}},
    )
    async with engine.begin() as conn:
        exists = await conn.run_sync(lambda c: inspect(c).has_table("alembic_version"))
        if not exists:
            await conn.execute(
                text("CREATE TABLE alembic_version (version_num VARCHAR(32) PRIMARY KEY)")
            )
            await conn.execute(text("INSERT INTO alembic_version VALUES ('031')"))
    try:
        yield DiagnosticSettings(_env_file=None, database_url=url), engine
    finally:
        if not exists:
            async with engine.begin() as conn:
                await conn.execute(text("DROP TABLE alembic_version"))
        await engine.dispose()


async def test_snapshot_rejects_writes_and_does_not_initialize_defaults(site, tmp_path):
    cfg, engine = site
    before = {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    async with read_only(cfg.database_url) as conn:
        with pytest.raises(DBAPIError):
            await conn.execute(text("INSERT INTO alembic_version VALUES ('000')"))
    result = await examine(cfg, TARGET)
    assert result["status"] == "no_blockers_found"
    assert result["forecast"] is True
    assert result["database"]["read_only"] is True
    assert result["database"]["revision"] == "031"
    assert result["database"]["missing"] == []
    assert result == await examine(cfg, TARGET)
    async with engine.connect() as conn:
        assert await conn.scalar(select(func.count()).select_from(ContentType)) == 0
        assert await conn.scalar(text("SELECT COUNT(*) FROM alembic_version")) == 1
    assert {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()} == before


async def test_forecast_preserves_build_id_and_rejects_1x_only_manifest(site, tmp_path):
    cfg, _ = site
    target = dict(TARGET, cms="2.0.0-beta.1", api="2.0.0-beta.1")
    report = await examine(cfg, target)
    assert report["status"] == "no_blockers_found"
    assert report["target"]["cms"] == report["target"]["api"] == "2.0.0-beta.1"
    write_json(
        tmp_path / "themes/default/theme.json",
        {"version": "1.0.0", "mdhapsVersion": "^1.8.0", "requires": {"api": "^1.8.0"}},
    )
    report = await examine(cfg, target)
    assert "theme_incompatible" in codes(report)
    assert set(report["themes"][0]["mismatches"]) == {"mdhapsVersion", "api"}
    for name in ("sdk", "pluginApi"):
        with pytest.raises(DiagnosticFailure, match="invalid_target_version"):
            await examine(cfg, {**target, name: "2.0.0-beta.1"})


async def test_forecast_manifests_and_missing_requirements(site, tmp_path):
    cfg, _ = site
    themes = tmp_path / "themes"
    write_json(themes / "old/theme.json", {"requires": {"cms": "<2.0.0"}})
    write_json(themes / "default/theme.json", {"version": "1.0.0"})
    report = await examine(cfg, TARGET)
    assert report["status"] == "unknown"
    assert codes(report, "unknowns") == {"theme_version_unknown"}
    assert "theme_incompatible" in codes(report, "warnings")
    write_json(tmp_path / "config/theme-settings.json", {"active": "old"})
    report = await examine(cfg, TARGET)
    assert codes(report) == {"theme_incompatible"}
    assert next(t for t in report["themes"] if t["active"])["mismatches"] == ["cms"]
    write_json(tmp_path / "config/theme-settings.json", {"active": "missing"})
    assert "active_theme_missing" in codes(await examine(cfg, TARGET))
    write_json(tmp_path / "config/theme-settings.json", {"active": [PRIVATE]})
    assert "theme_settings_invalid" in codes(await examine(cfg, TARGET))


async def test_registry_files_and_integrations_are_redacted(site, tmp_path, monkeypatch):
    cfg, engine = site
    monkeypatch.setenv("PLUGINS_DIR", str(tmp_path / "extensions"))
    write_json(tmp_path / "extensions/legacy/plugin.json", {"slug": "legacy", "version": "1.0.1"})
    (tmp_path / "extensions/legacy/index.py").write_text("raise SystemExit(99)", encoding="utf8")
    async with engine.begin() as conn:
        user = await conn.scalar(select(User.id))
        await conn.execute(
            insert(Plugin).values(
                slug="legacy",
                name=PRIVATE,
                is_enabled=True,
                version="1.0.0",
                settings={"secret": PRIVATE},
                manifest={
                    "requires": {"cms": "^2.0.0", "pluginApi": "^9.0.0", "capabilities": [PRIVATE]},
                    "contentTypes": [{"name": "press", "label": PRIVATE, "fields": []}],
                },
            )
        )
        await conn.execute(
            insert(Webhook).values(
                created_by=user, url="https://example.org/" + PRIVATE, secret=PRIVATE, events=[]
            )
        )
        await conn.execute(
            insert(Form).values(
                id="form",
                slug="inquiry",
                title={"en": PRIVATE},
                description={},
                submit_label={},
                channels=["crm"],
                fields=[],
                published=True,
            )
        )
        await conn.execute(
            insert(Lead).values(
                id="lead",
                form_id="form",
                form_slug="inquiry",
                form_title={},
                form_version=1,
                fields=[],
                locale="en",
                values={"email": PRIVATE},
                consent_at=utc_now(),
                history=[],
            )
        )
        await conn.execute(
            insert(FormDelivery).values(
                lead_id="lead", channel="crm", destination=PRIVATE, status="reconcile"
            )
        )
    result = await examine(cfg, TARGET)
    assert codes(result) >= {
        "plugin_incompatible",
        "plugin_files_differ",
        "enabled_plugins_without_host",
        "delivery_unconfigured",
        "deliveries_reconcile",
    }
    assert result["plugins"][0]["mismatches"] == ["capabilities", "pluginApi"]
    assert "press" in {t["kind"] for t in result["schemas"]}
    assert result["integrations"]["enabled_webhooks"] == 1
    assert result["integrations"]["leads"] == 1
    assert PRIVATE not in json.dumps(result)
    assert str(tmp_path) not in json.dumps(result)
    assert cfg.secret_key not in json.dumps(result)


async def test_page_containers_translations_and_unpublished_work(site):
    cfg, engine = site
    quote = {
        "name": "quote",
        "label": "Quote",
        "children": [{"name": "heading", "label": "Text", "type": "text"}],
    }
    nested = {
        "name": "blocks",
        "label": "Nested",
        "type": "blocks",
        "required": True,
        "block_types": [quote],
    }
    schema = [
        {
            "name": "blocks",
            "type": "blocks",
            "label": "Builder",
            "block_types": [quote, {"name": "container", "label": "Row", "children": [nested]}],
        }
    ]
    fields = {"blocks": [{"type": "container", "blocks": [{"type": "quote", "heading": PRIVATE}]}]}
    bad = {"blocks": [{"type": "unknown_block", "heading": PRIVATE}]}
    async with engine.begin() as conn:
        user = await conn.scalar(select(User.id))
        await conn.execute(insert(ContentType).values(name="page", label="Page", fields=schema))
        await conn.execute(
            insert(ContentType).values(name="bad", label="Bad", fields=[{"type": PRIVATE}])
        )
        await conn.execute(
            insert(Content).values(
                id="page-id",
                slug=PRIVATE,
                content_type_id="page",
                fields=fields,
                status="published",
                created_by=user,
                updated_by=user,
            )
        )
        await conn.execute(
            insert(Locale).values(
                id="ru", code="ru", name="Russian", native_name="Русский", is_default=True
            )
        )
        await conn.execute(
            insert(ContentTranslation).values(
                content_id="page-id", locale_id="ru", fields=bad, status="published"
            )
        )
        await conn.execute(
            insert(EditorialRevision).values(
                content_id="page-id",
                number=1,
                base_version=1,
                author=user,
                data={"fields": bad},
            )
        )
        await conn.execute(insert(Section).values(name=PRIVATE, block={"type": "quote"}))
    result = await examine(cfg, TARGET)
    assert codes(result) == {"invalid_content_type", "undeclared_page_block", "page_not_renderable"}
    assert result["page_blocks"]["used"] == {"container": 1, "quote": 2, "unknown_block": 2}
    assert result["content"] == result["translations"] == 1
    assert {e.get("scope") for e in result["blockers"] if "scope" in e} == {"translation"}
    assert {e["scope"] for e in result["warnings"] if "scope" in e} == {"revision"}
    assert PRIVATE not in json.dumps(result)


async def test_scheduled_page_and_active_locales_checked_before_cutover(site, tmp_path):
    cfg, engine = site
    write_json(
        tmp_path / "themes/default/theme.json",
        {
            "name": "Next",
            "version": "2.0.0",
            "requires": {"cms": "^2.0.0"},
            "locales": ["en"],
            "reservedSlugs": ["blog"],
            "pageBlocks": ["quote", "quote"],
        },
    )
    async with engine.begin() as conn:
        user = await conn.scalar(select(User.id))
        await conn.execute(
            insert(Locale).values(code="de", name="German", native_name="Deutsch", is_default=True)
        )
        await conn.execute(
            insert(Content).values(
                slug="blog",
                content_type_id="page",
                fields={},
                status="draft",
                publish_at=utc_now(),
                created_by=user,
                updated_by=user,
            )
        )
    result = await examine(cfg, TARGET)
    assert codes(result) == {"invalid_theme_list", "page_not_renderable"}
    assert result["active_locales"] == 1
    assert "unsupported_locales" in codes(result, "warnings")
    assert result["page_blocks"]["scanned"] == {"scheduled": 1}


async def test_legacy_schema_and_inactive_files_are_read_without_installation(
    site, tmp_path, monkeypatch
):
    cfg, engine = site
    write_json(
        tmp_path / "config/content-types.json", {"archive": {"label": "Items", "fields": []}}
    )
    monkeypatch.setenv("PLUGINS_DIR", str(tmp_path / "extensions"))
    write_json(
        tmp_path / "extensions/unused/plugin.json",
        {"slug": "unused", "version": "1.0.0", "requires": {"cms": "<2.0.0"}},
    )
    result = await examine(cfg, TARGET)
    assert result["status"] == "no_blockers_found"
    assert codes(result, "warnings") >= {
        "plugin_incompatible",
        "plugin_unregistered",
        "legacy_schema_pending",
    }
    assert result["plugins"][0]["registered"] is False
    assert "archive" in {item["kind"] for item in result["schemas"]}
    async with engine.connect() as conn:
        assert await conn.scalar(select(func.count()).select_from(ContentType)) == 0
        assert await conn.scalar(select(func.count()).select_from(Plugin)) == 0


@pytest.mark.parametrize("legacy_theme", [True, False])
def test_cli_old_revision_does_not_create_files_or_change_snapshot(tmp_path, legacy_theme):
    themes = API.parents[1] / "themes"
    if legacy_theme:
        themes = tmp_path / "themes"
        write_json(
            themes / "default/theme.json",
            {"version": "1.2.0", "requires": {"cms": ">=1.8.0 <2.0.0", "api": ">=1.8.0 <2.0.0"}},
        )
    path = tmp_path / "site data.db"
    with sqlite3.connect(path) as db:
        db.executescript(
            "CREATE TABLE alembic_version(version_num TEXT); INSERT INTO alembic_version VALUES ('028');"
        )
    db.close()
    before = {p: p.read_bytes() if p.is_file() else None for p in tmp_path.rglob("*")}
    env = {
        **os.environ,
        "DATABASE_URL": "sqlite+aiosqlite:///" + path.as_posix(),
        "THEMES_DIR": str(themes),
        "CONFIG_DIR": str(tmp_path / "empty"),
    }
    env.pop("PLUGINS_DIR", None)
    env.pop("SECRET_KEY", None)
    env.pop("JWT_SECRET_KEY", None)
    result = subprocess.run(
        [sys.executable, "-B", "-m", "scripts.upgrade_preflight"],
        env=env,
        cwd=API,
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    assert result.returncode == 2, result.stderr
    report = json.loads(result.stdout)
    assert report["database"]["revision"] == "028"
    assert report["database"]["head"] == "031"
    assert report["target"] == TARGET
    assert "schema_upgrade_required" in codes(report)
    assert ("theme_incompatible" in codes(report)) is legacy_theme
    assert {p: p.read_bytes() if p.is_file() else None for p in tmp_path.rglob("*")} == before


def test_invalid_parameters_missing_database_and_wal_fail_closed(tmp_path, monkeypatch, capsys):
    path = tmp_path / "missing.sqlite"
    monkeypatch.setenv("DATABASE_URL", "sqlite+aiosqlite:///" + path.as_posix())
    for args in ([], ["--target", PRIVATE], ["--bad-parameter", PRIVATE]):
        assert main(args) == 1
        output = capsys.readouterr()
        assert json.loads(output.out)["status"] == "error"
        assert PRIVATE not in output.out + output.err
    assert not path.exists()
    path.touch()
    Path(str(path) + "-wal").write_bytes(b"retained")
    assert main([]) == 1
    failure = json.loads(capsys.readouterr().out)
    assert failure["status"] == "error"
    assert codes(failure) == {"sqlite_offline_snapshot_required"}
    assert Path(str(path) + "-wal").read_bytes() == b"retained"
