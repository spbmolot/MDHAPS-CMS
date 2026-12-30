"""Offline Studio bootstrap. Called only by local.py before starting any services."""

import json
from contextlib import ExitStack
from datetime import UTC, datetime
from pathlib import Path

from fastapi import BackgroundTasks, Request
from sqlalchemy import inspect, select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.api.content import ContentCreate, create_content
from app.api.content_types import import_content_types
from app.api.i18n import LocaleCreate, TranslationCreate, create_locale, create_translation
from app.api.sections import SectionInput, save_section
from app.config import get_settings
from app.db.core_models import Role, User
from app.db.init_db import init_database
from app.db.models.translation import Locale
from app.schemas.site_profile import SiteSettings, ThemeSettingsUpdate
from app.security.auth import TokenData
from app.security.permissions import role_permissions
from app.services.content_types import ensure_content_types_initialized
from app.services.themes import get_active_manifest
from examples.studio.translations import HERE, LOCALES


def read(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def create_config(stack: ExitStack, path: Path, data: dict):
    # Never truncate an existing configuration. Roll back files created by
    # this process if the import or the final database commit fails.
    with path.open("x", encoding="utf-8") as stream:
        stack.callback(path.unlink, missing_ok=True)
        json.dump(data, stream, ensure_ascii=False, indent=2)


async def populate(session, settings, email, profile):
    user, role = (await session.execute(select(User, Role).join(User.role))).one()
    if not user.is_active or user.email != email or role.name != "super_admin":
        raise ValueError("Expected a newly provisioned administrator")
    actor = TokenData(
        user_id=user.id, email=user.email, role=role.name,
        permissions=role_permissions(role.name, role.permissions), exp=datetime.now(UTC),
    )
    # Use the normal write paths (validation, history, audit and durable jobs).
    # No HTTP listener, access token or external deliveries during setup.
    request = Request({"type": "http", "headers": []})
    tasks = BackgroundTasks()
    await import_content_types(profile["types"], request, settings, session, actor)
    for section in profile["sections"]:
        await save_section(SectionInput.model_validate(section), session, actor)
    entries = read("content.json")
    translations = read("translations.json")
    slugs = {item["slug"] for item in entries}
    if translations.keys() != LOCALES.keys() - {"ru"} or any(
        rows.keys() != slugs for rows in translations.values()
    ):
        raise ValueError("Incomplete Studio translations")
    existing = set(await session.scalars(select(Locale.code)))
    for code, (name, native) in LOCALES.items():
        if code in existing:  # The initial migration already creates English.
            continue
        locale = LocaleCreate(
            code=code, name=name, native_name=native, is_default=code == "ru",
            direction="rtl" if code == "ar" else "ltr",
        )
        await create_locale(locale, tasks, session, actor)
    for item in entries:
        entry = ContentCreate.model_validate(item)
        kind = item["content_type_id"]
        await create_content(kind, entry, tasks, request, session, settings, actor, token=None)
        for code, rows in translations.items():
            data = TranslationCreate(locale_code=code, fields=rows[entry.slug], status="published")
            await create_translation(kind, entry.slug, data, tasks, request, session, settings, actor)


async def install(email: str, password: str, site_name: str = ""):
    settings = get_settings()
    folder = settings.config_dir
    theme_path = folder / "theme-settings.json"
    site_path = folder / "site-settings.json"
    engine = create_async_engine(settings.database_url, hide_parameters=True)
    try:
        async with engine.connect() as conn:
            tables = await conn.run_sync(lambda sync: set(inspect(sync).get_table_names()))
        if tables or any(folder.glob("*.json")):
            active, manifest = get_active_manifest(settings)
            if active == "studio" and manifest and {"users", "content", "alembic_version"} <= tables:
                # A reinstallation can also upgrade an older Studio schema.
                # Never add a second administrator or republish demo content.
                await init_database(settings.database_url)
                print("Studio already configured. Existing content and settings preserved.")
                return
            raise SystemExit("Studio requires an empty database and configuration directory.")
        profile = read("site.json")
        if profile["theme"] != "studio" or profile["version"] != 1:
            raise ValueError("Invalid Studio profile")
        site = SiteSettings.model_validate(profile["settings"]).model_dump(exclude_unset=True)
        site["adminEmail"] = email
        overrides = ThemeSettingsUpdate.model_validate(profile["presentation"]).model_dump(exclude_none=True)
        if site_name:
            site["siteName"] = overrides["siteName"] = site_name
        styles = overrides.pop("globalStyles")
        theme = {"active": "studio", "overrides": overrides, "stylesByTheme": {"studio": styles}}
        folder.mkdir(parents=True, exist_ok=True)
        await init_database(settings.database_url, email, password)
        with ExitStack() as stack:
            create_config(stack, site_path, site)
            create_config(stack, theme_path, theme)
            # Next.js is built later. Validate against the bundled manifest
            # here, then the installer checks the running build after startup.
            settings.theme_revalidate_url = settings.theme_runtime_url = None
            async with AsyncSession(engine, expire_on_commit=False) as session:
                await ensure_content_types_initialized(session, settings)
                async with session.begin():
                    await populate(session, settings, email, profile)
            stack.pop_all()
        print("Studio installed with sample content in ten languages.")
    finally:
        await engine.dispose()
