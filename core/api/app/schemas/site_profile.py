"""Settings accepted by the site API and portable site profiles."""
from typing import Annotated, Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator
from typing_extensions import TypedDict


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


HexColor = Annotated[str, Field(pattern=r"^#[0-9a-fA-F]{6}$")]
Font = Literal["sans", "serif", "mono"]


class GlobalStyles(TypedDict, total=False):
    """Explicit public presentation values. Omitted keys fall back to the installed theme."""

    # Pydantic 2.5 reads this attribute on TypedDict. It predates the with_config decorator.
    __pydantic_config__ = ConfigDict(strict=True, extra="forbid")  # type: ignore[misc]
    background: HexColor
    color: HexColor
    accent: HexColor
    font: Font
    headingFont: Font
    size: Annotated[int, Field(ge=12, le=24)]
    headingSize: Annotated[int, Field(ge=24, le=96)]
    radius: Annotated[int, Field(ge=0, le=48)]
    gap: Annotated[int, Field(ge=0, le=96)]
    maxWidth: Annotated[int, Field(ge=760, le=1680)]


class ThemeSettingsUpdate(BaseModel):
    siteName: Optional[str] = Field(None, min_length=1, max_length=200)
    footerText: Optional[str] = Field(None, max_length=1000)
    socialLinks: Optional[list[LinkItem]] = None
    menus: Optional[dict[str, list[LinkItem]]] = None
    globalStyles: GlobalStyles = Field(default_factory=dict)

    @field_validator("menus")
    @classmethod
    def menus_not_too_many(
        cls, value: Optional[dict[str, list[LinkItem]]]
    ) -> Optional[dict[str, list[LinkItem]]]:
        if value is not None and len(value) > 20:
            raise ValueError("Too many menus (max 20)")
        return value
