"""User and Role schemas"""

from datetime import datetime
from typing import Literal

from pydantic import EmailStr, Field, field_validator, SecretStr

from app.schemas.base import (
    BaseSchema,
    CamelCaseSchema,
    ListResponse,
    TimestampMixin,
    UUIDMixin,
)


class RoleRead(CamelCaseSchema, UUIDMixin):
    """Role schema for reading"""

    name: str = Field(description="Role name")
    description: str | None = Field(default=None, description="Role description")
    permissions: list[str] = Field(
        default_factory=list, description="List of permission identifiers"
    )

    model_config = CamelCaseSchema.model_config.copy()
    model_config.update(
        {
            "json_schema_extra": {
                "examples": [
                    {
                        "id": "role-admin-001",
                        "name": "Admin",
                        "description": "Full system access",
                        "permissions": [
                            "content.create",
                            "content.read",
                            "content.update",
                            "content.delete",
                            "content.publish",
                            "user.manage",
                        ],
                    },
                    {
                        "id": "role-editor-001",
                        "name": "Editor",
                        "description": "Can manage content",
                        "permissions": [
                            "content.create",
                            "content.read",
                            "content.update",
                            "content.publish",
                        ],
                    },
                    {
                        "id": "role-contributor-001",
                        "name": "Contributor",
                        "description": "Can create and edit own content",
                        "permissions": ["content.create", "content.read", "content.update"],
                    },
                ]
            }
        }
    )


class UserBase(BaseSchema):
    """Base user fields"""

    email: EmailStr = Field(description="User email address")
    username: str = Field(
        min_length=3, max_length=50, description="Unique username"
    )
    first_name: str | None = Field(default=None, max_length=100, description="First name")
    last_name: str | None = Field(default=None, max_length=100, description="Last name")
    avatar_url: str | None = Field(default=None, description="Avatar image URL")

    @field_validator("username")
    @classmethod
    def validate_username(cls, v: str) -> str:
        """Validate username format"""
        import re

        if not re.match(r"^[a-zA-Z0-9_-]+$", v):
            raise ValueError(
                "Username must contain only letters, numbers, underscores, and hyphens"
            )
        return v.lower()

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        """Normalize email to lowercase"""
        return v.lower()


class UserCreate(UserBase):
    """Schema for creating a user"""

    password: SecretStr = Field(
        min_length=12, description="Password (min 12 characters)"
    )
    role_id: str = Field(description="Role ID to assign")

    @field_validator("password")
    @classmethod
    def validate_password(cls, v: SecretStr) -> SecretStr:
        """Validate password strength"""
        import re

        password = v.get_secret_value()

        # Check length
        if len(password) < 12:
            raise ValueError("Password must be at least 12 characters long")

        # Check for uppercase
        if not re.search(r"[A-Z]", password):
            raise ValueError("Password must contain at least one uppercase letter")

        # Check for lowercase
        if not re.search(r"[a-z]", password):
            raise ValueError("Password must contain at least one lowercase letter")

        # Check for digit
        if not re.search(r"\d", password):
            raise ValueError("Password must contain at least one digit")

        # Check for special character
        if not re.search(r"[!@#$%^&*(),.?\":{}|<>]", password):
            raise ValueError("Password must contain at least one special character")

        return v


class UserUpdate(BaseSchema):
    """Schema for updating a user (all fields optional)"""

    email: EmailStr | None = None
    username: str | None = Field(default=None, min_length=3, max_length=50)
    first_name: str | None = Field(default=None, max_length=100)
    last_name: str | None = Field(default=None, max_length=100)
    avatar_url: str | None = None
    role_id: str | None = None
    is_active: bool | None = None

    @field_validator("username")
    @classmethod
    def validate_username(cls, v: str | None) -> str | None:
        """Validate username format if provided"""
        if v is not None:
            import re

            if not re.match(r"^[a-zA-Z0-9_-]+$", v):
                raise ValueError(
                    "Username must contain only letters, numbers, underscores, and hyphens"
                )
            return v.lower()
        return v

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str | None) -> str | None:
        """Normalize email to lowercase if provided"""
        return v.lower() if v else None


class UserRead(UserBase, UUIDMixin, TimestampMixin, CamelCaseSchema):
    """Schema for reading user data (API response)"""

    role: RoleRead = Field(description="User role")
    is_active: bool = Field(default=True, description="Is user account active")
    last_login: datetime | None = Field(default=None, description="Last login timestamp")
    email_verified: bool = Field(default=False, description="Is email verified")

    model_config = CamelCaseSchema.model_config.copy()
    model_config.update(
        {
            "json_schema_extra": {
                "examples": [
                    {
                        "id": "550e8400-e29b-41d4-a716-446655440002",
                        "email": "john.doe@example.com",
                        "username": "johndoe",
                        "firstName": "John",
                        "lastName": "Doe",
                        "avatarUrl": "https://cdn.example.com/avatars/johndoe.jpg",
                        "role": {
                            "id": "role-editor-001",
                            "name": "Editor",
                            "description": "Can manage content",
                            "permissions": [
                                "content.create",
                                "content.read",
                                "content.update",
                                "content.publish",
                            ],
                        },
                        "isActive": True,
                        "emailVerified": True,
                        "lastLogin": "2025-01-01T12:00:00Z",
                        "createdAt": "2024-12-01T10:00:00Z",
                        "updatedAt": "2025-01-01T12:00:00Z",
                    }
                ]
            }
        }
    )

    def model_dump_public(self) -> dict:
        """Dump model for public API (minimal user info)"""
        return self.model_dump(
            mode="json",
            by_alias=True,
            include={"id", "username", "first_name", "last_name", "avatar_url"},
        )

    def model_dump_safe(self) -> dict:
        """Dump model without sensitive information"""
        return self.model_dump(
            mode="json",
            by_alias=True,
            exclude={"email", "last_login", "email_verified"},
        )

    def model_dump_admin(self) -> dict:
        """Dump model for admin API (all fields)"""
        return self.model_dump(mode="json", by_alias=True)


class UserListResponse(ListResponse[UserRead]):
    """Paginated list of users"""

    pass


class PasswordChange(BaseSchema):
    """Schema for password change"""

    current_password: SecretStr = Field(description="Current password")
    new_password: SecretStr = Field(min_length=12, description="New password")

    @field_validator("new_password")
    @classmethod
    def validate_new_password(cls, v: SecretStr, info) -> SecretStr:
        """Validate new password strength"""
        import re

        password = v.get_secret_value()

        # Check length
        if len(password) < 12:
            raise ValueError("Password must be at least 12 characters long")

        # Check for uppercase
        if not re.search(r"[A-Z]", password):
            raise ValueError("Password must contain at least one uppercase letter")

        # Check for lowercase
        if not re.search(r"[a-z]", password):
            raise ValueError("Password must contain at least one lowercase letter")

        # Check for digit
        if not re.search(r"\d", password):
            raise ValueError("Password must contain at least one digit")

        # Check for special character
        if not re.search(r"[!@#$%^&*(),.?\":{}|<>]", password):
            raise ValueError("Password must contain at least one special character")

        # Check not same as current
        if "current_password" in info.data:
            current = info.data["current_password"].get_secret_value()
            if password == current:
                raise ValueError("New password must be different from current password")

        return v


class PasswordReset(BaseSchema):
    """Schema for password reset"""

    email: EmailStr = Field(description="User email address")


class PasswordResetConfirm(BaseSchema):
    """Schema for password reset confirmation"""

    token: str = Field(description="Password reset token")
    new_password: SecretStr = Field(min_length=12, description="New password")

    @field_validator("new_password")
    @classmethod
    def validate_password(cls, v: SecretStr) -> SecretStr:
        """Validate password strength"""
        import re

        password = v.get_secret_value()

        if len(password) < 12:
            raise ValueError("Password must be at least 12 characters long")
        if not re.search(r"[A-Z]", password):
            raise ValueError("Password must contain at least one uppercase letter")
        if not re.search(r"[a-z]", password):
            raise ValueError("Password must contain at least one lowercase letter")
        if not re.search(r"\d", password):
            raise ValueError("Password must contain at least one digit")
        if not re.search(r"[!@#$%^&*(),.?\":{}|<>]", password):
            raise ValueError("Password must contain at least one special character")

        return v
