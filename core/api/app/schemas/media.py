"""Media schemas"""

from datetime import datetime
from typing import Literal

from pydantic import Field, field_validator, HttpUrl

from app.schemas.base import (
    BaseSchema,
    CamelCaseSchema,
    ListResponse,
    TimestampMixin,
    UUIDMixin,
)


class MediaBase(BaseSchema):
    """Base media fields"""

    filename: str = Field(min_length=1, max_length=255, description="Original filename")
    mime_type: str = Field(description="MIME type (e.g., image/jpeg)")
    size: int = Field(ge=0, le=104_857_600, description="File size in bytes (max 100MB)")
    alt_text: str | None = Field(default=None, max_length=500, description="Alt text for accessibility")
    caption: str | None = Field(default=None, max_length=1000, description="Media caption")

    @field_validator("mime_type")
    @classmethod
    def validate_mime_type(cls, v: str) -> str:
        """Validate MIME type format"""
        if "/" not in v:
            raise ValueError("Invalid MIME type format")

        # Whitelist allowed MIME types
        allowed_types = [
            "image/jpeg",
            "image/png",
            "image/gif",
            "image/webp",
            "image/svg+xml",
            "video/mp4",
            "video/webm",
            "application/pdf",
            "application/json",
        ]

        if v not in allowed_types:
            raise ValueError(f"MIME type {v} is not allowed")

        return v

    @field_validator("filename")
    @classmethod
    def validate_filename(cls, v: str) -> str:
        """Validate filename (no path traversal)"""
        if ".." in v or "/" in v or "\\" in v:
            raise ValueError("Filename contains invalid characters")
        return v


class MediaCreate(MediaBase):
    """Schema for creating media (upload)"""

    folder: str | None = Field(default=None, max_length=255, description="Optional folder path")

    @field_validator("folder")
    @classmethod
    def validate_folder(cls, v: str | None) -> str | None:
        """Validate folder path"""
        if v is not None:
            if ".." in v or v.startswith("/"):
                raise ValueError("Invalid folder path")
        return v


class MediaUpdate(BaseSchema):
    """Schema for updating media metadata"""

    alt_text: str | None = Field(default=None, max_length=500)
    caption: str | None = Field(default=None, max_length=1000)
    folder: str | None = Field(default=None, max_length=255)

    @field_validator("folder")
    @classmethod
    def validate_folder(cls, v: str | None) -> str | None:
        """Validate folder path"""
        if v is not None:
            if ".." in v or v.startswith("/"):
                raise ValueError("Invalid folder path")
        return v


class MediaRead(MediaBase, UUIDMixin, TimestampMixin, CamelCaseSchema):
    """Schema for reading media (API response)"""

    url: HttpUrl = Field(description="Public URL to access the media")
    storage_path: str = Field(description="Internal storage path")
    folder: str | None = Field(default=None, description="Folder path")
    uploaded_by: str = Field(description="Uploader user ID")
    width: int | None = Field(default=None, ge=0, description="Image width in pixels")
    height: int | None = Field(default=None, ge=0, description="Image height in pixels")
    duration: float | None = Field(default=None, ge=0, description="Video/audio duration in seconds")

    model_config = CamelCaseSchema.model_config.copy()
    model_config.update(
        {
            "json_schema_extra": {
                "examples": [
                    {
                        "id": "550e8400-e29b-41d4-a716-446655440001",
                        "filename": "hero-image.jpg",
                        "mimeType": "image/jpeg",
                        "size": 2048576,
                        "url": "https://cdn.example.com/media/hero-image.jpg",
                        "storagePath": "/uploads/2025/01/hero-image.jpg",
                        "folder": "homepage",
                        "altText": "Hero banner image",
                        "caption": "Welcome to MDHAPS",
                        "width": 1920,
                        "height": 1080,
                        "uploadedBy": "user-id-123",
                        "createdAt": "2025-01-01T10:00:00Z",
                        "updatedAt": "2025-01-01T10:00:00Z",
                    }
                ]
            }
        }
    )

    def model_dump_public(self) -> dict:
        """Dump model for public API (hide internal fields)"""
        return self.model_dump(
            mode="json",
            by_alias=True,
            exclude={"storage_path", "uploaded_by"},
        )

    def model_dump_admin(self) -> dict:
        """Dump model for admin API (include all fields)"""
        return self.model_dump(mode="json", by_alias=True)


class MediaListResponse(ListResponse[MediaRead]):
    """Paginated list of media"""

    pass
