"""Stored content types, legacy import and field validation.

The database is the runtime source of truth. config/content-types.json is only
an import format from installations that predate the content_types table.
"""

import copy
import json
import time
import weakref
from datetime import date as date_type
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated, Any, Literal, Optional
from uuid import UUID, uuid4

from pydantic import (
    AliasChoices,
    BaseModel,
    ConfigDict,
    Field,
    TypeAdapter,
    ValidationError,
    model_validator,
)
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from typing_extensions import TypedDict

from app.config import Settings
from app.core.logging import get_logger
from app.db.models.content_type import ContentType
from app.services.block_identity import BLOCK_ID, block_id_errors

logger = get_logger(__name__)

CACHE_TTL_SECONDS = 5.0
POST_ID = "00000000-0000-4000-8000-000000000001"
PAGE_ID = "00000000-0000-4000-8000-000000000002"
COMPOSITE_TYPES = frozenset({"object", "array", "blocks"})
MAX_COMPOSITE_DEPTH = 4
MAX_CONTAINER_DEPTH = 2
CONTAINER_BLOCKS = frozenset(
    {
        "container",
        "stats",
        "pricing",
        "faq",
        "steps",
        "quote",
        "text",
        "features",
        "gallery",
        "cta",
    }
)


def _validate_options(name: str, options: list[str] | None) -> None:
    if not options:
        raise ValueError(f"select field '{name}' must define non-empty options")
    if any(not option for option in options):
        raise ValueError(f"select field '{name}' options must be non-empty strings")
    if len(set(options)) != len(options):
        raise ValueError(f"select field '{name}' options must be unique")


def validate_field_definitions(fields: list["FieldDefinition"], depth: int = 0) -> None:
    """Validate invariants of a type definition accepted through the write API.

    Reads intentionally do not revalidate rows already stored in older versions.
    """
    names = [field.name for field in fields]
    if len(set(names)) != len(names):
        raise ValueError("field names must be unique")

    for field in fields:
        if depth or field.type in COMPOSITE_TYPES:
            if "." in field.name or not field.name.strip():
                raise ValueError(f"invalid field path segment '{field.name}'")
        if depth and field.shared:
            raise ValueError("shared fields must be top-level")
        if depth and field.source:
            raise ValueError("plugin ownership is only defined on top-level fields")
        if field.type == "select":
            _validate_options(field.name, field.options)

        for kind, attribute in (("object", "children"), ("array", "item"), ("blocks", "block_types")):
            if (field.type == kind) != (getattr(field, attribute) is not None):
                raise ValueError(f"'{field.name}': {attribute} is required for {kind} fields only")
        if field.max_items is not None and field.type not in {"array", "blocks"}:
            raise ValueError(f"'{field.name}': maxItems is only valid on array and blocks fields")
        if field.type in COMPOSITE_TYPES and depth >= MAX_COMPOSITE_DEPTH:
            raise ValueError(f"at most {MAX_COMPOSITE_DEPTH} composite levels are allowed")
        if field.children:
            validate_field_definitions(field.children, depth + 1)
        elif field.item:
            if field.item.children:
                validate_field_definitions(field.item.children, depth + 1)
            elif field.item.type == "select":
                _validate_options(field.name, field.item.options)
        elif field.block_types:
            if len({block.name for block in field.block_types}) != len(field.block_types):
                raise ValueError(f"'{field.name}': block names must be unique")
            for block in field.block_types:
                if any(child.name == "type" for child in block.children):
                    raise ValueError(f"block '{block.name}': 'type' is reserved for the block name")
                if any(child.name == "_design" for child in block.children):
                    raise ValueError(f"block '{block.name}': '_design' is reserved for formatting")
                if any(child.name == BLOCK_ID for child in block.children):
                    raise ValueError(f"block '{block.name}': '{BLOCK_ID}' is reserved for block identity")
                validate_field_definitions(block.children, depth + 1)

        # A malformed nested default would otherwise break every new entry.
        if field.default is not None and (depth or field.type in COMPOSITE_TYPES):
            _, errors = validate_content_fields(
                {"fields": [field.model_dump(by_alias=True)]}, {field.name: field.default}
            )
            if errors:
                raise ValueError(f"invalid default for '{errors[0]['field']}': {errors[0]['message']}")


class ArrayItem(BaseModel):
    """An array element has no field name of its own."""

    type: Literal[
        "object", "text", "textarea", "richtext", "number", "boolean",
        "date", "datetime", "image", "file", "select", "relation",
    ] = "object"
    children: list["FieldDefinition"] | None = Field(default=None, min_length=1)
    options: list[str] | None = None
    relation_type: str | None = None

    @model_validator(mode="after")
    def validate_item(self):
        if (self.type == "object") != (self.children is not None):
            raise ValueError("array children are required for object elements only")
        if self.options is not None and self.type != "select":
            raise ValueError("array element options are only valid for select")
        if self.relation_type is not None and self.type != "relation":
            raise ValueError("array element relation_type is only valid for relation")
        return self


class BlockType(BaseModel):
    """The block name is the discriminator stored as 'type' on each instance."""

    name: str = Field(min_length=1, max_length=100, pattern="^[a-z][a-z0-9_]*$")
    label: str = Field(min_length=1, max_length=200)
    children: list["FieldDefinition"] = Field(min_length=1)


class FieldDefinition(BaseModel):
    """Schema for a field definition"""
    name: str = Field(..., min_length=1, max_length=100)
    type: str = Field(..., pattern="^(text|textarea|richtext|number|boolean|date|datetime|image|file|select|relation|object|array|blocks)$")
    label: str = Field(..., min_length=1, max_length=200)
    required: bool = False
    default: Optional[Any] = None
    options: Optional[list[str]] = None  # For select type
    relation_type: Optional[str] = None  # For relation type
    shared: bool | None = None  # A top-level value inherited from the source in every locale
    placeholder: Optional[str] = None
    help_text: Optional[str] = None
    children: list["FieldDefinition"] | None = Field(default=None, min_length=1)
    item: ArrayItem | None = None
    block_types: list[BlockType] | None = Field(default=None, min_length=1)
    max_items: int | None = Field(
        default=None, ge=1, strict=True,
        validation_alias=AliasChoices("maxItems", "max_items"), serialization_alias="maxItems",
    )
    # Slug of the plugin that adds this field (read-only in the admin)
    source: Optional[str] = None


def validate_page_containers(fields: list[FieldDefinition], depth: int = 0) -> None:
    """Page containers are real nested blocks. Other content types own their own variants."""
    blocks = next((field for field in fields if field.name == "blocks"), None)
    if depth and (not blocks or blocks.type != "blocks" or not blocks.required):
        raise ValueError("A page container needs a required 'blocks' field of type blocks")
    if not blocks or blocks.type != "blocks":
        return
    for variant in blocks.block_types or []:
        if depth and variant.name not in CONTAINER_BLOCKS:
            raise ValueError(f"Block '{variant.name}' is not supported inside a page container")
        if variant.name == "container":
            if depth >= MAX_CONTAINER_DEPTH:
                raise ValueError(
                    f"At most {MAX_CONTAINER_DEPTH} nested page containers are allowed"
                )
            validate_page_containers(variant.children, depth + 1)


class ContentTypeCreate(BaseModel):
    """Schema for creating a content type"""
    name: str = Field(..., min_length=1, max_length=100, pattern="^[a-z][a-z0-9_]*$")
    label: str = Field(..., min_length=1, max_length=200)
    description: Optional[str] = None
    icon: Optional[str] = None
    fields: list[FieldDefinition] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_schema(self):
        validate_field_definitions(self.fields)
        if self.name == "page":
            validate_page_containers(self.fields)
        return self


class ContentTypeUpdate(BaseModel):
    """Schema for updating a content type"""
    label: Optional[str] = Field(None, min_length=1, max_length=200)
    description: Optional[str] = None
    icon: Optional[str] = None
    fields: Optional[list[FieldDefinition]] = None

    @model_validator(mode="after")
    def validate_schema(self):
        if self.fields is not None:
            validate_field_definitions(self.fields)
        return self


class ContentTypeResponse(BaseModel):
    """Schema for content type response"""
    id: str
    name: str
    label: str
    description: Optional[str]
    icon: Optional[str]
    fields: list[FieldDefinition]
    created_at: str
    updated_at: str
    # Slug of the plugin that provides the whole type (read-only in the admin)
    source: Optional[str] = None


def default_content_types() -> dict[str, dict[str, Any]]:
    """Built-in types, also seeded by migration 007."""
    return {
        "post": {
            "id": POST_ID,
            "name": "post",
            "label": "Post",
            "description": "Blog posts and articles",
            "icon": "\U0001F4DD",
            "fields": [
                {"name": "title", "type": "text", "label": "Title", "required": True},
                {"name": "excerpt", "type": "textarea", "label": "Excerpt", "required": False},
                {"name": "body", "type": "richtext", "label": "Content", "required": True},
                {"name": "featured_image", "type": "image", "label": "Featured Image", "required": False},
                {"name": "author", "type": "text", "label": "Author", "required": False},
                {"name": "tags", "type": "text", "label": "Tags (comma-separated)", "required": False},
            ],
        },
        "page": {
            "id": PAGE_ID,
            "name": "page",
            "label": "Page",
            "description": "Static pages",
            "icon": "\U0001F4C4",
            "fields": [
                {"name": "title", "type": "text", "label": "Title", "required": True},
                {"name": "body", "type": "richtext", "label": "Content", "required": True},
                {"name": "meta_description", "type": "textarea", "label": "Meta Description", "required": False},
            ],
        },
    }


# Both collections are keyed by the SQLAlchemy sync engine behind the session.
# Tests replace that engine for every fresh database, so no type can leak from
# one test database into another even when a test finishes within the TTL.
_store_cache: weakref.WeakKeyDictionary[Any, tuple[float, dict[str, dict[str, Any]]]] = weakref.WeakKeyDictionary()
_initialized_engines: weakref.WeakSet[Any] = weakref.WeakSet()


def clear_content_type_caches() -> None:
    """Drop all in-memory type caches (tests and maintenance hooks)."""
    _store_cache.clear()
    _initialized_engines.clear()


def _cache_key(session: AsyncSession) -> Any:
    try:
        return session.get_bind()
    except Exception:  # pragma: no cover - AsyncSession normally always has a bind
        return session


def invalidate_content_type_cache(session: AsyncSession) -> None:
    """Invalidate this database's stored-type cache after a CRUD mutation."""
    _store_cache.pop(_cache_key(session), None)


def get_content_types_file(settings: Settings) -> Path:
    """Path of the legacy import file; the runtime never writes it."""
    return settings.config_dir / "content-types.json"


def load_legacy_content_types(settings: Settings) -> dict[str, Any]:
    """Read the legacy JSON object, tolerating a missing or malformed file."""
    file_path = get_content_types_file(settings)
    if not file_path.exists():
        return {}
    try:
        with open(file_path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, json.JSONDecodeError) as e:
        logger.warning("Legacy content-types file could not be read", path=str(file_path), error=str(e))
        return {}
    if not isinstance(data, dict):
        logger.warning("Legacy content-types file is not a JSON object", path=str(file_path))
        return {}
    return data


def canonical_field_dicts(fields: list[Any]) -> list[dict[str, Any]]:
    """Canonical stored shape for field definitions, including implicit defaults."""
    canonical = []
    for raw in fields:
        field = raw if isinstance(raw, FieldDefinition) else FieldDefinition.model_validate(raw)
        if not field.source:
            canonical.append(field.model_dump(by_alias=True, exclude_none=True, exclude={"source"}))
    return canonical


def stored_fields(fields: list[FieldDefinition]) -> list[dict[str, Any]]:
    """Field definitions as stored rows own them: plugin-sourced fields are stripped."""
    return canonical_field_dicts(fields)


def validate_type_definition(name: str, raw: dict[str, Any]) -> ContentTypeCreate:
    """Validate a file-format type definition; the object key is the machine name."""
    if not isinstance(raw, dict):
        raise ValueError(f"content type '{name}' must be an object")
    return ContentTypeCreate.model_validate(
        {
            "name": name,
            "label": raw.get("label"),
            "description": raw.get("description"),
            "icon": raw.get("icon"),
            "fields": raw.get("fields", []),
        }
    )


def _valid_uuid(value: Any) -> str | None:
    try:
        return str(UUID(str(value)))
    except (TypeError, ValueError, AttributeError):
        return None


def _iso(value: datetime | None) -> str:
    if value is None:
        return datetime.now(timezone.utc).isoformat()
    return value.isoformat()


def row_to_dict(row: ContentType) -> dict[str, Any]:
    """API-shaped plain dict for a stored row."""
    return {
        "id": row.id,
        "name": row.name,
        "label": row.label,
        "description": row.description,
        "icon": row.icon,
        "fields": copy.deepcopy(row.fields or []),
        "created_at": _iso(row.created_at),
        "updated_at": _iso(row.updated_at),
    }


def _definition_values(definition: ContentTypeCreate) -> dict[str, Any]:
    return {
        "label": definition.label,
        "description": definition.description,
        "icon": definition.icon,
        "fields": stored_fields(definition.fields),
    }


async def _insert_row(session: AsyncSession, row: ContentType) -> bool:
    """Insert in a savepoint so a concurrent importer losing the race is harmless."""
    try:
        async with session.begin_nested():
            session.add(row)
            await session.flush()
        await session.refresh(row)
        return True
    except IntegrityError:
        return False


def _new_row(definition: ContentTypeCreate, preferred_id: Any = None) -> ContentType:
    now = datetime.now(timezone.utc)
    return ContentType(
        id=_valid_uuid(preferred_id) or str(uuid4()),
        name=definition.name,
        **_definition_values(definition),
        created_at=now,
        updated_at=now,
    )


async def ensure_content_types_initialized(session: AsyncSession, settings: Settings) -> None:
    """One-shot legacy import/default seed for this database engine.

    Existing database rows always win: the import fills only names that are not
    present, so it never overwrites changes made through the CRUD API.
    """
    key = _cache_key(session)
    if key in _initialized_engines:
        return

    result = await session.execute(select(ContentType))
    rows = list(result.scalars())
    existing_names = {row.name for row in rows}
    existing_ids = {row.id for row in rows}

    legacy = load_legacy_content_types(settings)
    for name, raw in legacy.items():
        if name in existing_names:
            continue
        try:
            definition = validate_type_definition(name, raw)
        except (ValidationError, ValueError) as e:
            logger.warning("Legacy content type skipped", content_type=name, error=str(e))
            continue
        preferred_id = raw.get("id") if isinstance(raw, dict) else None
        if _valid_uuid(preferred_id) in existing_ids:
            preferred_id = None
        row = _new_row(definition, preferred_id)
        if await _insert_row(session, row):
            existing_names.add(row.name)
            existing_ids.add(row.id)

    for name, raw in default_content_types().items():
        if name in existing_names:
            continue
        definition = validate_type_definition(name, raw)
        preferred_id = raw["id"] if raw["id"] not in existing_ids else None
        row = _new_row(definition, preferred_id)
        if await _insert_row(session, row):
            existing_names.add(row.name)
            existing_ids.add(row.id)

    await session.commit()
    _initialized_engines.add(key)
    invalidate_content_type_cache(session)


async def get_stored_content_types(session: AsyncSession, settings: Settings) -> dict[str, dict[str, Any]]:
    """Stored types keyed by machine name, cached for a few seconds per engine."""
    await ensure_content_types_initialized(session, settings)
    key = _cache_key(session)
    cached = _store_cache.get(key)
    now = time.monotonic()
    if cached and now - cached[0] < CACHE_TTL_SECONDS:
        return copy.deepcopy(cached[1])

    result = await session.execute(select(ContentType).order_by(ContentType.name))
    types = {row.name: row_to_dict(row) for row in result.scalars()}
    _store_cache[key] = (now, types)
    return copy.deepcopy(types)


def same_definition(row: ContentType, definition: ContentTypeCreate) -> bool:
    """Whether a row already exactly matches a file-format definition."""
    values = _definition_values(definition)
    return (
        row.label == values["label"]
        and row.description == values["description"]
        and row.icon == values["icon"]
        and canonical_field_dicts(row.fields or []) == values["fields"]
    )


async def upsert_type_definitions(
    session: AsyncSession,
    rows: dict[str, ContentType],
    definitions: dict[str, ContentTypeCreate],
    payload: dict[str, dict[str, Any]],
) -> dict[str, int]:
    """Apply validated definitions after checking the complete import for compatibility."""
    existing_ids = {row.id for row in rows.values()}
    counts = {"created": 0, "updated": 0, "unchanged": 0}
    now = datetime.now(timezone.utc)

    for name, definition in definitions.items():
        row = rows.get(name)
        if row is not None:
            if same_definition(row, definition):
                counts["unchanged"] += 1
                continue
            values = _definition_values(definition)
            row.label = values["label"]
            row.description = values["description"]
            row.icon = values["icon"]
            row.fields = values["fields"]
            row.updated_at = now
            counts["updated"] += 1
            continue

        preferred_id = payload[name].get("id")
        if _valid_uuid(preferred_id) in existing_ids:
            preferred_id = None
        row = _new_row(definition, preferred_id)
        session.add(row)
        rows[name] = row
        existing_ids.add(row.id)
        counts["created"] += 1

    await session.flush()
    invalidate_content_type_cache(session)
    return counts


STRING_TYPES = {"text", "textarea", "richtext", "image", "file", "relation"}


def _empty_required(value: Any) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def _valid_datetime(value: str) -> bool:
    try:
        datetime.fromisoformat(value)
        return True
    except ValueError:
        return False


def validate_content_fields(
    type_definition: dict[str, Any],
    values: dict[str, Any],
    *,
    translation: bool = False,
) -> tuple[dict[str, Any], list[dict[str, str]]]:
    """Normalize a copy, preserving undeclared keys and reporting dotted paths.

    Translations can inherit omitted or empty fields. Validate supplied
    overrides, including required children of nonempty composite values.
    """
    normalized = copy.deepcopy(values)
    errors: list[dict[str, str]] = []
    _validate_fields(type_definition.get("fields", []), normalized, errors, translation=translation)
    if not errors:
        errors.extend(block_id_errors(type_definition, normalized))
    return normalized, errors


def _scalar_error(field: dict[str, Any], value: Any) -> str | None:
    """Use identical type checks for named fields and scalar array elements."""
    field_type = field["type"]
    message = None
    if field_type in STRING_TYPES:
        if not isinstance(value, str):
            message = "must be a string"
    elif field_type == "number":
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            message = "must be a number"
    elif field_type == "boolean":
        if not isinstance(value, bool):
            message = "must be a boolean"
    elif field_type == "date":
        if not isinstance(value, str):
            message = "must be a date string"
        else:
            try:
                date_type.fromisoformat(value)
            except ValueError:
                message = "must be a valid ISO date"
    elif field_type == "datetime":
        if not isinstance(value, str):
            message = "must be a datetime string"
        elif not _valid_datetime(value):
            message = "must be a valid ISO datetime"
    elif field_type == "select":
        if not isinstance(value, str):
            message = "must be a string"
        elif field.get("options") is not None and value not in field["options"]:
            message = f"must be one of {field['options']}"
    return message


def _validate_fields(
    definitions: list[dict[str, Any]],
    normalized: dict[str, Any],
    errors: list[dict[str, str]],
    prefix: str = "",
    *,
    translation: bool = False,
) -> None:
    for field in definitions:
        name = field.get("name")
        field_type = field.get("type")
        if not name or not field_type:
            continue
        path = prefix + name
        if translation:
            if field.get("shared"):
                normalized.pop(name, None)
                continue
            value = normalized.get(name)
            if value is None:
                continue
            if field_type not in COMPOSITE_TYPES:
                # Empty strings and nulls inherit the source. Earlier clients
                # also used lists of strings for the comma-separated tags field.
                if isinstance(value, str) and not value.strip():
                    continue
                if (
                    name == "tags" and field_type == "text" and isinstance(value, list)
                    and all(isinstance(tag, str) for tag in value)
                ):
                    continue
                message = _scalar_error(field, value)
                if message:
                    errors.append({"field": path, "type": field_type, "message": message})
                continue
            if value == ({} if field_type == "object" else []):
                continue

        if name not in normalized:
            if field.get("required"):
                errors.append({
                    "field": path,
                    "type": field_type,
                    "message": "field is required",
                })
                continue
            if field.get("default") is None:
                continue
            normalized[name] = copy.deepcopy(field["default"])

        value = normalized[name]
        if not field.get("required") and (
            value is None
            or (field_type in {"date", "datetime", "select"} and value == "")
        ):
            # Optional empty values mean "absent". Because updates merge the
            # incoming object into the stored one, explicit null is also the
            # only way to clear a previously stored optional value.
            normalized.pop(name, None)
            continue

        if field.get("required") and _empty_required(value):
            errors.append({
                "field": path,
                "type": field_type,
                "message": "field is required and must not be empty",
            })
            continue

        message = None
        if name == "minimum_weeks" and field_type == "number" and field.get("shared"):
            if type(value) not in (int, float) or not 1 <= value <= 9999 or int(value) != value:
                errors.append({"field": path, "type": field_type, "message": "expected 1–9999 whole weeks"})
                continue
        if field_type not in COMPOSITE_TYPES:
            message = _scalar_error(field, value)
        elif field_type == "object":
            if not isinstance(value, dict):
                message = "must be an object"
            else:
                previous_errors = len(errors)
                _validate_fields(field["children"], value, errors, path + ".")
                if field.get("required") and not value and len(errors) == previous_errors:
                    message = "object must not be empty"
        elif field_type in {"array", "blocks"}:
            maximum = field.get("maxItems", field.get("max_items"))
            if not isinstance(value, list):
                message = "must be an array"
            elif field.get("required") and not value:
                message = "must contain at least one item"
            elif maximum is not None and len(value) > maximum:
                message = f"must contain at most {maximum} items"
            else:
                _validate_items(field, value, errors, path)

        if message:
            errors.append({"field": path, "type": field_type, "message": message})


HexColor = Annotated[str, Field(pattern=r"^#[0-9a-fA-F]{6}$")]


class DesignSettings(TypedDict, total=False):
    """Allowed overrides at one viewport size, shared with packages/visual/design.ts."""

    # Pydantic 2.5 reads this attribute on TypedDict. It predates the with_config decorator.
    __pydantic_config__ = ConfigDict(extra="forbid", strict=True)  # type: ignore[misc]
    padY: Annotated[int, Field(ge=0, le=160)]
    padX: Annotated[int, Field(ge=0, le=120)]
    gap: Annotated[int, Field(ge=0, le=96)]
    radius: Annotated[int, Field(ge=0, le=80)]
    columns: Annotated[int, Field(ge=1, le=4)]
    tracks: Annotated[list[Annotated[int, Field(ge=1, le=12)]], Field(min_length=1, max_length=4)]
    span: Annotated[int, Field(ge=1, le=4)]
    vertical: Literal["start", "center", "end", "stretch"]
    artwork: Literal["theme", "pottery", "product", "cabin"]
    hidden: bool
    background: HexColor
    color: HexColor
    # Null removes an inherited image, while an omitted key preserves it.
    backgroundImage: Annotated[
        str,
        Field(
            max_length=500,
            pattern=(
                r"^/uploads/(?:[\p{L}\p{N}_-][\p{L}\p{N} _-]*/)*"
                r"[\p{L}\p{N}_-][\p{L}\p{N} _.-]*\.(?:jpe?g|png|webp|gif|svg|avif)$"
            ),
        ),
    ] | None
    font: Literal["sans", "serif", "mono"]
    size: Annotated[int, Field(ge=12, le=36)]
    headingSize: Annotated[int, Field(ge=18, le=96)]
    align: Literal["start", "center", "end"]
    weight: Literal[400, 500, 600, 700, 800]


class BlockDesign(DesignSettings, total=False):
    """Keep the original flat design as the base and store only viewport overrides."""

    tablet: DesignSettings
    mobile: DesignSettings


_block_design = TypeAdapter(BlockDesign)


def _validate_items(
    field: dict[str, Any],
    items: list[Any],
    errors: list[dict[str, str]],
    path: str,
) -> None:
    block_types = {block["name"]: block for block in field.get("block_types") or []}
    scalar = field.get("item") or {}
    for index, item in enumerate(items):
        item_path = f"{path}.{index}"
        if field["type"] == "array" and scalar.get("type", "object") != "object":
            message = (
                "array element must not be empty" if _empty_required(item)
                else _scalar_error(scalar, item)
            )
            if message:
                errors.append({"field": item_path, "type": scalar["type"], "message": message})
            continue
        if not isinstance(item, dict):
            errors.append({"field": item_path, "type": field["type"], "message": "must be an object"})
            continue
        if field["type"] == "blocks":
            kind = item.get("type")
            if not isinstance(kind, str) or kind not in block_types:
                errors.append({
                    "field": item_path + ".type", "type": "blocks",
                    "message": f"block type must be one of {list(block_types)}",
                })
                continue
            definition = block_types[kind]
            if "_design" in item:
                try:
                    _block_design.validate_python(item["_design"])
                except ValidationError as exc:
                    for err in exc.errors(include_input=False, include_url=False):
                        path_suffix = "".join(f".{part}" for part in err["loc"])
                        errors.append({
                            "field": item_path + "._design" + path_suffix,
                            "type": "blocks",
                            "message": err["msg"],
                        })
        else:
            definition = field["item"]
        _validate_fields(definition["children"], item, errors, item_path + ".")
