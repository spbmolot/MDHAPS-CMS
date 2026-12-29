"""Read-only forecast. Run python -B -m scripts.upgrade_preflight from core/api."""

import argparse
import asyncio
import json
import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from pydantic import Field
from sqlalchemy import URL, func, inspect, make_url, select, text
from sqlalchemy.ext.asyncio import AsyncConnection, create_async_engine
from sqlalchemy.pool import NullPool

from alembic.script import ScriptDirectory
from app import __version__
from app.config import Settings
from app.db.base import Base
from app.db.models import APIKey, Form, FormDelivery, Lead, SyncJob, Webhook, WebhookDelivery
from app.services.extension_contract import (
    PLUGIN_API_VERSION,
    SDK_VERSION,
    contract_version,
    satisfies,
)
from app.services.form_channels import destinations
from scripts.upgrade_inventory import inspect_content, inspect_extensions

API = Path(__file__).resolve().parents[1]


class DiagnosticFailure(ValueError):
    """Only fixed, local error codes are safe to expose in the CLI output."""


class DiagnosticSettings(Settings):
    # Never guess a database. A separate audit account does not need signing keys.
    database_url: str = Field(repr=False)
    secret_key: str = Field(default_factory=secrets.token_hex, repr=False)
    jwt_secret_key: str = Field(default_factory=secrets.token_hex, repr=False)


def sqlite_stamp(path: Path) -> tuple[int, int, int]:
    # immutable=1 avoids creating WAL sidecars. Refuse a live journal instead of
    # silently ignoring its changes. Run on a stopped site or a consistent backup.
    for suffix in ("-wal", "-journal"):
        sidecar = Path(str(path) + suffix)
        if sidecar.exists() and sidecar.stat().st_size:
            raise DiagnosticFailure("sqlite_offline_snapshot_required")
    stat = path.stat()
    return stat.st_ino, stat.st_size, stat.st_mtime_ns


@asynccontextmanager
async def read_only(raw: str):
    url = make_url(raw)
    db = None
    options: dict[str, Any] = {}
    if url.drivername in ("sqlite", "sqlite+aiosqlite"):
        if not url.database or url.database == ":memory:" or url.database.startswith("file:"):
            raise DiagnosticFailure("sqlite_file_required")
        db = Path(url.database).resolve(strict=True)
        if not db.is_file():
            raise DiagnosticFailure("sqlite_file_required")
        stamp = sqlite_stamp(db)
        url = URL.create(
            "sqlite+aiosqlite",
            database=db.as_uri(),
            query={"mode": "ro", "immutable": "1", "uri": "true"},
        )
    elif url.drivername in ("postgresql", "postgresql+asyncpg"):
        url = url.set(drivername="postgresql+asyncpg")
        options["server_settings"] = {"default_transaction_read_only": "on"}
    else:
        raise DiagnosticFailure("database_unsupported")

    engine = create_async_engine(
        url, poolclass=NullPool, connect_args=options, hide_parameters=True
    )
    try:
        async with engine.connect() as conn:
            if db is not None:
                await conn.exec_driver_sql("PRAGMA temp_store = MEMORY")
                await conn.exec_driver_sql("PRAGMA trusted_schema = OFF")
                await conn.exec_driver_sql("PRAGMA query_only = ON")
                if await conn.scalar(text("PRAGMA query_only")) != 1:
                    raise DiagnosticFailure("read_only_mode_unavailable")
            else:
                await conn.exec_driver_sql(
                    "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"
                )
                if await conn.scalar(text("SHOW transaction_read_only")) != "on":
                    raise DiagnosticFailure("read_only_mode_unavailable")
            # No app startup, schema initialisation, hooks, scheduler or commit.
            yield conn
            await conn.rollback()
        if db is not None and stamp != sqlite_stamp(db):
            raise DiagnosticFailure("sqlite_snapshot_changed")
    finally:
        await engine.dispose()


def columns(conn):
    inspector = inspect(conn)
    known = set(Base.metadata.tables) | {"alembic_version"}
    names = sorted(set(inspector.get_table_names()) & known)
    if not names:
        return {}
    return {
        name: {col["name"] for col in cols}
        for (_, name), cols in inspector.get_multi_columns(filter_names=names).items()
    }


async def inspect_schema(conn: AsyncConnection, report: dict) -> set[str]:
    """Use only trusted model identifiers in diagnostics, never database-supplied SQL."""
    migrations = ScriptDirectory(str(API / "alembic"))
    head = migrations.get_current_head()
    known = {rev.revision for rev in migrations.walk_revisions()}
    actual = await conn.run_sync(columns)
    revision = None
    if "version_num" in actual.get("alembic_version", set()):
        versions = (
            (await conn.execute(text("SELECT version_num FROM alembic_version LIMIT 2")))
            .scalars()
            .all()
        )
        if len(versions) == 1 and versions[0] in known:
            revision = versions[0]
    report["database"] = {
        "dialect": conn.dialect.name,
        "revision": revision,
        "head": head,
        "read_only": True,
    }
    if revision is None:
        report["blockers"].append({"code": "schema_revision_unknown"})
    elif revision != head:
        report["blockers"].append({"code": "schema_upgrade_required"})
    absent = []
    usable = set()
    for name, table in sorted(Base.metadata.tables.items()):
        missing = set(table.columns.keys()) - actual.get(name, set())
        if not missing:
            usable.add(name)
        else:
            absent.append({"table": name, "columns": sorted(missing) if name in actual else None})
    report["database"]["missing"] = absent
    if absent and revision == head:
        report["blockers"].append({"code": "schema_drift"})
    return usable


async def inspect_integrations(conn, cfg, usable, report):
    channels = set(destinations(cfg))
    result = report["integrations"] = {
        "configured": {
            "redis": bool(cfg.redis_url),
            "search": bool(cfg.search_enabled and cfg.meilisearch_url),
            "semantic_search": cfg.search_semantic_enabled,
            "clickhouse": bool(cfg.clickhouse_host),
            "tracing": bool(cfg.otel_exporter_otlp_endpoint),
            "plugin_host": bool(cfg.plugin_host_url and cfg.plugin_host_secret),
            "theme_runtime": bool(cfg.theme_runtime_url or cfg.theme_revalidate_url),
            "revalidation": bool(cfg.theme_revalidate_url and cfg.revalidate_secret),
            "fleet": bool(cfg.fleet_dir),
        },
        "channels": sorted(channels),
        "crm_contract": cfg.form_crm_event_version if "crm" in channels else None,
        "crm_idempotent": cfg.form_crm_idempotent if "crm" in channels else None,
    }
    if bool(cfg.theme_revalidate_url) != bool(cfg.revalidate_secret):
        report["warnings"].append({"code": "partial_revalidation_config"})
    if bool(cfg.plugin_host_url) != bool(cfg.plugin_host_secret):
        report["warnings"].append({"code": "partial_plugin_host_config"})
    if "forms" in usable:
        active = await conn.stream_scalars(select(Form.channels).where(Form.published))
        counts = {"crm": 0, "email": 0, "telegram": 0}
        invalid = 0
        async for selected in active:
            if not isinstance(selected, list):
                invalid += 1
                continue
            for channel in selected:
                if isinstance(channel, str) and channel in counts:
                    counts[channel] += 1
                else:
                    invalid += 1
        result["published_form_channels"] = counts
        if invalid:
            report["blockers"].append({"code": "invalid_form_channels", "count": invalid})
        for channel, count in counts.items():
            if count and channel not in channels:
                report["blockers"].append(
                    {"code": "delivery_unconfigured", "channel": channel, "count": count}
                )
        if counts["crm"] and not cfg.form_crm_idempotent:
            report["warnings"].append({"code": "crm_retries_not_verified"})
    for name, model, condition in (
        ("enabled_webhooks", Webhook, Webhook.is_active),
        ("unrevoked_api_keys", APIKey, APIKey.revoked_at.is_(None)),
        ("published_forms", Form, Form.published),
        ("leads", Lead, True),
        ("sync_jobs", SyncJob, True),
        ("webhooks_pending", WebhookDelivery, WebhookDelivery.status.in_(("pending", "retrying"))),
        ("webhooks_failed", WebhookDelivery, WebhookDelivery.status == "failed"),
        ("deliveries_pending", FormDelivery, FormDelivery.status == "pending"),
        ("deliveries_failed", FormDelivery, FormDelivery.status == "failed"),
        ("deliveries_reconcile", FormDelivery, FormDelivery.status == "reconcile"),
    ):
        result[name] = (
            await conn.scalar(select(func.count()).select_from(model).where(condition))
            if model.__tablename__ in usable
            else None
        )
        if result[name] and (
            name == "sync_jobs" or name.endswith(("_pending", "_failed", "_reconcile"))
        ):
            severity = "blockers" if name == "deliveries_reconcile" else "warnings"
            report[severity].append({"code": name, "count": result[name]})


async def examine(cfg: Settings, target: dict[str, str]) -> dict:
    versions = [contract_version(key, value) for key, value in target.items()]
    if set(target) != {"cms", "api", "sdk", "pluginApi"} or not all(
        satisfies(value, value) for value in versions
    ):
        raise DiagnosticFailure("invalid_target_version")
    report = {
        "format": 1,
        "forecast": True,
        "tool_version": __version__,
        "target": target,
        "status": "unknown",
        "blockers": [],
        "warnings": [],
        "unknowns": [],
        "not_checked": [
            "future_migrations",
            "external_connectivity",
            "runtime_build",
            "custom_code",
            "recovery",
            "historical_snapshots",
            "future_capabilities",
            "package_approval",
        ],
    }
    async with read_only(cfg.database_url) as conn:
        usable = await inspect_schema(conn, report)
        await inspect_integrations(conn, cfg, usable, report)
        theme, plugins = await inspect_extensions(conn, cfg, usable, report)
        await inspect_content(conn, cfg, usable, report, theme, plugins)
    if report["blockers"]:
        report["status"] = "blocked"
    elif not report["unknowns"]:
        report["status"] = "no_blockers_found"
    return report


class Arguments(argparse.ArgumentParser):
    def error(self, message):
        raise DiagnosticFailure("invalid_arguments")


def main(argv=None):
    cmd = Arguments(description=__doc__, allow_abbrev=False)
    cmd.add_argument("--target", default="2.0.0", help="Hypothetical CMS version (default: 2.0.0)")
    cmd.add_argument("--target-api", help="Defaults to --target")
    cmd.add_argument("--target-sdk", default=SDK_VERSION)
    cmd.add_argument("--target-plugin-api", default=PLUGIN_API_VERSION)
    try:
        args = cmd.parse_args(argv)
        target = {
            "cms": args.target,
            "api": args.target if args.target_api is None else args.target_api,
            "sdk": args.target_sdk,
            "pluginApi": args.target_plugin_api,
        }
        report = asyncio.run(examine(DiagnosticSettings(), target))
    except Exception as exc:
        # Driver errors may contain DSNs, SQL, credentials and private field values.
        report = {
            "format": 1,
            "forecast": True,
            "status": "error",
            "blockers": [
                {
                    "code": str(exc)
                    if isinstance(exc, DiagnosticFailure)
                    else "check_database_snapshot_and_configuration"
                }
            ],
            "warnings": [],
            "unknowns": [],
        }
    print(json.dumps(report, ensure_ascii=True, sort_keys=True, indent=2))
    return {"error": 1, "no_blockers_found": 0}.get(report["status"], 2)


if __name__ == "__main__":
    raise SystemExit(main())
