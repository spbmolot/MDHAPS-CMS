"""Server-defined destinations for leads. Never expose routing details to form authors."""

import asyncio
import base64
import hashlib
import hmac
import http.client
import ipaddress
import json
import re
import smtplib
import ssl
from email.message import EmailMessage
from typing import Any
from urllib.parse import quote, urlsplit

from email_validator import EmailNotValidError, validate_email
from pydantic import SecretStr

from app.config import Settings, crm_field_keys
from app.core.webhooks import UnsafeWebhookURL, _is_public, ensure_public_url

TIMEOUT = 8
TELEGRAM = "https://api.telegram.org"


class Rejected(Exception):
    """Permanent failure. Only fixed reason codes can be persisted."""


def _secret(value: SecretStr | None) -> str:
    return value.get_secret_value() if value else ""


def _valid_url(value: str, *, console: bool = False) -> bool:
    if not value.isascii() or not value.isprintable() or "\\" in value or " " in value:
        return False
    try:
        url = urlsplit(value)
        return bool(
            url.scheme in (("http", "https") if console else ("https",))
            and url.hostname
            and url.port != 0
            and url.username is None
            and not url.fragment
            and (not console or not url.query)
        )
    except ValueError:
        return False


def _valid_email(value: str) -> bool:
    try:
        validate_email(value, check_deliverability=False, allow_smtputf8=False)
    except EmailNotValidError:
        return False
    return value.isascii() and value.isprintable()


def destinations(settings: Settings) -> dict[str, str]:
    """Persist only an opaque routing fingerprint. A changed recipient needs explicit retry."""
    routes = {}
    if (
        settings.form_smtp_host.strip()
        and _valid_email(settings.form_email_from)
        and _valid_email(settings.form_email_to)
        and bool(settings.form_smtp_username) == bool(_secret(settings.form_smtp_password))
    ):
        routes["email"] = [settings.form_smtp_host, settings.form_email_to]
    if re.fullmatch(
        r"\d+:[A-Za-z0-9_-]+", _secret(settings.form_telegram_bot_token)
    ) and re.fullmatch(r"-?\d+|@[A-Za-z0-9_]+", settings.form_telegram_chat_id):
        routes["telegram"] = [settings.form_telegram_chat_id]
    result = {
        channel: hmac.new(
            settings.secret_key.encode(), json.dumps([channel, *route]).encode(), hashlib.sha256
        ).hexdigest()
        for channel, route in routes.items()
    }
    if _valid_url(_secret(settings.form_crm_url)):
        result["crm"] = crm_destination(settings)
    return result


def crm_destination(settings: Settings, *, unconfigured: bool = False) -> str:
    """Pin the CRM contract even when the receiver is temporarily unconfigured."""
    version = settings.form_crm_event_version
    fields = crm_field_keys(settings.form_crm_fields) if version == "v2" else []
    contract = [
        "crm",
        "" if unconfigured else _secret(settings.form_crm_url),
        "" if unconfigured else _secret(settings.form_crm_token),
        version,
        fields,
        settings.form_crm_idempotent,
    ]
    digest = hmac.digest(settings.secret_key.encode(), json.dumps(contract).encode(), "sha256")
    return version + ":" + base64.urlsafe_b64encode(digest).decode()


def legacy_crm_destination(settings: Settings) -> str | None:
    """Recognize an older URL-only v1 receipt when upgrading the queue."""
    if settings.form_crm_event_version != "v1":
        return None
    url = _secret(settings.form_crm_url)
    legacy = hmac.digest(settings.secret_key.encode(), json.dumps(["crm", url]).encode(), "sha256")
    return legacy.hex()


def _notification(settings: Settings, payload: dict[str, Any]) -> str:
    # Do not forward answers, attachments, file names or internal notes in notifications.
    rows = [
        "MDHAPS · " + payload["form_slug"],
        payload["created_at"] + " · " + payload["locale"],
        payload["id"],
    ]
    if _valid_url(settings.form_admin_url, console=True):
        rows.append(
            settings.form_admin_url.rstrip("/") + "/forms?lead=" + quote(payload["id"], safe="")
        )
    return "\n".join(rows)


def _email(settings: Settings, payload: dict[str, Any]) -> None:
    message = EmailMessage()
    message["Subject"] = "MDHAPS · " + payload["form_slug"]
    message["From"] = settings.form_email_from
    message["To"] = settings.form_email_to
    message.set_content(_notification(settings, payload))
    server = (settings.form_smtp_host, settings.form_smtp_port)
    ctx = ssl.create_default_context()
    client: smtplib.SMTP
    if settings.form_smtp_security == "ssl":
        client = smtplib.SMTP_SSL(*server, timeout=TIMEOUT, context=ctx)
    else:
        client = smtplib.SMTP(*server, timeout=TIMEOUT)
    with client:
        if settings.form_smtp_security == "starttls":
            client.starttls(context=ctx)
        if settings.form_smtp_username:
            client.login(settings.form_smtp_username, _secret(settings.form_smtp_password))
        if client.send_message(message):
            raise Rejected("smtp_rejected")


def _post(
    url: str, data: dict[str, Any], headers: dict[str, str], *, telegram: bool, allow_private: bool
) -> None:
    # A bot token is part of the URL. Avoid httpx request logs and URL-bearing tracing spans.
    # HTTPConnection neither follows redirects nor uses an environment-provided HTTP proxy.
    parts = urlsplit(url)
    if not parts.hostname:
        raise Rejected("blocked")
    path = (parts.path or "/") + ("?" + parts.query if parts.query else "")
    conn = http.client.HTTPSConnection(
        parts.hostname, parts.port, timeout=TIMEOUT, context=ssl.create_default_context()
    )
    try:
        conn.connect()
        # Check the actual peer before transmitting any HTTP data, even if DNS changed.
        if not allow_private and not _is_public(ipaddress.ip_address(conn.sock.getpeername()[0])):
            raise Rejected("blocked")
        conn.request(
            "POST",
            path,
            json.dumps(data, ensure_ascii=False).encode(),
            {"Content-Type": "application/json", **headers},
        )
        response = conn.getresponse()
        if not 200 <= response.status < 300:
            if response.status >= 500 or response.status in (408, 425, 429):
                raise OSError("Temporary provider failure")
            raise Rejected("http_rejected")
        if telegram:
            body = json.loads(response.read(65536))
            if not isinstance(body, dict) or body.get("ok") is not True:
                raise Rejected("telegram_rejected")
    finally:
        conn.close()


async def send(channel: str, payload: dict[str, Any], settings: Settings) -> None:
    if channel == "email":
        try:
            await asyncio.to_thread(_email, settings, payload)
        except smtplib.SMTPResponseException as exc:
            # Do not keep retrying rejected credentials or permanent SMTP failures.
            if exc.smtp_code >= 500:
                raise Rejected("smtp_rejected") from None
            raise
        except smtplib.SMTPRecipientsRefused as exc:
            if all(code >= 500 for code, _ in exc.recipients.values()):
                raise Rejected("smtp_rejected") from None
            raise
        return

    headers = {}
    if channel == "crm":
        url = _secret(settings.form_crm_url)
        headers["Idempotency-Key"] = payload["id"]
        token = _secret(settings.form_crm_token)
        if token:
            headers["Authorization"] = "Bearer " + token
        data = payload
    elif channel == "telegram":
        url = TELEGRAM + "/bot" + _secret(settings.form_telegram_bot_token) + "/sendMessage"
        data = {
            "chat_id": settings.form_telegram_chat_id,
            "text": _notification(settings, payload),
            "disable_web_page_preview": True,
        }
    else:
        raise Rejected("unknown_channel")
    allow_private = settings.webhooks_allow_private_networks
    if allow_private is None:
        allow_private = settings.is_development
    try:
        await ensure_public_url(url)
    except UnsafeWebhookURL:
        raise Rejected("blocked") from None
    await asyncio.to_thread(
        _post, url, data, headers, telegram=channel == "telegram", allow_private=allow_private
    )
