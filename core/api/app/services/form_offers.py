"""Public offer snapshots. No accounts, contact details or form answers in tokens."""

from datetime import timedelta

import jwt

from app.config import get_settings
from app.core.datetimes import utc_now
from app.db.form_models import Form


def audience(form: Form, language: str) -> str:
    return f"form-offer:{form.id}:{form.version}:{language}"


def sign(form: Form, language: str, snapshot: dict) -> str:
    now = utc_now()
    return jwt.encode(
        {
            "aud": audience(form, language),
            "iat": now,
            "exp": now + timedelta(days=1),
            "offer": snapshot,
        },
        get_settings().secret_key,
        algorithm="HS256",
    )


def read(token: str, form: Form, language: str) -> dict | None:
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
    return payload["offer"]
