"""Dynamic read-only GraphQL schema generated from the content type registry.

The registry is read lazily for every GraphQL operation, but schema construction
is cached by a fingerprint of the registry. CRUD endpoints invalidate the
underlying type cache, so a new/changed type is visible without restarting the
API; direct database edits become visible within the registry TTL.
"""

import asyncio
import hashlib
import json
import re
import threading
import unicodedata
from collections import OrderedDict
from datetime import date, datetime
from types import SimpleNamespace
from typing import Any

import strawberry
from strawberry.extensions import (
    DisableIntrospection,
    MaxAliasesLimiter,
    MaxTokensLimiter,
    QueryDepthLimiter,
)
from strawberry.scalars import JSON
from strawberry.tools import create_type
from strawberry.types import Info
from strawberry.types.lazy_type import LazyType

from app.api.content import can_see_drafts, content_preview_token_allows
from app.core.logging import get_logger
from app.db.core_models import Content
from app.db.repositories.content import ContentRepository
from app.db.utils.json_filters import OPERATORS_BY_TYPE, ContentFieldFilter
from app.graphql import lazy_registry
from app.graphql.loaders import get_loaders
from app.services.localization import overlay_translation_fields

logger = get_logger(__name__)

MAX_DEPTH = 10
MAX_ALIASES = 15
MAX_TOKENS = 2000
SCHEMA_CACHE_SIZE = 16

SORTABLE_COLUMNS = {
    "created_at": Content.created_at,
    "published_at": Content.published_at,
    "updated_at": Content.updated_at,
    "slug": Content.slug,
}

FIELD_TYPE_MAP = {
    "text": str,
    "textarea": str,
    "richtext": str,
    "select": str,
    "image": str,
    "file": str,
    "relation": str,
    "number": float,
    "boolean": bool,
    "date": date,
    "datetime": datetime,
    "object": JSON,
    "array": JSON,
    "blocks": JSON,
}


@strawberry.input
class TextFieldFilter:
    """Operators for free-text content fields."""

    eq: str | None = None
    ne: str | None = None
    contains: str | None = None


@strawberry.input
class ExactStringFieldFilter:
    """Exact-match operators for string-valued references and choices."""

    eq: str | None = None


@strawberry.input
class NumberFieldFilter:
    """Numeric comparisons; values are GraphQL Float, not strings."""

    eq: float | None = None
    ne: float | None = None
    lt: float | None = None
    lte: float | None = None
    gt: float | None = None
    gte: float | None = None


@strawberry.input
class BooleanFieldFilter:
    """Boolean equality filter."""

    eq: bool | None = None


@strawberry.input
class DateFieldFilter:
    """Date equality and range comparisons."""

    eq: date | None = None
    lt: date | None = None
    lte: date | None = None
    gt: date | None = None
    gte: date | None = None


@strawberry.input
class DateTimeFieldFilter:
    """Datetime equality and range comparisons."""

    eq: datetime | None = None
    lt: datetime | None = None
    lte: datetime | None = None
    gt: datetime | None = None
    gte: datetime | None = None


FILTER_INPUT_BY_FIELD_TYPE = {
    "text": TextFieldFilter,
    "textarea": TextFieldFilter,
    "richtext": TextFieldFilter,
    "select": ExactStringFieldFilter,
    "image": ExactStringFieldFilter,
    "file": ExactStringFieldFilter,
    "relation": ExactStringFieldFilter,
    "number": NumberFieldFilter,
    "boolean": BooleanFieldFilter,
    "date": DateFieldFilter,
    "datetime": DateTimeFieldFilter,
}


@strawberry.type
class ContentType:
    """A content type as exposed to GraphQL clients."""

    name: str
    label: str


def health_resolver() -> str:
    """Liveness probe for the GraphQL endpoint itself."""
    return "ok"


async def content_types_resolver(info: Info) -> list[ContentType]:
    """All content types, including the ones enabled plugins add."""
    from app.api.content_types import with_plugin_types  # noqa: PLC0415 - avoids an import cycle

    context = info.context
    content_types = await with_plugin_types(context["session"], context["settings"])
    return [
        ContentType(name=type_definition["name"], label=type_definition["label"])
        for type_definition in content_types.values()
    ]


# WP1 compatibility export. The served root Query is generated dynamically;
# this static version is retained for imports and for tests that inspect the
# skeleton directly.
@strawberry.type
class Query:
    health: str = strawberry.field(resolver=health_resolver)
    content_types: list[ContentType] = strawberry.field(resolver=content_types_resolver)


def _ascii(value: str) -> str:
    return unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")


def _words(value: str) -> list[str]:
    return [part for part in re.split(r"[^0-9A-Za-z]+", _ascii(value)) if part]


def _suffix(value: str) -> str:
    return hashlib.sha1(value.encode("utf-8")).hexdigest()[:8]


def camel_name(value: str, fallback: str = "field") -> str:
    """Best-effort deterministic camelCase GraphQL name for an arbitrary key."""
    parts = _words(value)
    if not parts:
        return fallback
    first = parts[0]
    name = first[:1].lower() + first[1:]
    name += "".join(part[:1].upper() + part[1:] for part in parts[1:])
    name = re.sub(r"[^0-9A-Za-z_]", "", name)
    if not name:
        name = fallback
    if name[0].isdigit():
        name = f"_{name}"
    return name


def pascal_name(value: str, fallback: str = "Content") -> str:
    """Best-effort deterministic PascalCase GraphQL type name."""
    parts = _words(value)
    name = "".join(part[:1].upper() + part[1:] for part in parts)
    name = re.sub(r"[^0-9A-Za-z_]", "", name)
    if not name:
        name = fallback
    if name[0].isdigit():
        name = f"Type{name}"
    return name


# GraphQL names of the system/base fields present on every content object type.
# User-declared fields colliding with these (a type can legally declare a field
# named `slug`, `meta` or `created_at` -> camelCase `createdAt`) must not
# overwrite the system field: they are allocated a deterministic suffixed name
# by the same mechanism as collisions between user fields.
SYSTEM_FIELD_NAMES = {
    "id",
    "contentTypeId",
    "slug",
    "status",
    "version",
    "fieldsJson",
    "meta",
    "translationMeta",
    "publishedAt",
    "publishAt",
    "unpublishAt",
    "createdAt",
    "updatedAt",
    "createdBy",
    "updatedBy",
}


def allocate_content_field_names(fields: list[dict[str, Any]]) -> dict[str, str]:
    """Map raw field keys to collision-free GraphQL names deterministically.

    Collision-free both between user fields and against SYSTEM_FIELD_NAMES:
    a user field whose camelCase name is taken gets `{base}_{suffix(raw)}`
    (sha1 of the raw key, stable across schema rebuilds), so the data stays
    reachable under the suffixed name instead of breaking the whole schema.
    """
    names = sorted(str(field.get("name", "")) for field in fields if field.get("name"))
    used: set[str] = set(SYSTEM_FIELD_NAMES)
    allocated: dict[str, str] = {}
    for raw in names:
        base = camel_name(raw)
        candidate = base
        if candidate in used:
            candidate = f"{base}_{_suffix(raw)}"
        while candidate in used:
            candidate = f"{candidate}x"
        used.add(candidate)
        allocated[raw] = candidate
    return allocated


def allocate_type_names(type_names: list[str]) -> dict[str, str]:
    """Collision-free object type names; each type also reserves its List type."""
    reserved = {
        "Query",
        "ContentType",
        "String",
        "Float",
        "Boolean",
        "Int",
        "ID",
        "Date",
        "DateTime",
        "JSON",
        "TextFieldFilter",
        "ExactStringFieldFilter",
        "NumberFieldFilter",
        "BooleanFieldFilter",
        "DateFieldFilter",
        "DateTimeFieldFilter",
    }
    used = set(reserved)
    allocated: dict[str, str] = {}
    for machine_name in sorted(type_names):
        base = pascal_name(machine_name)
        candidate = base
        if (
            candidate in used
            or f"{candidate}List" in used
            or f"{candidate}Filter" in used
        ):
            candidate = f"{base}{_suffix(machine_name).capitalize()}"
        while (
            candidate in used
            or f"{candidate}List" in used
            or f"{candidate}Filter" in used
        ):
            candidate = f"{candidate}X"
        used.add(candidate)
        used.add(f"{candidate}List")
        used.add(f"{candidate}Filter")
        allocated[machine_name] = candidate
    return allocated


def allocate_query_stems(type_names: list[str]) -> dict[str, str]:
    """Collision-free query stems; each stem reserves both stem and stemList."""
    used = {"health", "contentTypes"}
    allocated: dict[str, str] = {}
    for machine_name in sorted(type_names):
        base = camel_name(machine_name, fallback="content")
        candidate = base
        if candidate in used or f"{candidate}List" in used:
            candidate = f"{base}{_suffix(machine_name)}"
        while candidate in used or f"{candidate}List" in used:
            candidate = f"{candidate}x"
        used.add(candidate)
        used.add(f"{candidate}List")
        allocated[machine_name] = candidate
    return allocated


class ContentView:
    """A content row plus its resolved presentation state for one request.

    Attribute access delegates to the underlying SQLAlchemy row, while
    `fields` is the already-merged overlay (or the untouched original when
    no usable translation exists), so every scalar/relation resolver reads
    localized values transparently. `meta` deliberately stays the original:
    the theme overlays only fields, and the translation's meta is exposed
    separately as `translationMeta` instead of inventing a merge semantics.
    `locale` carries the effective locale down into nested relation objects
    (transitive localization: a page is rendered in one language).
    """

    def __init__(
        self,
        content: Content,
        *,
        fields: dict[str, Any],
        locale: str | None,
        translation_meta: dict[str, Any] | None,
    ):
        self._content = content
        self.fields = fields
        self.locale = locale
        self.translation_meta = translation_meta

    def __getattr__(self, name: str):
        return getattr(self._content, name)


async def wrap_content(
    info: Info,
    content: Content,
    locale_code: str | None,
    *,
    full_translation_visibility: bool,
) -> ContentView:
    """Apply the server-side translation overlay for one content row.

    Visibility mirrors the REST translation endpoint: anonymous callers get
    the overlay only when the translation is published AND its locale is
    active; privileged callers (contributor+/read:content/draftToken, decided
    by the caller) see every status and inactive locales. An unknown locale,
    a missing translation or an invisible one all mean the same thing — the
    untouched original, never an error: a missing translation must not take
    the page down, and an unknown locale is indistinguishable from "no
    translation exists" without leaking which locales exist.
    """
    fields = content.fields or {}
    translation_meta = None
    if locale_code:
        row = await get_loaders(info.context).translations.load((content.id, locale_code))
        if row is not None and (
            full_translation_visibility or (row.status == "published" and row.locale_active)
        ):
            fields = overlay_translation_fields(content.fields or {}, row.fields)
            translation_meta = row.meta
    return ContentView(
        content,
        fields=fields,
        locale=locale_code,
        translation_meta=translation_meta,
    )


def make_relation_resolver(field_name: str, relation_type: str):
    """Resolve a relation field (stored as the target slug) to the object.

    The target is batched through the request-scoped content loader. The same
    visibility rules as for top-level content apply: anonymous callers never
    see a non-published target — the field resolves to null (documented
    behaviour; leaking the draft's existence via an error would be worse).
    Locale is transitive: nested objects inherit the parent's effective
    locale unless the field is queried with an explicit locale argument.
    """
    async def resolve(root, info: Info, locale: str | None = None):
        value = (root.fields or {}).get(field_name)
        if not isinstance(value, str) or not value:
            return None
        target = await get_loaders(info.context).content.load((relation_type, value))
        if target is None:
            return None
        privileged = _visibility_allows_all(info)
        if target.status != "published" and not privileged:
            return None
        effective_locale = locale if locale is not None else getattr(root, "locale", None)
        return await wrap_content(
            info,
            target,
            effective_locale,
            full_translation_visibility=privileged,
        )

    resolve.__name__ = f"resolve_relation_{_suffix(field_name)}"
    return resolve


def _attribute_field(graphql_name: str, attribute: str, graphql_type: Any):
    def resolve(root):
        return getattr(root, attribute)

    resolve.__name__ = f"resolve_{attribute}"
    return strawberry.field(resolve, name=graphql_name, graphql_type=graphql_type)


def _parse_date_value(value: Any) -> date | None:
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def _parse_datetime_value(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        return value
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def _content_field_resolver(field_name: str, field_type: str):
    """Typed scalar access to one key of the (possibly overlaid) fields.

    The GraphQL type contract dominates: a value that does not match the
    declared scalar type resolves to null rather than erroring the field at
    serialization time (an overlaid translation can legitimately carry types
    the original did not — the overlay is type-agnostic, exactly like the
    theme). The untyped escape hatch `fieldsJson` always carries the exact
    merged document.
    """
    def resolve(root):
        value = (root.fields or {}).get(field_name)
        if value is None:
            return None
        if field_type == "date":
            return _parse_date_value(value)
        if field_type == "datetime":
            return _parse_datetime_value(value)
        if field_type == "number":
            if isinstance(value, bool) or not isinstance(value, int | float):
                return None
            return float(value)
        if field_type == "boolean":
            return value if isinstance(value, bool) else None
        if field_type == "object":
            return value if isinstance(value, dict) else None
        if field_type in {"array", "blocks"}:
            return value if isinstance(value, list) else None
        # string-valued types (text/textarea/richtext/select/image/file/relation)
        return value if isinstance(value, str) else None

    resolve.__name__ = f"resolve_field_{_suffix(field_name)}"
    return resolve


def _fields_json_resolver(root):
    return root.fields or {}


def _visibility_allows_all(info: Info) -> bool:
    return can_see_drafts(info.context.get("principal"))


def _validate_pagination(page: int, limit: int) -> None:
    if page < 1:
        raise ValueError("page must be greater than or equal to 1")
    if limit < 1 or limit > 1000:
        raise ValueError("limit must be between 1 and 1000")


def _parse_sort(sort: str | None) -> tuple[str, bool]:
    value = sort or "-created_at"
    descending = value.startswith("-")
    column = value[1:] if descending else value
    if column not in SORTABLE_COLUMNS:
        allowed = ", ".join(sorted(SORTABLE_COLUMNS))
        raise ValueError(f"sort must be one of {allowed}, optionally prefixed with '-'")
    return column, descending


def _validate_status(value: str | None) -> str | None:
    if value is not None and value not in {"draft", "published"}:
        raise ValueError("status must be 'draft' or 'published'")
    return value


FILTER_OPERATOR_ORDER = ("eq", "ne", "contains", "lt", "lte", "gt", "gte")


def collect_field_filters(
    where: Any,
    field_definitions: list[dict[str, Any]],
) -> list[ContentFieldFilter]:
    """Convert a generated input object into whitelisted typed filter tuples.

    The input object cannot contain undeclared keys because it is generated
    from field_definitions; iterating the definitions here is a second whitelist
    layer rather than trusting client-supplied member names.
    """
    if where is None:
        return []

    graphql_names = allocate_content_field_names(field_definitions)
    collected: list[ContentFieldFilter] = []
    for field_definition in field_definitions:
        raw_name = field_definition.get("name")
        field_type = field_definition.get("type")
        if not raw_name or field_type not in FILTER_INPUT_BY_FIELD_TYPE:
            continue
        operators = getattr(where, graphql_names[raw_name], None)
        if operators is None:
            continue
        for operator in FILTER_OPERATOR_ORDER:
            if operator not in OPERATORS_BY_TYPE[field_type]:
                continue
            value = getattr(operators, operator, None)
            if value is not None:
                collected.append(
                    ContentFieldFilter(
                        name=raw_name,
                        field_type=field_type,
                        operator=operator,
                        value=value,
                    )
                )
    return collected


def make_item_resolver(machine_name: str):
    async def resolve(
        info: Info,
        slug: str,
        draft_token: str | None = None,
        locale: str | None = None,
    ):
        context = info.context
        repository = ContentRepository(context["session"])
        content = await repository.get_by_slug(machine_name, slug)
        if content is None:
            return None

        privileged = _visibility_allows_all(info)
        preview_allowed = False
        if content.status != "published" and not privileged:
            preview_allowed = bool(
                draft_token
                and content_preview_token_allows(
                    draft_token,
                    content,
                    context["settings"],
                    allow_revision=False,
                )
            )
            if not preview_allowed:
                return None
        # A valid preview token for exactly this content grants the REST
        # translation endpoint full translation visibility for it; the same
        # rule is applied to its overlay here (this item only, not relations).
        return await wrap_content(
            info,
            content,
            locale,
            full_translation_visibility=privileged or preview_allowed,
        )

    resolve.__name__ = f"resolve_item_{camel_name(machine_name, fallback='content')}_{_suffix(machine_name)}"
    return resolve


async def _resolve_list(
    info: Info,
    machine_name: str,
    field_definitions: list[dict[str, Any]],
    page: int,
    limit: int,
    sort: str | None,
    status: str | None,
    where: Any = None,
    locale: str | None = None,
):
    _validate_pagination(page, limit)
    sort_column, descending = _parse_sort(sort)
    requested_status = _validate_status(status)
    field_filters = collect_field_filters(where, field_definitions)

    effective_status = requested_status
    if not _visibility_allows_all(info):
        effective_status = "published"

    repository = ContentRepository(info.context["session"])
    skip = (page - 1) * limit
    items = await repository.get_by_type(
        machine_name,
        status=effective_status,
        skip=skip,
        limit=limit,
        sort_by=sort_column,
        descending=descending,
        field_filters=field_filters,
    )
    total = await repository.count_by_type(
        machine_name,
        status=effective_status,
        field_filters=field_filters,
    )
    privileged = _visibility_allows_all(info)
    wrapped = await asyncio.gather(
        *(
            wrap_content(info, item, locale, full_translation_visibility=privileged)
            for item in items
        )
    )
    return SimpleNamespace(
        items=list(wrapped),
        total=total,
        page=page,
        limit=limit,
        pages=(total + limit - 1) // limit if total > 0 else 0,
    )


def make_list_resolver(machine_name: str, field_definitions: list[dict[str, Any]], filter_type: type | None):
    """Make a list resolver, exposing `where` only when the type has filters."""
    resolver_name = f"resolve_list_{camel_name(machine_name, fallback='content')}_{_suffix(machine_name)}"

    if filter_type is None:
        async def resolve_without_filters(
            info: Info,
            page: int = 1,
            limit: int = 10,
            sort: str | None = None,
            status: str | None = None,
            locale: str | None = None,
        ):
            return await _resolve_list(
                info, machine_name, field_definitions, page, limit, sort, status, locale=locale
            )

        resolve_without_filters.__name__ = resolver_name
        return resolve_without_filters

    async def resolve_with_filters(
        info: Info,
        page: int = 1,
        limit: int = 10,
        sort: str | None = None,
        status: str | None = None,
        locale: str | None = None,
        where=None,
    ):
        return await _resolve_list(
            info, machine_name, field_definitions, page, limit, sort, status, where, locale
        )

    # The concrete input type exists only after the registry snapshot is read,
    # so the annotation is attached before strawberry inspects the resolver.
    resolve_with_filters.__annotations__["where"] = filter_type | None
    resolve_with_filters.__name__ = resolver_name
    return resolve_with_filters


def _base_query_fields() -> list[Any]:
    return [
        strawberry.field(health_resolver, name="health", graphql_type=str),
        strawberry.field(content_types_resolver, name="contentTypes", graphql_type=list[ContentType]),
    ]


def _translation_meta_resolver(root):
    return getattr(root, "translation_meta", None)


_translation_meta_resolver.__name__ = "resolve_translation_meta"


def _content_object_type(
    machine_name: str,
    definition: dict[str, Any],
    type_name: str,
    type_names: dict[str, str],
    valid_relation_targets: set[str],
) -> type:
    fields = [
        _attribute_field("id", "id", str),
        _attribute_field("contentTypeId", "content_type_id", str),
        _attribute_field("slug", "slug", str),
        _attribute_field("status", "status", str),
        _attribute_field("version", "version", int),
        strawberry.field(_fields_json_resolver, name="fieldsJson", graphql_type=JSON),
        _attribute_field("meta", "meta", JSON | None),
        strawberry.field(_translation_meta_resolver, name="translationMeta", graphql_type=JSON | None),
        _attribute_field("publishedAt", "published_at", datetime | None),
        _attribute_field("publishAt", "publish_at", datetime | None),
        _attribute_field("unpublishAt", "unpublish_at", datetime | None),
        _attribute_field("createdAt", "created_at", datetime),
        _attribute_field("updatedAt", "updated_at", datetime),
        _attribute_field("createdBy", "created_by", str),
        _attribute_field("updatedBy", "updated_by", str),
    ]

    definitions = definition.get("fields", [])
    graphql_names = allocate_content_field_names(definitions)
    for field_definition in definitions:
        raw_name = field_definition.get("name")
        field_type = field_definition.get("type")
        if not raw_name or field_type not in FIELD_TYPE_MAP:
            continue

        relation_type = field_definition.get("relation_type")
        if field_type == "relation" and relation_type in valid_relation_targets:
            # Object-typed relation. Always nullable: even a `required`
            # relation can dangle (target deleted) or be invisible (draft to
            # anonymous), and null is the only honest answer in both cases.
            # The reference is lazy because content types can reference each
            # other in cycles; it resolves to the concrete generated type in
            # the lazy_registry module when the schema is constructed.
            fields.append(
                strawberry.field(
                    make_relation_resolver(raw_name, relation_type),
                    name=graphql_names[raw_name],
                    graphql_type=LazyType(type_names[relation_type], lazy_registry.__name__) | None,
                    description=field_definition.get("label"),
                )
            )
            continue
        # Untyped relations (no relation_type or a target outside the
        # registry) stay raw slugs: a slug alone does not identify content
        # across types — slugs are only unique per type — so there is nothing
        # type-safe the schema could resolve them to.
        scalar = FIELD_TYPE_MAP[field_type]
        # `required` is a write-time invariant enforced by REST validation, so
        # it is represented as non-null in the read schema. Legacy rows that
        # predate a required field violate that contract and produce a normal
        # GraphQL non-null error rather than silently changing type shape.
        graphql_type = scalar if field_definition.get("required") else scalar | None
        fields.append(
            strawberry.field(
                _content_field_resolver(raw_name, field_type),
                name=graphql_names[raw_name],
                graphql_type=graphql_type,
                description=field_definition.get("label"),
            )
        )

    return create_type(
        type_name,
        fields,
        description=definition.get("description") or definition.get("label"),
    )


def _filter_input_type(definition: dict[str, Any], type_name: str) -> type | None:
    """Generate the per-content-type `where` input for filterable fields."""
    field_definitions = definition.get("fields", [])
    graphql_names = allocate_content_field_names(field_definitions)
    fields = []
    for field_definition in field_definitions:
        raw_name = field_definition.get("name")
        field_type = field_definition.get("type")
        input_type = FILTER_INPUT_BY_FIELD_TYPE.get(field_type)
        if not raw_name or input_type is None:
            continue
        fields.append(
            strawberry.field(
                name=graphql_names[raw_name],
                graphql_type=input_type | None,
                default=None,
                description=f"Filters for {field_definition.get('label') or raw_name}.",
            )
        )

    if not fields:
        return None
    return create_type(
        f"{type_name}Filter",
        fields,
        is_input=True,
        description=f"Field filters for {definition.get('label', type_name)}.",
    )


def _list_object_type(object_type: type, type_name: str) -> type:
    return create_type(
        f"{type_name}List",
        [
            strawberry.field(name="items", graphql_type=list[object_type]),
            strawberry.field(name="total", graphql_type=int),
            strawberry.field(name="page", graphql_type=int),
            strawberry.field(name="limit", graphql_type=int),
            strawberry.field(name="pages", graphql_type=int),
        ],
    )


# Serializes lazy-registry registration plus schema construction: LazyType
# resolution reads module attributes during the Schema constructor, so two
# concurrent builds (possible with threaded test clients) must not interleave.
_build_lock = threading.Lock()


def build_schema(type_definitions: dict[str, dict[str, Any]], *, development: bool) -> strawberry.Schema:
    """Build a concrete strawberry schema for one registry snapshot."""
    machine_names = sorted(type_definitions)
    type_names = allocate_type_names(machine_names)
    query_stems = allocate_query_stems(machine_names)

    with _build_lock:
        # Per-type isolation, fixed-point: a type whose generation raises is
        # excluded from the schema (its queries disappear, everything else —
        # health/contentTypes and all other types — keeps working). Types whose
        # relations point at an excluded type are rebuilt with that relation
        # demoted to the raw slug String, so one broken type can never take the
        # endpoint down. Normally the first pass succeeds and no rebuild happens.
        failed: set[str] = set()
        valid_targets = set(machine_names)
        object_types: dict[str, type] = {}
        while True:
            object_types = {}
            new_failures: set[str] = set()
            for machine_name in machine_names:
                if machine_name in failed:
                    continue
                try:
                    object_types[machine_name] = _content_object_type(
                        machine_name,
                        type_definitions[machine_name],
                        type_names[machine_name],
                        type_names,
                        valid_targets,
                    )
                    # The list/filter wrappers share the type's fate: if they
                    # raise, the whole type is treated as failed.
                    _list_object_type(object_types[machine_name], type_names[machine_name])
                    _filter_input_type(type_definitions[machine_name], type_names[machine_name])
                except Exception as exc:  # noqa: BLE001 - isolation is the point
                    object_types.pop(machine_name, None)
                    new_failures.add(machine_name)
                    logger.warning(
                        "GraphQL type generation failed; type excluded from schema",
                        content_type=machine_name,
                        error=str(exc),
                    )
            failed |= new_failures
            shrunk = set(machine_names) - failed
            if not new_failures or shrunk == valid_targets:
                valid_targets = shrunk
                break
            valid_targets = shrunk

        query_fields = _base_query_fields()
        for machine_name in machine_names:
            if machine_name not in object_types:
                continue
            definition = type_definitions[machine_name]
            object_type = object_types[machine_name]
            list_type = _list_object_type(object_type, type_names[machine_name])
            filter_type = _filter_input_type(definition, type_names[machine_name])
            stem = query_stems[machine_name]
            query_fields.append(
                strawberry.field(
                    make_item_resolver(machine_name),
                    name=stem,
                    graphql_type=object_type | None,
                    description=f"Get one {definition.get('label', machine_name)} by slug.",
                )
            )
            query_fields.append(
                strawberry.field(
                    make_list_resolver(machine_name, definition.get("fields", []), filter_type),
                    name=f"{stem}List",
                    graphql_type=list_type,
                    description=f"List {definition.get('label', machine_name)} items.",
                )
            )

        # Register every generated object type for LazyType resolution BEFORE
        # constructing the schema: resolution happens synchronously inside the
        # constructor. Attributes left over from older snapshots are removed
        # first — they must never resolve for types this build excluded.
        # Already-built schemas are unaffected: they hold direct references,
        # not live lookups.
        for attribute in list(vars(lazy_registry)):
            if not attribute.startswith("__"):
                delattr(lazy_registry, attribute)
        for machine_name, object_type in object_types.items():
            setattr(lazy_registry, type_names[machine_name], object_type)

        extensions = [
            lambda: QueryDepthLimiter(max_depth=MAX_DEPTH),
            lambda: MaxAliasesLimiter(max_alias_count=MAX_ALIASES),
            lambda: MaxTokensLimiter(max_token_count=MAX_TOKENS),
        ]
        if not development:
            extensions.append(DisableIntrospection)

        query_type = create_type("Query", query_fields)
        return strawberry.Schema(query=query_type, extensions=extensions)


def registry_fingerprint(type_definitions: dict[str, dict[str, Any]]) -> str:
    """Stable fingerprint of the schema-relevant registry snapshot."""
    encoded = json.dumps(type_definitions, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


_schema_cache: OrderedDict[tuple[str, bool], strawberry.Schema] = OrderedDict()
# threading, not asyncio: a module-level asyncio.Lock is bound to the event
# loop that first waits on it and breaks under multiple loops (threaded test
# clients, uvicorn workers). The build inside is synchronous and CPU-bound
# anyway, so a threading lock costs nothing extra; the async part — reading
# the registry — happens before the lock is taken.
_schema_cache_lock = threading.Lock()


async def get_current_schema(session, settings, *, development: bool) -> strawberry.Schema:
    """Schema for the current registry, rebuilding only when its fingerprint changes."""
    from app.api.content_types import with_plugin_types  # noqa: PLC0415 - avoids an import cycle

    type_definitions = await with_plugin_types(session, settings)
    fingerprint = registry_fingerprint(type_definitions)
    key = (fingerprint, development)

    # Fast path and rebuild share one lock: without it a concurrent eviction
    # (popitem at capacity) between get() and move_to_end() would make the
    # latter raise KeyError. The critical section is two dict operations in
    # the common case, so the lock is effectively free.
    with _schema_cache_lock:
        cached = _schema_cache.get(key)
        if cached is not None:
            _schema_cache.move_to_end(key)
            return cached
        schema = build_schema(type_definitions, development=development)
        _schema_cache[key] = schema
        _schema_cache.move_to_end(key)
        while len(_schema_cache) > SCHEMA_CACHE_SIZE:
            _schema_cache.popitem(last=False)
        return schema


class HotSwappableSchema:
    """Small duck-typed facade used by strawberry's FastAPI router.

    Each operation resolves the concrete immutable schema once, then delegates
    execution to it. Concurrent requests therefore never observe a schema object
    being mutated under them; a type change simply makes later operations bind
    to the newly built immutable schema.
    """

    def __init__(self, *, development: bool):
        self.development = development

    async def _schema(self, context_value: Any) -> strawberry.Schema:
        return await get_current_schema(
            context_value["session"],
            context_value["settings"],
            development=self.development,
        )

    async def execute(
        self,
        query: str | None,
        variable_values: dict[str, Any] | None = None,
        context_value: Any | None = None,
        root_value: Any | None = None,
        operation_name: str | None = None,
        allowed_operation_types=None,
        operation_extensions: dict[str, Any] | None = None,
    ):
        schema = await self._schema(context_value)
        return await schema.execute(
            query,
            variable_values=variable_values,
            context_value=context_value,
            root_value=root_value,
            operation_name=operation_name,
            allowed_operation_types=allowed_operation_types,
            operation_extensions=operation_extensions,
        )

    async def stream(
        self,
        query: str | None,
        variable_values: dict[str, Any] | None = None,
        context_value: Any | None = None,
        root_value: Any | None = None,
        operation_name: str | None = None,
        operation_extensions: dict[str, Any] | None = None,
        allowed_operation_types=None,
    ):
        schema = await self._schema(context_value)
        return await schema.stream(
            query,
            variable_values=variable_values,
            context_value=context_value,
            root_value=root_value,
            operation_name=operation_name,
            operation_extensions=operation_extensions,
            allowed_operation_types=allowed_operation_types,
        )


def clear_schema_cache() -> None:
    """Drop cached generated schemas (tests and maintenance hooks)."""
    _schema_cache.clear()
