"""Content schemas"""

from datetime import datetime
from typing import Any, Literal

from pydantic import Field, field_validator, model_validator

from app.core.datetimes import normalize_datetime_to_utc
from app.schemas.base import (
    BaseSchema,
    CamelCaseSchema,
    IsoDateTime,
    ListResponse,
    TimestampMixin,
    UUIDMixin,
)


class ContentBase(BaseSchema):
    """Base content fields"""

    content_type_id: str = Field(description="Content type identifier")
    slug: str = Field(min_length=1, max_length=255, description="URL-friendly slug")
    fields: dict[str, Any] = Field(default_factory=dict, description="Content fields")
    meta: dict[str, Any] | None = Field(
        default=None, description="SEO and metadata (title, description, image)"
    )
    publish_at: IsoDateTime | None = Field(
        default=None, description="Scheduled publication time (UTC)"
    )
    unpublish_at: IsoDateTime | None = Field(
        default=None, description="Scheduled unpublication time (UTC)"
    )

    @field_validator("publish_at", "unpublish_at")
    @classmethod
    def normalize_schedule_time(cls, v: datetime | None) -> datetime | None:
        """Naive ISO input means UTC; aware input is converted to UTC."""
        return normalize_datetime_to_utc(v)

    @field_validator("slug")
    @classmethod
    def validate_slug(cls, v: str) -> str:
        """Validate slug format"""
        import re

        if not re.match(r"^[a-z0-9-]+$", v):
            raise ValueError("Slug must contain only lowercase letters, numbers, and hyphens")
        if v.startswith("-") or v.endswith("-"):
            raise ValueError("Slug cannot start or end with a hyphen")
        return v

    @field_validator("fields")
    @classmethod
    def validate_fields(cls, v: dict[str, Any]) -> dict[str, Any]:
        """Validate fields is a dict"""
        if not isinstance(v, dict):
            raise ValueError("Fields must be a dictionary")
        return v


class ContentCreate(ContentBase):
    """Schema for creating content"""

    status: Literal["draft", "published"] = Field(default="draft", description="Content status")

    @model_validator(mode="after")
    def validate_create(self):
        """Additional validation for content creation"""
        # Ensure required meta fields if publishing
        if self.status == "published" and self.meta:
            if not self.meta.get("title"):
                raise ValueError("Title is required for published content")
        if (
            self.publish_at is not None
            and self.unpublish_at is not None
            and self.unpublish_at <= self.publish_at
        ):
            raise ValueError("unpublish_at must be later than publish_at")
        return self


class ContentUpdate(BaseSchema):
    """Schema for updating content (all fields optional)"""

    slug: str | None = Field(default=None, min_length=1, max_length=255)
    status: Literal["draft", "published"] | None = None
    fields: dict[str, Any] | None = None
    meta: dict[str, Any] | None = None
    publish_at: IsoDateTime | None = None
    unpublish_at: IsoDateTime | None = None

    @field_validator("publish_at", "unpublish_at")
    @classmethod
    def normalize_schedule_time(cls, v: datetime | None) -> datetime | None:
        return normalize_datetime_to_utc(v)

    @field_validator("slug")
    @classmethod
    def validate_slug(cls, v: str | None) -> str | None:
        """Validate slug format if provided"""
        if v is not None:
            import re

            if not re.match(r"^[a-z0-9-]+$", v):
                raise ValueError("Slug must contain only lowercase letters, numbers, and hyphens")
        return v

    @model_validator(mode="after")
    def check_at_least_one_field(self):
        """Ensure at least one field is provided"""
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided for update")
        if (
            self.publish_at is not None
            and self.unpublish_at is not None
            and self.unpublish_at <= self.publish_at
        ):
            raise ValueError("unpublish_at must be later than publish_at")
        return self


class ContentRead(ContentBase, UUIDMixin, TimestampMixin, CamelCaseSchema):
    """Schema for reading content (API response)"""

    status: Literal["draft", "published"] = Field(description="Content status")
    version: int = Field(ge=1, description="Version number")
    published_at: IsoDateTime | None = Field(default=None, description="Publication timestamp")
    created_by: str = Field(description="Creator user ID")
    updated_by: str = Field(description="Last updater user ID")

    model_config = CamelCaseSchema.model_config.copy()
    model_config.update(
        {
            # Custom serialization for different contexts
            "json_schema_extra": {
                "examples": [
                    {
                        "id": "550e8400-e29b-41d4-a716-446655440000",
                        "contentTypeId": "article",
                        "slug": "my-first-article",
                        "status": "published",
                        "version": 1,
                        "fields": {
                            "title": "My First Article",
                            "body": "Article content here...",
                            "author": "John Doe",
                        },
                        "meta": {
                            "title": "My First Article - MDHAPS Blog",
                            "description": "An introduction to our new CMS",
                        },
                        "publishedAt": "2025-01-01T12:00:00Z",
                        "createdBy": "user-id-123",
                        "updatedBy": "user-id-123",
                        "createdAt": "2025-01-01T10:00:00Z",
                        "updatedAt": "2025-01-01T12:00:00Z",
                    }
                ]
            }
        }
    )

    def model_dump_public(self) -> dict[str, Any]:
        """Dump model for public API (hide internal fields)"""
        data = self.model_dump(
            mode="json",
            by_alias=True,
            exclude={"created_by", "updated_by"},
        )
        return data

    def model_dump_admin(self) -> dict[str, Any]:
        """Dump model for admin API (include all fields)"""
        return self.model_dump(mode="json", by_alias=True)


class ContentListResponse(ListResponse[ContentRead]):
    """Paginated list of content"""

    pass
