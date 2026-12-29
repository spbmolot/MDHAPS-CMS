"""Shared content, section and scheduling rules for writes and import preflight."""
import re
from datetime import datetime
from typing import Any, Optional

from fastapi import HTTPException, status
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.datetimes import is_future_utc, normalize_datetime_to_utc, utc_now
from app.db.core_models import Content
from app.services.block_identity import assign_block_ids, block_id_errors, has_blocks
from app.services.content_types import validate_content_fields


def validate_slug_value(value: str) -> str:
    """URL-safe slug contract shared by create and update."""
    if not re.fullmatch(r"[a-z0-9-]+", value):
        raise ValueError("Slug must contain only lowercase letters, numbers, and hyphens")
    if value.startswith("-") or value.endswith("-"):
        raise ValueError("Slug cannot start or end with a hyphen")
    return value


class ContentCreate(BaseModel):
    """Schema for creating content"""

    content_type_id: Optional[str] = Field(None, min_length=1, max_length=100)
    slug: str = Field(..., min_length=1, max_length=255)
    fields: dict[str, Any] = Field(default_factory=dict)
    meta: Optional[dict[str, Any]] = None
    status: str = Field(default="draft", pattern="^(draft|published)$")
    publish_at: Optional[datetime] = None
    unpublish_at: Optional[datetime] = None

    @field_validator("publish_at", "unpublish_at")
    @classmethod
    def normalize_schedule_time(cls, value: Optional[datetime]) -> Optional[datetime]:
        return normalize_datetime_to_utc(value)

    @field_validator("slug")
    @classmethod
    def validate_slug(cls, value: str) -> str:
        return validate_slug_value(value)


class ContentUpdate(BaseModel):
    """Schema for updating content"""

    expected_version: int | None = Field(None, ge=1, strict=True)
    slug: Optional[str] = Field(None, min_length=1, max_length=255)
    fields: Optional[dict[str, Any]] = None
    meta: Optional[dict[str, Any]] = None
    status: Optional[str] = Field(None, pattern="^(draft|published)$")
    publish_at: Optional[datetime] = None
    unpublish_at: Optional[datetime] = None

    @field_validator("publish_at", "unpublish_at")
    @classmethod
    def normalize_schedule_time(cls, value: Optional[datetime]) -> Optional[datetime]:
        return normalize_datetime_to_utc(value)

    @field_validator("slug")
    @classmethod
    def validate_slug(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        return validate_slug_value(value)


class SectionInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    name: str = Field(min_length=1, max_length=100)
    block: dict


def validate_fields_or_422(
    type_definition: dict[str, Any], fields: dict[str, Any], *, translation: bool = False
) -> dict[str, Any]:
    """Validate the final object or partial translation, preserving unknown keys."""
    validated, errors = validate_content_fields(type_definition, fields, translation=translation)
    if errors:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=errors)
    return validated


def identify_fields_or_422(
    definition: dict[str, Any],
    fields: dict[str, Any],
    *,
    previous: dict[str, Any] | None = None,
    source: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Assign IDs on writes only. Editorial drafts can still contain incomplete fields."""
    errors = block_id_errors(definition, fields, previous=previous, source=source)
    if errors:
        raise HTTPException(status_code=422, detail=errors)
    return assign_block_ids(definition, fields, previous=previous, source=source)[0]


def prepare_fields_for_write(
    definition: dict[str, Any],
    fields: dict[str, Any],
    *,
    previous: dict[str, Any] | None = None,
    source: dict[str, Any] | None = None,
) -> dict[str, Any]:
    validated = validate_fields_or_422(definition, fields, translation=source is not None)
    if not any(map(has_blocks, definition.get("fields", []))):
        return validated
    return identify_fields_or_422(definition, validated, previous=previous, source=source)


def validate_schedule_or_422(
    publish_at: Optional[datetime], unpublish_at: Optional[datetime]
) -> tuple[Optional[datetime], Optional[datetime]]:
    """Normalize schedule timestamps and reject intervals that end before they start."""
    publish_at = normalize_datetime_to_utc(publish_at)
    unpublish_at = normalize_datetime_to_utc(unpublish_at)
    if publish_at is not None and unpublish_at is not None and unpublish_at <= publish_at:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="unpublish_at must be later than publish_at",
        )
    return publish_at, unpublish_at


def release_schedule(
    state: str,
    publish_at: datetime | None,
    unpublish_at: datetime | None,
) -> tuple[datetime | None, datetime | None]:
    publish_at, unpublish_at = validate_schedule_or_422(publish_at, unpublish_at)
    if state == "published" and is_future_utc(publish_at, utc_now()):
        publish_at = None
    return publish_at, unpublish_at


def requires_release(state: str | None, publish_at: datetime | None) -> bool:
    return state == "published" or publish_at is not None


def requires_publisher(
    state: str | None,
    publish_at: datetime | None,
    unpublish_at: datetime | None,
) -> bool:
    return requires_release(state, publish_at) or unpublish_at is not None


def cancel_consumed_manual_schedule(content: Content, new_status: str) -> None:
    """A manual transition supersedes the matching pending scheduled transition."""
    now = utc_now()
    if new_status == "published" and is_future_utc(content.publish_at, now):
        content.publish_at = None
    if new_status == "draft" and is_future_utc(content.unpublish_at, now):
        content.unpublish_at = None


def section_schema_from_definition(definition: dict | None) -> dict | None:
    for field in (definition or {}).get("fields", []):
        if field["name"] == "blocks" and field["type"] == "blocks":
            return {"fields": [field]}
    return None


def validate_section(schema: dict | None, block: dict) -> dict:
    if schema is None:
        raise HTTPException(409, "Configure page.blocks first")
    return validate_fields_or_422(schema, {"blocks": [block]})["blocks"][0]
