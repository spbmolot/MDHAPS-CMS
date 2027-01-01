"""Base Pydantic schemas"""

from datetime import datetime
from typing import Annotated, Any, Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field, PlainSerializer, field_serializer

# Keep the API's explicit +00:00 offset for UTC and native datetime values in Python.
IsoDateTime = Annotated[
    datetime, PlainSerializer(lambda value: value.isoformat(), when_used="json")
]


def to_camel(string: str) -> str:
    """Convert snake_case to camelCase"""
    components = string.split("_")
    return components[0] + "".join(x.title() for x in components[1:])


class BaseSchema(BaseModel):
    """Base schema with common configuration"""

    model_config = ConfigDict(
        from_attributes=True,
        populate_by_name=True,
        use_enum_values=True,
        validate_assignment=True,
        str_strip_whitespace=True,
    )


class CamelCaseSchema(BaseSchema):
    """Schema with camelCase alias generation for API responses"""

    model_config = ConfigDict(
        alias_generator=to_camel,
        **BaseSchema.model_config,
    )


class TimestampMixin(BaseModel):
    """Mixin for created_at and updated_at timestamps"""

    created_at: datetime = Field(description="Creation timestamp")
    updated_at: datetime = Field(description="Last update timestamp")

    @field_serializer("created_at", "updated_at")
    def serialize_datetime(self, value: datetime) -> str:
        """Serialize datetime to ISO format"""
        return value.isoformat()


class UUIDMixin(BaseModel):
    """Mixin for UUID primary key"""

    id: str = Field(description="Unique identifier (UUID)")


# Generic type for data responses
T = TypeVar("T")


class PaginationMeta(BaseSchema):
    """Pagination metadata"""

    page: int = Field(ge=1, description="Current page number")
    page_size: int = Field(ge=1, le=100, description="Items per page")
    total_items: int = Field(ge=0, description="Total number of items")
    total_pages: int = Field(ge=0, description="Total number of pages")


class ListResponse(CamelCaseSchema, Generic[T]):
    """Generic paginated list response"""

    data: list[T] = Field(description="List of items")
    meta: PaginationMeta = Field(description="Pagination metadata")


class SuccessResponse(CamelCaseSchema):
    """Generic success response"""

    message: str = Field(description="Success message")
    data: dict[str, Any] | None = Field(default=None, description="Optional data")


class ErrorDetail(BaseModel):
    """Error detail for validation errors"""

    field: str | None = Field(default=None, description="Field name")
    message: str = Field(description="Error message")
    type: str | None = Field(default=None, description="Error type")


class ErrorResponse(CamelCaseSchema):
    """Generic error response"""

    error: str = Field(description="Error message")
    details: list[ErrorDetail] | None = Field(
        default=None, description="Detailed error information"
    )
    request_id: str | None = Field(default=None, description="Request ID for tracking")
