"""Central audit-log writing and secret redaction helpers."""

from datetime import date, datetime
from typing import Any

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.audit import AuditLog

REDACTED = "[redacted]"

# Substrings, not exact names: nested callers use spellings such as
# current_password, webhook_secret, access_token and plugin_api_key.
SENSITIVE_KEY_PARTS = (
    "password",
    "secret",
    "token",
    "api_key",
    "authorization",
    "key_hash",
)
# The generated API key is called just "key" in APIKeyCreateResponse; these
# spellings do not contain api_key but must still never reach the audit table.
SENSITIVE_EXACT_KEYS = {"key", "full_key", "raw_key", "access_key", "private_key"}


def _is_sensitive_key(key: object) -> bool:
    normalized = str(key).lower()
    # JSON callers often use camelCase (apiKey/keyHash) or hyphens; compare a
    # separator-free form so those spellings cannot bypass redaction.
    compact = normalized.replace("_", "").replace("-", "").replace(" ", "")
    compact_parts = tuple(part.replace("_", "") for part in SENSITIVE_KEY_PARTS)
    compact_exact = {part.replace("_", "") for part in SENSITIVE_EXACT_KEYS}
    return any(part in compact for part in compact_parts) or compact in compact_exact


def redact_payload(value: Any, *, _key: object = None) -> Any:
    """Return a JSON-safe copy of value with secret-bearing keys recursively redacted.

    Redaction happens before persistence rather than only at response time, so a
    caller cannot accidentally store a raw password, API key, token or webhook /
    plugin secret even when it passes a raw request body as the payload.
    """
    if _key is not None and _is_sensitive_key(_key):
        return REDACTED
    if isinstance(value, dict):
        return {
            str(key): redact_payload(item, _key=key)
            for key, item in value.items()
        }
    if isinstance(value, list | tuple | set):
        return [redact_payload(item) for item in value]
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if value is None or isinstance(value, str | int | float | bool):
        return value
    if hasattr(value, "model_dump"):
        return redact_payload(value.model_dump())
    return str(value)


def _actor_user_id(actor: Any) -> str | None:
    if actor is None or getattr(actor, "auth_type", None) == "api_key":
        return None
    # TokenData uses user_id; a User object (notably login, before tokens exist)
    # uses id. Both are accepted, while None remains the system actor.
    return getattr(actor, "user_id", None) or getattr(actor, "id", None)


def _actor_api_key_id(actor: Any) -> str | None:
    if actor is None or getattr(actor, "auth_type", None) != "api_key":
        return None
    return getattr(actor, "api_key_id", None)


def _actor_label(actor: Any) -> str | None:
    """Immutable human-readable actor snapshot; never a secret or key hash."""
    if actor is None:
        return None
    if getattr(actor, "auth_type", None) == "api_key":
        name = getattr(actor, "api_key_name", None)
        return f"API key: {name}" if name else "API key"
    return getattr(actor, "email", None)


def request_ip(request: Request | None) -> str | None:
    """Client address for audit rows when the endpoint has a Request.

    TestClient and some unusual ASGI servers omit scope["client"]; the row still
    records that the value was unknown rather than looking like a system action.
    """
    if request is None:
        return None
    if request.client is not None:
        return request.client.host
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",", 1)[0].strip()
    return "unknown"


def record_audit(
    session: AsyncSession,
    actor: Any,
    action: str,
    entity_type: str,
    entity_id: str | None,
    payload: dict[str, Any] | None = None,
    ip: str | None = None,
) -> AuditLog:
    """Add an audit row to the current transaction and return it.

    The helper deliberately does not commit: endpoint rows are committed with
    the mutation itself by get_session (or by the endpoint's existing commit),
    while login failure paths commit explicitly because raising HTTPException
    would otherwise roll the row back.
    """
    entry = AuditLog(
        user_id=_actor_user_id(actor),
        api_key_id=_actor_api_key_id(actor),
        actor_label=_actor_label(actor),
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        payload=redact_payload(payload) if payload is not None else None,
        ip=ip,
    )
    session.add(entry)
    return entry
