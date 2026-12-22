"""Pydantic schemas for MDHAPS API"""

from app.schemas.base import ErrorResponse, SuccessResponse
from app.schemas.content import (
    ContentCreate,
    ContentRead,
    ContentUpdate,
    ContentListResponse,
)
from app.schemas.media import MediaCreate, MediaRead, MediaUpdate, MediaListResponse
from app.schemas.user import (
    UserCreate,
    UserRead,
    UserUpdate,
    RoleRead,
    UserListResponse,
)

__all__ = [
    # Base
    "ErrorResponse",
    "SuccessResponse",
    # Content
    "ContentCreate",
    "ContentRead",
    "ContentUpdate",
    "ContentListResponse",
    # Media
    "MediaCreate",
    "MediaRead",
    "MediaUpdate",
    "MediaListResponse",
    # User
    "UserCreate",
    "UserRead",
    "UserUpdate",
    "RoleRead",
    "UserListResponse",
]
