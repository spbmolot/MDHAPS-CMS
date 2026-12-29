"""Public offer snapshots. No accounts, contact details or form answers in tokens."""

import hashlib
from datetime import timedelta
from typing import Any

import jwt

from app.config import get_settings
from app.core.datetimes import utc_now
from app.db.form_models import Form


def audience(form: Form, language: str) -> str:
    return f"form-offer:{form.id}:{form.version}:{language}"


def reference(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def sign(form: Form, language: str, snapshot: dict[str, Any], previous: str | None = None) -> str:
    now = utc_now()
    return jwt.encode(
        {
            "aud": audience(form, language),
            "iat": now,
            "exp": now + timedelta(days=1),
            "offer": snapshot,
            "compare": reference(previous) if previous else None,
        },
        get_settings().secret_key,
        algorithm="HS256",
    )


def claim(token: str, form: Form, language: str) -> tuple[dict[str, Any], str | None] | None:
    try:
        payload = jwt.decode(
            token,
            get_settings().secret_key,
            algorithms=["HS256"],
            audience=audience(form, language),
            options={"require": ["iat", "exp", "aud", "offer"]},
        )
    except jwt.InvalidTokenError:
        return None
    return payload["offer"], payload.get("compare")


def read(token: str, form: Form, language: str) -> dict[str, Any] | None:
    decoded = claim(token, form, language)
    return decoded[0] if decoded else None
