"""Public contracts for the agency console. No installation paths or site credentials."""

import re
from datetime import datetime
from typing import Annotated, Literal
from urllib.parse import urlsplit

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    SecretStr,
    field_validator,
    model_validator,
)

Template = Literal["default", "studio"]
Action = Literal[
    "provision",
    "check",
    "backup",
    "update_cms",
    "update_theme",
    "update_plugins",
    "domain",
    "certificate",
]
Health = Literal["unknown", "ready", "offline", "degraded"]
Certificate = Literal["none", "pending", "valid", "expired", "error"]
_LABEL = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"


def validate_id(value: str) -> str:
    if not re.fullmatch(_LABEL, value) or re.fullmatch(
        r"fleet|con|prn|aux|nul|com[0-9]|lpt[0-9]", value
    ):
        raise ValueError("Invalid site identifier")
    return value


def validate_domain(value: str | None) -> str | None:
    if value is None or not value.strip():
        return None
    try:
        name = value.strip().removesuffix(".").encode("idna").decode("ascii").lower()
    except UnicodeError as exc:
        raise ValueError("Invalid domain") from exc
    labels = name.split(".")
    if (
        len(name) > 253
        or len(labels) < 2
        or not all(re.fullmatch(_LABEL, label) for label in labels)
        or not re.match(r"[a-z]", labels[-1])
        or labels[-1] in {"localhost", "local", "internal"}
    ):
        raise ValueError("Use a DNS name without scheme, path or port")
    return name


def display_name(value: str) -> str:
    if not value.strip() or not value.isprintable():
        raise ValueError("Use a non-empty name without control characters")
    return value.strip()


SiteId = Annotated[str, Field(max_length=63), AfterValidator(validate_id)]
Name = Annotated[str, Field(min_length=1, max_length=100), AfterValidator(display_name)]
Domain = Annotated[str | None, AfterValidator(validate_domain)]


class StrictInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Brand(StrictInput):
    name: Name = "Molotilo Digital"
    color: str = Field(default="#0d7377", pattern="^#[0-9a-fA-F]{6}$")
    logo_url: str | None = Field(default=None, max_length=500)

    @field_validator("logo_url")
    @classmethod
    def logo(cls, value: str | None) -> str | None:
        if not value:
            return None
        if not re.fullmatch(
            r"/uploads/(?:[\w-][\w -]*/)*[\w-][\w .-]*\.(?:jpe?g|png|webp|gif|svg|avif)",
            value,
            re.I,
        ):
            raise ValueError("Choose a local image in the media library")
        return value


class FleetAccess(BaseModel):
    manage: bool
    brand: Brand


class ClientCreate(StrictInput):
    username: Annotated[str, Field(min_length=1, max_length=50), AfterValidator(display_name)]
    email: EmailStr
    password: SecretStr


class Client(BaseModel):
    id: str
    username: str
    email: str


class Members(StrictInput):
    client_ids: list[Annotated[str, Field(min_length=1, max_length=64)]] = Field(
        default_factory=list, max_length=500
    )

    @field_validator("client_ids")
    @classmethod
    def unique(cls, values: list[str]) -> list[str]:
        return list(dict.fromkeys(values))


class NewSite(Members):
    id: SiteId
    name: Name
    template: Template
    domain: Domain = None


class Run(StrictInput):
    action: Action
    domain: Domain = None

    @model_validator(mode="after")
    def explicit_domain(self) -> "Run":
        if (self.action == "domain") != ("domain" in self.model_fields_set):
            raise ValueError("Supply domain, or null to remove it, only for the domain action")
        return self


class Event(BaseModel):
    action: str
    at: datetime
    ok: bool
    message: str | None = None
    actor_id: str


class Backup(BaseModel):
    name: str = Field(max_length=250, pattern=r"^[\w.-]+$")
    created_at: datetime
    size: int = Field(ge=0)


class Site(NewSite):
    status: Health = "unknown"
    url: str | None = None
    admin_url: str | None = None
    cms_version: str | None = None
    theme_version: str | None = None
    plugins_version: str | None = None
    last_backup_at: datetime | None = None
    backups: int = Field(0, ge=0)
    certificate_status: Certificate = "none"
    certificate_expires_at: datetime | None = None
    restart_required: bool = False
    checked_at: datetime | None = None
    busy: Action | None = None
    message: str | None = None
    history: list[Event] = Field(default_factory=list)
    provisioned: bool = False

    @model_validator(mode="after")
    def site_links(self) -> "Site":
        # Reject links pointing outside the managed installation, even if the
        # local runner returned a malformed result.
        for value in (self.url, self.admin_url):
            if value is None:
                continue
            parts = urlsplit(value)
            local = (
                parts.scheme == "http"
                and parts.hostname == f"{self.id}.localhost"
                and parts.port is not None
            )
            live = (
                self.domain
                and parts.scheme == "https"
                and parts.hostname == self.domain
                and parts.port in (None, 443)
            )
            if (
                not (local or live)
                or parts.username is not None
                or parts.password is not None
                or parts.path not in ("", "/", "/admin", "/admin/")
                or parts.query
                or parts.fragment
            ):
                raise ValueError("Invalid installation URL")
        return self


class Dashboard(BaseModel):
    enabled: bool = False
    manage: bool = False
    brand: Brand = Field(default_factory=Brand)
    templates: list[Template] = Field(default_factory=list)
    sites: list[Site] = Field(default_factory=list)
    clients: list[Client] = Field(default_factory=list)
