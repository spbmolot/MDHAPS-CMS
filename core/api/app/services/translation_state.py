"""One definition of translation freshness for editors and weekly reports."""

import json
import re
from typing import Any

from sqlalchemy import Connection, Text, and_, case, cast, func, select
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.core_models import Content
from app.db.models.content_type import ContentType
from app.db.models.content_version import ContentVersion
from app.db.models.translation import ContentTranslation, Locale

_MISSING = object()


def version_differences(old: Any, new: Any, path: list[str | int]):
    """Enumerate nested changes, preserving literal keys and numeric positions.

    A whole inserted/removed item is a single operation. No persistent item
    identifiers are assumed when comparing two arrays of blocks.
    """
    if isinstance(old, dict) and isinstance(new, dict):
        for key in sorted(old.keys() | new.keys()):
            yield from version_differences(
                old.get(key, _MISSING), new.get(key, _MISSING), [*path, key]
            )
    elif isinstance(old, list) and isinstance(new, list):
        for i in range(max(len(old), len(new))):
            yield from version_differences(
                old[i] if i < len(old) else _MISSING,
                new[i] if i < len(new) else _MISSING,
                [*path, i],
            )
    elif old is _MISSING:
        yield {"path": path, "kind": "add", "new": new}
    elif new is _MISSING:
        yield {"path": path, "kind": "remove", "old": old}
    elif type(old) is not type(new) or old != new:
        yield {"path": path, "kind": "replace", "old": old, "new": new}


def shared_names(fields: list[dict]) -> tuple[str, ...]:
    return tuple(sorted(field["name"] for field in fields if field.get("shared")))


def translation_progress(definition: dict, original: dict, translated: dict) -> int:
    names = original.keys() - set(shared_names(definition.get("fields", [])))
    return int(100 * len(names & translated.keys()) / len(names)) if names else 100


async def shared_schema(session: AsyncSession) -> dict[str, tuple[str, ...]]:
    rows = await session.execute(select(ContentType.name, ContentType.fields))
    return {kind: names for kind, fields in rows if (names := shared_names(fields))}


def translation_fields(value: Any, shared: tuple[str, ...] = ()) -> Any:
    """Drop inherited fields and block formatting only in the translation view."""
    if isinstance(value, dict):
        block = isinstance(value.get("type"), str)
        return {
            k: translation_fields(v)
            for k, v in value.items()
            if k not in shared and not (block and k == "_design")
        }
    if isinstance(value, list):
        return [translation_fields(item) for item in value]
    return value


def retained_numbers(old: dict, new: dict, translated: dict) -> list[str]:
    """Flag only a number removed from the source but still visible in that same field."""
    def numbers(value):
        return set(re.findall(r"\d+", str(value))) if type(value) in (str, int, float) else set()

    affected = []
    for change in version_differences(old, new, []):
        if change["kind"] != "replace":
            continue
        value = translated
        for key in change["path"]:
            if isinstance(value, dict):
                value = value.get(key)
            elif isinstance(value, list) and isinstance(key, int) and key < len(value):
                value = value[key]
            else:
                value = None
                break
        if (numbers(change["old"]) - numbers(change["new"])) & numbers(value):
            affected.append(".".join(map(str, change["path"])))
    return affected


def _sqlite_helpers(connection: Connection) -> None:
    """SQLite stores JSON as text, so compare decoded fields for changed versions."""
    if connection.info.get("translation_helpers"):
        return

    def same_fields(old: str, new: str, excluded: str) -> bool:
        if old == new:
            return True
        names = tuple(json.loads(excluded))
        left = translation_fields(json.loads(old), names)
        right = translation_fields(json.loads(new), names)
        return next(version_differences(left, right, []), None) is None

    connection.connection.create_function("mdhaps_same_fields", 3, same_fields)
    connection.info["translation_helpers"] = True


def with_translations(query):
    # Live rows carry their own baseline version. Join just that snapshot, only
    # when versions differ. Content version numbers are local to an original.
    t = ContentTranslation
    return (
        query.select_from(Content)
        # Keep SQLite's outer scan on sources, not languages. Otherwise it
        # rereads the content table and chases every translation once per locale.
        # Callers reject the null row when no locale is active.
        .join_from(Content, Locale, Locale.is_active.is_(True), isouter=True)
        .outerjoin(t, and_(t.content_id == Content.id, t.locale_id == Locale.id))
        .outerjoin(
            ContentVersion,
            and_(
                ContentVersion.content_id == Content.id,
                ContentVersion.version == t.source_version,
                t.source_version != Content.version,
            ),
        )
    )


async def translation_cells(session: AsyncSession):
    """Select each active target with its source version and review state."""
    t = ContentTranslation
    sqlite = session.get_bind().dialect.name == "sqlite"
    if sqlite:
        await (await session.connection()).run_sync(_sqlite_helpers)

    shared = await shared_schema(session)
    if sqlite:
        exclusions = {kind: json.dumps(names) for kind, names in shared.items()}
        ignored = case(exclusions, value=Content.content_type_id, else_="[]") if shared else "[]"
        equal = func.mdhaps_same_fields(ContentVersion.fields, Content.fields, ignored)
    else:
        def project(column):
            if shared:
                cases = {kind: column.op("-")(cast(list(names), ARRAY(Text))) for kind, names in shared.items()}
                column = case(cases, value=Content.content_type_id, else_=column)
            return func.mdhaps_translation_fields(column)

        equal = case(
            (ContentVersion.fields == Content.fields, True),
            else_=project(ContentVersion.fields) == project(Content.fields),
        )
    # A new version alone (publication, metadata, revert) is not a text change.
    # Unknown baseline means a manual check, never a fabricated difference.
    cell_state = case(
        (t.id.is_(None), "missing"),
        (t.source_version == Content.version, t.status),
        (ContentVersion.id.is_(None), "unknown"),
        (equal, t.status),
        else_="stale",
    )
    return with_translations(
        select(
            Content.id.label("content_id"),
            Locale.code,
            cell_state.label("state"),
            t.status.label("translation_status"),
            t.source_version,
            t.version.label("translation_version"),
        )
    ).where(~Locale.is_default | t.id.is_not(None))
