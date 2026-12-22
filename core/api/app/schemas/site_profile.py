"""Settings accepted by the site API and portable site profiles."""
from typing import Optional

from pydantic import BaseModel, EmailStr, Field, field_validator


class SiteSettings(BaseModel):
    siteName: str = Field("MDHAPS CMS", max_length=200)
    siteDescription: str = Field("Modern Headless CMS", max_length=1000)
    siteUrl: str = Field("https://example.com", max_length=500)
    adminEmail: EmailStr = "admin@example.com"
    language: str = Field("en", max_length=10)
    timezone: str = Field("UTC", max_length=64)
    postsPerPage: int = Field(10, ge=1, le=100)
    commentsEnabled: bool = True
    registrationEnabled: bool = False


class LinkItem(BaseModel):
    label: str = Field(..., min_length=1, max_length=200)
    url: str = Field(..., min_length=1, max_length=2000)


class ThemeSettingsUpdate(BaseModel):
    siteName: Optional[str] = Field(None, min_length=1, max_length=200)
    footerText: Optional[str] = Field(None, max_length=1000)
    socialLinks: Optional[list[LinkItem]] = None
    menus: Optional[dict[str, list[LinkItem]]] = None

    @field_validator("menus")
    @classmethod
    def menus_not_too_many(
        cls, value: Optional[dict[str, list[LinkItem]]]
    ) -> Optional[dict[str, list[LinkItem]]]:
        if value is not None and len(value) > 20:
            raise ValueError("Too many menus (max 20)")
        return value
