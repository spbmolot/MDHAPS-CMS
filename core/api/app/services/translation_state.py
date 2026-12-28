"""One definition of translation freshness for editors and weekly reports."""

import json
import re
from collections.abc import Iterator
from html import unescape
from typing import Any

from sqlalchemy import Connection, Text, and_, case, cast, func, literal, select
from sqlalchemy.dialects.postgresql import ARRAY, JSONPATH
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


def _text(value: Any, field: dict) -> str:
    if isinstance(value, list) and field.get("name") == "tags":
        value = ", ".join(tag for tag in value if isinstance(tag, str))
    if not isinstance(value, str):
        return ""
    if field.get("type") == "richtext":
        value = unescape(re.sub(r"</?[a-zA-Z][^<>]*>", " ", value))
    return " ".join(value.split())


def _text_pairs(field: dict, original: Any, translated: Any) -> Iterator[tuple[str, str]]:
    """Count text leaves using the schema rather than layout keys or media."""
    kind = field.get("type", "object")
    if field.get("shared"):
        return
    if kind in ("text", "textarea", "richtext"):
        if source := _text(original, field):
            yield source, _text(translated, field)
    elif kind == "object" and isinstance(original, dict):
        values = translated if isinstance(translated, dict) else {}
        for child in field.get("children") or []:
            name = child["name"]
            yield from _text_pairs(child, original.get(name), values.get(name))
    elif kind in ("blocks", "array") and isinstance(original, list):
        blocks = {block["name"]: block for block in field.get("block_types") or []}
        for i, item in enumerate(original):
            target = translated[i] if isinstance(translated, list) and i < len(translated) else None
            child = field.get("item") or {}
            if kind == "blocks":
                if not isinstance(item, dict) or not isinstance(item.get("type"), str):
                    continue
                child = blocks.get(item["type"], {})
                if not isinstance(target, dict) or target.get("type") != item["type"]:
                    target = None
            yield from _text_pairs(child, item, target)


def translation_progress(
    definition: dict, original: dict, translated: dict, *, published: bool = False
) -> int:
    """Copied text is a starting point. Publication approves deliberate matches."""
    fields = definition.get("fields")
    if fields is None:
        fields = [{"name": key, "type": "text"} for key in original]
    total = completed = 0
    for source, target in _text_pairs({"children": fields}, original, translated):
        total += 1
        if target and (published or source != target):
            completed += 1
    return 100 * completed // total if total else 0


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


# Keep a shared duration out of the translation queue unless the old number
# occurs next to a week unit in text. Both database paths use the same pattern.
_DIGITS = "٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹०१२३४५६७८९０１２３４５６７８９"
_ASCII = "0123456789" * 4
_MARKUP = r"</?[a-zA-Z][^<>]*>|&(?:nbsp|#160|#xA0);"
_WEEK_START = r"(^|[^0-9.,])"
_WEEK_END = (
    "[\\s\u00a0\u202f-]*"
    r"(?:周|週|星期|週間|(?:weeks?|недел(?:ь|я|и|ю|е|ей|ями|ях)|semaines?|semanas?|"
    r"wochen?|أسابيع|أسبوعًا|أسبوعا?|सप्ताह|हफ्ते|हफ़्ते)(?:$|[^a-zа-яё0-9]))"
)


def _strings(value: Any, path: str = "") -> Iterator[tuple[str, str]]:
    if isinstance(value, str):
        yield path, value
    elif isinstance(value, dict | list):
        entries = value.items() if isinstance(value, dict) else enumerate(value)
        for key, item in entries:
            if key != "_design":
                yield from _strings(item, f"{path}.{key}" if path else str(key))


def repeated_weeks(
    old: dict, new: dict, translated: dict, shared: tuple[str, ...]
) -> Iterator[tuple[str, str]]:
    """Locate the original translated phrases for the side-by-side comparison."""
    weeks = old.get("minimum_weeks")
    if (
        "minimum_weeks" not in shared
        or type(weeks) not in (int, float)
        or not 1 <= weeks <= 9999
        or int(weeks) != weeks
        or weeks == new.get("minimum_weeks")
    ):
        return
    pattern = re.compile(_WEEK_START + str(int(weeks)) + _WEEK_END, re.I)
    digits = str.maketrans(_DIGITS, _ASCII)
    for path, text in _strings(translated):
        if pattern.search(re.sub(_MARKUP, " ", text, flags=re.I).translate(digits)):
            yield path, text


def _pg_repeated_weeks():
    """Scan string *values* only, after filtering for changed shared weeks."""
    previous = ContentVersion.fields["minimum_weeks"]
    weeks = func.substring(previous.as_string(), r"^([1-9][0-9]{0,3})(?:\.0+)?$")
    texts = func.jsonb_path_query_array(
        func.mdhaps_translation_fields(ContentTranslation.fields),
        cast('strict $.** ? (@.type() == "string")', JSONPATH),
    )
    phrase = func.jsonb_array_elements_text(texts).column_valued("phrase")
    cleaned = func.translate(func.regexp_replace(phrase, _MARKUP, " ", "gi"), _DIGITS, _ASCII)
    pattern = literal(_WEEK_START) + weeks + literal(_WEEK_END)
    match = (
        select(1)
        .where(cleaned.bool_op("~*")(pattern.self_group()))
        .correlate(ContentTranslation, ContentVersion)
        .exists()
    )
    return case(
        (and_(
            func.jsonb_typeof(previous) == "number",
            previous.is_distinct_from(Content.fields["minimum_weeks"]),
        ), match),
        else_=False,
    )


def retained_numbers(
    old: dict, new: dict, translated: dict, shared: tuple[str, ...] = ()
) -> list[str]:
    """Flag only a number removed from the source but still visible in that same field."""
    def numbers(value):
        return set(re.findall(r"\d+", str(value))) if type(value) in (str, int, float) else set()

    affected = [path for path, _ in repeated_weeks(old, new, translated, shared)]
    for change in version_differences(
        translation_fields(old, shared), translation_fields(new, shared), []
    ):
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
    return list(dict.fromkeys(affected))


def _sqlite_helpers(connection: Connection) -> None:
    """SQLite stores JSON as text, so compare decoded fields for changed versions."""
    if connection.info.get("translation_helpers"):
        return

    def same_fields(old: str, new: str, excluded: str, translated: str) -> bool:
        if old == new:
            return True
        names = tuple(json.loads(excluded))
        before, after = json.loads(old), json.loads(new)
        if "minimum_weeks" in names and before.get("minimum_weeks") != after.get("minimum_weeks"):
            if next(repeated_weeks(before, after, json.loads(translated), names), None):
                return False
        left = translation_fields(before, names)
        right = translation_fields(after, names)
        return next(version_differences(left, right, []), None) is None

    connection.connection.create_function("mdhaps_same_fields", 4, same_fields)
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
        equal = func.mdhaps_same_fields(ContentVersion.fields, Content.fields, ignored, t.fields)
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
        kinds = [kind for kind, names in shared.items() if "minimum_weeks" in names]
        if kinds:
            equal = and_(equal, ~case(
                (Content.content_type_id.in_(kinds), _pg_repeated_weeks()), else_=False
            ))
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
