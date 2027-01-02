"""A public theme may read and patch only the visitor's own display preferences."""

import hmac
from typing import Annotated, Self

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.core.appearance import InterfaceLocale, InterfaceTheme
from app.db.core_models import User
from app.db.session import get_session
from app.security.auth import decode_token, validate_token_state
from app.security.browser import browser_tokens, check_appearance_request, check_store

router = APIRouter(prefix="/session", dependencies=[Depends(check_appearance_request)])
Color = Annotated[str, StringConstraints(pattern=r"^#[0-9a-fA-F]{6}$", to_lower=True)]


class Accent(BaseModel):
    accent_color: str | None = None
    profile_key: str | None = None


class Appearance(Accent):
    theme: InterfaceTheme | None = None
    locale: InterfaceLocale | None = None


class ProfileWrite(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    profile_key: str = Field(pattern=r"^[0-9a-f]{64}$")


class AccentUpdate(ProfileWrite):
    accent_color: Color | None


class AppearanceValues(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    accent_color: Color | None = None
    theme: InterfaceTheme | None = None
    locale: InterfaceLocale | None = None


class AppearancePatch(ProfileWrite, AppearanceValues):
    model_config = ConfigDict(json_schema_extra={"minProperties": 2})

    expected: AppearanceValues = Field(default_factory=AppearanceValues)

    @model_validator(mode="after")
    def validate_preferences(self) -> Self:
        changed = self.model_fields_set - {"profile_key", "expected"}
        if not changed:
            raise ValueError("Specify at least one display preference")
        if "expected" in self.model_fields_set and self.expected.model_fields_set != changed:
            raise ValueError("Expected values must cover exactly the changed preferences")
        return self


def _profile_key(user_id: str, settings: Settings) -> str:
    # A precondition for pending writes across account switches. Never used for authentication.
    return hmac.new(
        settings.secret_key.encode(), f"mdhaps-accent:{user_id}".encode(), "sha256"
    ).hexdigest()


async def _owner(request: Request, settings: Settings = Depends(get_settings)) -> str | None:
    # The server-side handle lives for the refresh lifetime. Check the stored pair's
    # expiry and revocation without rotating the handle, extending it, or minting JWTs.
    try:
        pair = await browser_tokens(request, settings)
        payload = decode_token(pair.refresh_token, settings)
        owner = payload.get("sub")
        if payload.get("type") != "refresh" or not payload.get("exp") or not isinstance(owner, str):
            return None
        await validate_token_state(
            pair.refresh_token, payload, settings, paired_access=pair.access_token
        )
        return owner
    except HTTPException as exc:
        if exc.status_code != 401:
            raise
        return None


@router.get("/accent", name="read_accent", response_model=Accent)
@router.get("/appearance")
async def read_appearance(
    owner: str | None = Depends(_owner),
    settings: Settings = Depends(get_settings),
    session: AsyncSession = Depends(get_session),
) -> Appearance:
    if owner is None:
        return Appearance()
    result = await session.execute(
        select(User.accent_color, User.theme, User.locale)
        .where(User.id == owner, User.is_active.is_(True))
    )
    row = result.mappings().one_or_none()
    if row is None:
        return Appearance()
    return Appearance(profile_key=_profile_key(owner, settings), **row)


@router.patch("/appearance")
async def update_appearance(
    value: AppearancePatch,
    owner: str | None = Depends(_owner),
    settings: Settings = Depends(get_settings),
    session: AsyncSession = Depends(get_session),
) -> Appearance:
    if owner is None:
        raise HTTPException(401, "Browser session expired")
    key = _profile_key(owner, settings)
    if not hmac.compare_digest(key, value.profile_key):
        raise HTTPException(409, "The signed-in profile has changed")
    if not settings.is_development:
        await check_store(settings)
    # A field set to null is a reset. Omitted fields may have changed in another tab.
    changes = value.model_dump(exclude_unset=True, exclude={"profile_key", "expected"})
    active_owner = (User.id == owner, User.is_active.is_(True))
    # Match in the UPDATE itself so two requests with the same snapshot cannot race.
    expected = value.expected.model_dump(exclude_unset=True)
    statement = update(User).where(*active_owner)
    for field, previous in expected.items():
        statement = statement.where(getattr(User, field).is_not_distinct_from(previous))
    result = await session.execute(
        statement.values(**changes)
        .returning(User.accent_color, User.theme, User.locale)
    )
    row = result.mappings().one_or_none()
    if row is None:
        if expected and await session.scalar(select(User.id).where(*active_owner)) is not None:
            raise HTTPException(412, "Display preferences have changed")
        raise HTTPException(401, "Browser session expired")
    current = Appearance(profile_key=key, **row)
    await session.commit()
    return current


@router.put("/accent", response_model=Accent)
async def update_accent(
    value: AccentUpdate,
    owner: str | None = Depends(_owner),
    settings: Settings = Depends(get_settings),
    session: AsyncSession = Depends(get_session),
) -> Appearance:
    """Preserve the original color-only contract for older frontends."""
    return await update_appearance(AppearancePatch(**value.model_dump()), owner, settings, session)
