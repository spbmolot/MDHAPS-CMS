"""Contracts for the builder and inbox. Public submissions have a separate, strict input."""

import json
import re
from datetime import datetime
from typing import Annotated, Any, Literal, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StringConstraints,
    model_validator,
)

from app.core.datetimes import normalize_datetime_to_utc

# SQLite returns naive UTC timestamps, while PostgreSQL returns aware datetimes.
UTCDateTime = Annotated[datetime, AfterValidator(normalize_datetime_to_utc)]
Language = Literal["ru", "en", "de", "es", "fr", "pt", "zh", "ja", "hi", "ar"]
Channel = Literal["email", "telegram", "crm"]
LeadStatus = Literal["new", "in_progress", "won", "lost", "spam"]
Kind = Literal[
    "text", "email", "tel", "textarea", "select", "checkbox", "file", "service", "specialist"
]
Version = Annotated[int, Field(strict=True, ge=1, le=2_147_483_646)]
Slug = Annotated[str, Field(max_length=63, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")]
Key = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]{0,39}$")]
Choice = Annotated[str, Field(pattern=r"^[a-z0-9_-]{1,64}$")]


def plain(value: str) -> str:
    if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\ud800-\udfff]", value):
        raise ValueError("Control characters are not allowed")
    return value


def localized(value: dict[str, str]) -> dict[str, str]:
    result = {lang: text for lang, text in value.items() if text}
    if not result:
        raise ValueError("At least one translation is required")
    return result


Label = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=200), AfterValidator(plain)
]
Labels = Annotated[dict[Language, Label], AfterValidator(localized)]
Description = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=2000), AfterValidator(plain)
]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Option(Input):
    value: Choice
    label: Labels


class Condition(Input):
    field: Key
    value: Choice


class FormField(Input):
    key: Key
    type: Kind
    label: Labels
    required: StrictBool = False
    options: list[Option] = Field(default_factory=list, max_length=100)
    condition: Condition | None = None

    @model_validator(mode="after")
    def validate_options(self) -> Self:
        if (self.type == "select") != bool(self.options):
            raise ValueError("Only select fields take a nonempty list of options")
        if len({option.value for option in self.options}) != len(self.options):
            raise ValueError("Option values must be unique")
        return self


class FormInput(Input):
    slug: Slug
    title: Labels
    description: dict[Language, Description] = Field(default_factory=dict)
    submit_label: Labels
    fields: list[FormField] = Field(min_length=1, max_length=30)
    published: StrictBool = False
    channels: list[Channel] = Field(default_factory=list, max_length=3)

    @model_validator(mode="after")
    def validate_form(self) -> Self:
        if len(set(self.channels)) != len(self.channels):
            raise ValueError("Notification channels must be unique")
        if sum(item.type == "file" for item in self.fields) > 2:
            raise ValueError("At most two file fields")
        seen: dict[str, FormField] = {}
        for item in self.fields:
            if item.key in seen or item.key in {"constructor", "prototype"}:
                raise ValueError("Duplicate or reserved field key")
            if condition := item.condition:
                parent = seen.get(condition.field)
                if not parent or parent.type not in {"select", "checkbox"}:
                    raise ValueError("A condition needs a preceding select or checkbox")
                choices = (
                    {"true", "false"}
                    if parent.type == "checkbox"
                    else {option.value for option in parent.options}
                )
                if condition.value not in choices:
                    raise ValueError("Unknown option for this condition")
            seen[item.key] = item
        if len(json.dumps(self.model_dump(), ensure_ascii=False).encode()) > 512 * 1024:
            raise ValueError("Form definition exceeds 512 KiB")
        return self


class EditForm(FormInput):
    version: Version


class View(Input):
    locale: Language
    version: Version


class FieldFocus(Input):
    token: str = Field(pattern=r"^a\.[A-Za-z0-9_-]{43}$")
    field: Key


MAX_OFFER_TOKEN = 8192
OfferToken = Annotated[str, Field(min_length=1, max_length=MAX_OFFER_TOKEN)]


class SelectedOffer(Input):
    current: OfferToken
    previous: OfferToken | None = None
    confirmed: StrictBool = False


class Submission(View):
    catalog_version: Literal[1, 2] = 1
    offers: dict[Key, SelectedOffer] = Field(default_factory=dict, max_length=30)
    token: str = Field(min_length=1, max_length=120)
    consent: StrictBool
    website: str = Field(max_length=500)
    values: dict[Key, Annotated[str, Field(max_length=5000), AfterValidator(plain)]] = Field(
        max_length=30
    )


class EditLead(Input):
    status: LeadStatus
    note: Annotated[str, Field(max_length=5000), AfterValidator(plain)]
    version: Version


class PublicForm(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    slug: str
    version: int
    title: dict[str, str]
    description: dict[str, str]
    submit_label: dict[str, str]
    fields: list[dict[str, Any]]


class FormOut(PublicForm):
    id: str
    published: bool
    channels: list[Channel]
    views: int
    submissions: int
    counts: dict[LeadStatus, int]
    created_at: UTCDateTime
    updated_at: UTCDateTime


class Forms(BaseModel):
    forms: list[FormOut]
    blocked_forms: list[str]
    available_channels: list[Channel]


class Attachment(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    key: str
    name: str
    size: int


class ReconcileDelivery(Input):
    decision: Literal["received", "resend"]
    attempts: Version


class CatalogPage(BaseModel):
    options: list[dict[str, Any]] = Field(max_length=50)
    has_more: bool
    next_cursor: str | None


class Delivery(BaseModel):
    channel: Channel
    status: Literal["pending", "sent", "failed", "reconcile"]
    attempts: int


class LeadOut(BaseModel):
    id: str
    version: int
    form_id: str
    form_title: dict[str, str]
    form_slug: str
    form_version: int
    locale: Language
    status: LeadStatus
    note: str
    history: list[dict[str, Any]]
    created_at: UTCDateTime
    consent_at: UTCDateTime
    values: dict[str, str]
    fields: list[dict[str, Any]]
    files: list[Attachment]
    deliveries: list[Delivery]


class Leads(BaseModel):
    items: list[LeadOut]
    total: int
