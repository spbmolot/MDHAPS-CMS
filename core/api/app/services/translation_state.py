"""One definition of translation freshness for editors and weekly reports."""

import json
import re
from collections.abc import Iterator
from html import unescape
from typing import Any
from unicodedata import decimal

from sqlalchemy import (
    ColumnElement,
    Connection,
    Select,
    Text,
    and_,
    case,
    cast,
    func,
    literal,
    select,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONPATH
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.core_models import Content
from app.db.models.content_type import ContentType
from app.db.models.content_version import ContentVersion
from app.db.models.translation import ContentTranslation, Locale
from app.services.block_identity import BLOCK_ID, block_id, match_blocks

_MISSING = object()
Path = list[str | int]
BlockRef = tuple[Path, dict[str, Any]]
BlockIndex = dict[str, BlockRef]


def _typed(value: Any) -> bool:
    return isinstance(value, dict) and isinstance(value.get("type"), str)


def _block_key(value: Any) -> str | None:
    return block_id(value) if _typed(value) else None


def _block_index(value: Any, base: Path | None = None) -> BlockIndex:
    """IDs are document-local. A section can move into another container."""
    result: BlockIndex = {}
    duplicates: set[str] = set()

    def visit(node: Any, path: Path) -> None:
        if isinstance(node, dict):
            for key, item in node.items():
                if key != "_design":
                    visit(item, [*path, key])
        elif isinstance(node, list):
            for i, item in enumerate(node):
                child: Path = [*path, i]
                if uid := _block_key(item):
                    if uid in result:
                        duplicates.add(uid)
                    result[uid] = child, item
                visit(item, child)

    visit(value, base or [])
    for duplicate in duplicates:
        del result[duplicate]
    return result


def _block_list(rows: list[Any], path: Path) -> bool:
    return bool(rows) and all(_typed(item) for item in rows) and (
        path[-1:] == ["blocks"] or any(_block_key(item) for item in rows)
    )


def _links(
    source: list[Any], target: list[Any], path: Path, index: BlockIndex,
    *, current: BlockIndex | None = None,
) -> dict[int, BlockRef]:
    """Match identified blocks across parents, then legacy rows per parent."""
    links: dict[int, BlockRef] = {}
    for i, block in enumerate(source):
        match = index.get(_block_key(block) or "")
        if match and match[1]["type"] == block["type"]:
            links[i] = match
    if len(links) != len(source):
        # Do not let a block already matched in another parent consume a
        # legacy candidate. Leave ambiguous translated rows unmatched.
        remaining = [None if i in links else row for i, row in enumerate(source)]
        legacy = [row if not _block_key(row) else None for row in target]
        for i, j in match_blocks(remaining, legacy).items():
            links[i] = [*path, j], target[j]
        if current is not None:
            # When traversing from an older revision, the *new* side may
            # carry the first IDs. A local-only translation must never do this.
            waiting = [row if i not in links else None for i, row in enumerate(source)]
            known = [
                row if (uid := _block_key(row)) and uid not in current else None for row in target
            ]
            for j, i in match_blocks(known, waiting).items():
                links[i] = [*path, j], target[j]
    return links


def version_differences(old: Any, new: Any, path: Path) -> Iterator[dict[str, Any]]:
    """Preserve literal paths and distinguish moves from edits to a block."""
    previous, current = _block_index(old, path), _block_index(new, path)

    def position(origin: Path, dest: Path) -> dict[str, Any]:
        return {
            "path": dest, "kind": "replace", "change": "position",
            "old": ".".join(map(str, origin)), "new": ".".join(map(str, dest)),
        }

    def added(value: Any, path: Path) -> Iterator[dict[str, Any]]:
        yield {"path": path, "kind": "add", "new": value}
        if not previous or not isinstance(value, dict | list):
            return
        # A new wrapper is one addition, but existing children brought into it
        # can carry edits of their own. Compare each moved subtree only once.
        covered: set[tuple[str | int, ...]] = set()
        for uid, (dest, block) in _block_index(value, path).items():
            if uid not in previous or any(tuple(dest[:i]) in covered for i in range(len(dest))):
                continue
            origin, prior = previous[uid]
            if prior["type"] == block["type"]:
                covered.add(tuple(dest))
                yield position(origin, dest)
                yield from walk(prior, block, origin, dest)

    def walk(left: Any, right: Any, here: Path, there: Path) -> Iterator[dict[str, Any]]:
        if isinstance(left, dict) and isinstance(right, dict):
            for key in sorted(left.keys() | right.keys()):
                if key == BLOCK_ID and _typed(left) and _typed(right):
                    continue
                yield from walk(
                    left.get(key, _MISSING), right.get(key, _MISSING), [*here, key], [*there, key]
                )
        elif isinstance(left, list) and isinstance(right, list):
            if _block_list(left, here) or _block_list(right, there):
                if left == right:
                    return
                links = _links(right, left, here, previous, current=current)
                used = {tuple(origin) for origin, _ in links.values()}
                surviving = [
                    links[i][0][-1] for i in range(len(right))
                    if i in links and links[i][0][:-1] == here
                ]
                reordered = surviving != sorted(surviving)
                for i, block in enumerate(right):
                    dest: Path = [*there, i]
                    if i not in links:
                        yield from added(block, dest)
                        continue
                    origin, prior = links[i]
                    if origin[:-1] != here or (reordered and origin[-1] != i):
                        yield position(origin, dest)
                    yield from walk(prior, block, origin, dest)
                for i, block in enumerate(left):
                    origin = [*here, i]
                    if tuple(origin) not in used and _block_key(block) not in current:
                        yield {"path": origin, "kind": "remove", "old": block}
            else:
                for i in range(max(len(left), len(right))):
                    yield from walk(
                        left[i] if i < len(left) else _MISSING,
                        right[i] if i < len(right) else _MISSING,
                        [*here, i], [*there, i],
                    )
        elif left is _MISSING:
            yield from added(right, there)
        elif right is _MISSING:
            yield {"path": here, "kind": "remove", "old": left}
        elif type(left) is not type(right) or left != right:
            yield {"path": there, "kind": "replace", "old": left, "new": right}

    yield from walk(old, new, path, path)


def shared_names(fields: list[dict[str, Any]]) -> tuple[str, ...]:
    return tuple(sorted(field["name"] for field in fields if field.get("shared")))


def _text(value: Any, field: dict[str, Any]) -> str:
    if isinstance(value, list) and field.get("name") == "tags":
        value = ", ".join(tag for tag in value if isinstance(tag, str))
    if not isinstance(value, str):
        return ""
    if field.get("type") == "richtext":
        value = unescape(re.sub(r"</?[a-zA-Z][^<>]*>", " ", value))
    return " ".join(value.split())


def _text_pairs(
    field: dict[str, Any], original: Any, translated: Any, index: BlockIndex
) -> Iterator[tuple[str, str]]:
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
            yield from _text_pairs(child, original.get(name), values.get(name), index)
    elif kind in ("blocks", "array") and isinstance(original, list):
        blocks = {block["name"]: block for block in field.get("block_types") or []}
        rows = translated if isinstance(translated, list) else []
        links = _links(original, rows, [], index) if kind == "blocks" else {}
        for i, item in enumerate(original):
            target = rows[i] if i < len(rows) else None
            child = field.get("item") or {}
            if kind == "blocks":
                if not isinstance(item, dict) or not isinstance(item.get("type"), str):
                    continue
                child = blocks.get(item["type"], {})
                target = links[i][1] if i in links else None
            yield from _text_pairs(child, item, target, index)


def translation_progress(
    definition: dict[str, Any], original: dict[str, Any], translated: dict[str, Any],
    *, published: bool = False,
) -> int:
    """Copied text is a starting point. Publication approves deliberate matches."""
    fields = definition.get("fields")
    if fields is None:
        fields = [{"name": key, "type": "text"} for key in original]
    total = completed = 0
    for source, target in _text_pairs(
        {"children": fields}, original, translated, _block_index(translated)
    ):
        total += 1
        if target and (published or source != target):
            completed += 1
    return 100 * completed // total if total else 0


async def shared_schema(session: AsyncSession) -> dict[str, tuple[str, ...]]:
    rows = await session.execute(select(ContentType.name, ContentType.fields))
    return {kind: names for kind, fields in rows if (names := shared_names(fields))}


def translation_fields(value: Any, shared: tuple[str, ...] = (), *, keep_ids: bool = False) -> Any:
    """Drop inherited fields and block formatting only in the translation view."""
    if isinstance(value, dict):
        block = isinstance(value.get("type"), str)
        return {
            k: translation_fields(v, keep_ids=keep_ids)
            for k, v in value.items()
            if k not in shared and not (block and (k == "_design" or (k == BLOCK_ID and not keep_ids)))
        }
    if isinstance(value, list):
        return [translation_fields(item, keep_ids=keep_ids) for item in value]
    return value


def same_translation_fields(
    old: dict[str, Any], new: dict[str, Any], shared: tuple[str, ...] = ()
) -> bool:
    """Match mdhaps_same_translation in 029. Leave ordinary arrays in order."""
    if old == new:
        return True
    before = translation_fields(old, shared, keep_ids=True)
    after = translation_fields(new, shared, keep_ids=True)
    left = _block_index(before).keys()
    right = _block_index(after).keys()
    # Only metadata was added or removed on a partially migrated page. In
    # contrast, replacing existing IDs on both sides changes membership.
    ids = left if left <= right else right if right <= left else left | right

    def project(doc: Any) -> tuple[Any, dict[str, Any]]:
        sections: dict[str, Any] = {}

        def clean(node: Any, block_list: bool = False) -> Any:
            if isinstance(node, dict):
                return {
                    k: clean(v, k == "blocks") for k, v in node.items()
                    if not (_typed(node) and k == BLOCK_ID)
                }
            if isinstance(node, list):
                values = []
                for child in node:
                    key = _block_key(child)
                    if key and key in ids:
                        sections[key] = clean(child)
                    else:
                        values.append(clean(child))
                if block_list and all(_typed(v) for v in values):
                    values.sort(key=lambda item: json.dumps(item, sort_keys=True))
                return values
            return node

        return clean(doc), sections

    return project(before) == project(after)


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
            if key not in ("_design", BLOCK_ID):
                yield from _strings(item, f"{path}.{key}" if path else str(key))


def repeated_weeks(
    old: dict[str, Any], new: dict[str, Any], translated: dict[str, Any] | None,
    shared: tuple[str, ...],
) -> Iterator[tuple[str, str]]:
    """Locate the original translated phrases for the side-by-side comparison."""
    weeks = old.get("minimum_weeks")
    if (
        "minimum_weeks" not in shared
        or isinstance(weeks, bool)
        or not isinstance(weeks, int | float)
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


def _pg_repeated_weeks() -> ColumnElement[bool]:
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


def translation_changes(
    old: dict[str, Any], new: dict[str, Any], translated: dict[str, Any] | None,
    shared: tuple[str, ...],
) -> Iterator[dict[str, Any]]:
    """Resolve each changed leaf in the actual order of the translation."""
    if same_translation_fields(old, new, shared):
        return
    before = translation_fields(old, shared, keep_ids=True)
    after = translation_fields(new, shared, keep_ids=True)
    targets = _block_index(translated)
    lists: dict[int, dict[int, BlockRef]] = {}
    for change in version_differences(before, after, []):
        if change.get("change") == "position":
            continue
        source = before if change["kind"] == "remove" else after
        target: Any = translated
        path: Path = []
        for key in change["path"]:
            if isinstance(source, list) and isinstance(key, int):
                rows = target if isinstance(target, list) else []
                if _block_list(source, path):
                    if id(source) not in lists:
                        lists[id(source)] = _links(source, rows, path, targets)
                    path, target = lists[id(source)].get(key, ([*path, key], None))
                else:
                    path = [*path, key]
                    target = rows[key] if key < len(rows) else None
                source = source[key]
            elif isinstance(source, dict) and isinstance(key, str):
                path = [*path, key]
                source = source.get(key)
                target = target.get(key) if isinstance(target, dict) else None
            else:
                target = None
                path = change["path"]
                break
        yield {**change, "path": path, "translated": target}


def _decimal_runs(value: Any) -> Iterator[tuple[str, str]]:
    """Compare decimal digits across scripts, leaving the editor's spelling intact."""
    if type(value) not in (str, int, float):
        return
    for match in re.finditer(r"\d+", str(value)):
        raw = match.group()
        key = raw if raw.isascii() else "".join(str(decimal(c)) for c in raw)
        yield key, raw


def retained_number_checks(
    old: dict[str, Any], new: dict[str, Any], translated: dict[str, Any],
    shared: tuple[str, ...] = (),
) -> Iterator[dict[str, Any]]:
    """Each field reports only numbers removed from its own source."""
    seen: set[tuple[str, str]] = set()

    def check(path, before, after, value):
        removed = {n for n, _ in _decimal_runs(before)} - {n for n, _ in _decimal_runs(after)}
        numbers = []
        for key, raw in _decimal_runs(value):
            if key in removed and (path, raw) not in seen:
                numbers.append(raw)
                seen.add((path, raw))
        if numbers:
            yield {
                "field": path, "before": before, "after": after,
                "translation": value, "numbers": numbers,
            }

    for path, text in repeated_weeks(old, new, translated, shared):
        # The duration is a single whole number. Avoid matching the zero in 16.0.
        current = new.get("minimum_weeks")
        if isinstance(current, float) and current.is_integer():
            current = int(current)
        yield from check(path, int(old["minimum_weeks"]), current, text)
    for change in translation_changes(old, new, translated, shared):
        if change["kind"] == "replace":
            yield from check(
                ".".join(map(str, change["path"])),
                change["old"], change["new"], change["translated"],
            )


def retained_numbers(
    old: dict[str, Any], new: dict[str, Any], translated: dict[str, Any],
    shared: tuple[str, ...] = (),
) -> list[str]:
    checks = retained_number_checks(old, new, translated, shared)
    return list(dict.fromkeys(item["field"] for item in checks))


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
        if (
            "title" not in names
            and isinstance(before.get("title"), str)
            and isinstance(after.get("title"), str)
            and before["title"] != after["title"]
        ):
            return False
        return same_translation_fields(before, after, names)

    # create_function belongs to the SQLite driver proxied by SQLAlchemy.
    sqlite_connection: Any = connection.connection
    sqlite_connection.create_function("mdhaps_same_fields", 4, same_fields)
    connection.info["translation_helpers"] = True


def with_translations(query: Select[Any]) -> Select[Any]:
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


async def translation_cells(session: AsyncSession) -> Select[Any]:
    """Select each active target with its source version and review state."""
    t = ContentTranslation
    sqlite = session.get_bind().dialect.name == "sqlite"
    if sqlite:
        await (await session.connection()).run_sync(_sqlite_helpers)

    equal: ColumnElement[bool]
    shared = await shared_schema(session)
    if sqlite:
        exclusions = {kind: json.dumps(names) for kind, names in shared.items()}
        ignored = case(exclusions, value=Content.content_type_id, else_="[]") if shared else "[]"
        equal = func.mdhaps_same_fields(ContentVersion.fields, Content.fields, ignored, t.fields)
    else:
        def project(column: Any) -> Any:
            if shared:
                cases = {kind: column.op("-")(cast(list(names), ARRAY(Text))) for kind, names in shared.items()}
                column = case(cases, value=Content.content_type_id, else_=column)
            return column

        # A changed plain title cannot be equivalent after stripping block
        # layout or IDs. Avoid walking both JSON trees for every language.
        # Compare JSONB strings directly (no collation/number coercion).
        title_a, title_b = ContentVersion.fields["title"], Content.fields["title"]
        inherited = [kind for kind, names in shared.items() if "title" in names]
        title_changed = and_(
            Content.content_type_id.not_in(inherited) if inherited else True,
            func.jsonb_typeof(title_a) == "string",
            func.jsonb_typeof(title_b) == "string",
            title_a != title_b,
        )
        equal = case(
            (ContentVersion.fields == Content.fields, True),
            (title_changed, False),
            else_=func.mdhaps_same_translation(project(ContentVersion.fields), project(Content.fields)),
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
