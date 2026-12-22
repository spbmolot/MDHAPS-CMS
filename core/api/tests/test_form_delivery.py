"""Lead delivery tests. All external transports are replaced before calling them."""

import asyncio
import json
import smtplib
from datetime import timedelta
from unittest.mock import AsyncMock, MagicMock

import pytest
from pydantic import SecretStr
from sqlalchemy import select

from app.config import get_settings
from app.core import webhooks
from app.core.datetimes import normalize_datetime_to_utc, utc_now
from app.db.delivery_models import FormDelivery
from app.db.form_models import Form, Lead
from app.db.session import get_session_context
from app.services import form_channels as channels
from app.services import form_delivery as delivery


@pytest.fixture
def configured(monkeypatch):
    settings = get_settings().model_copy(
        update={
            "form_email_from": "forms@example.org",
            "form_email_to": "desk@example.org",
            "form_smtp_host": "smtp.example.org",
            "form_smtp_username": "outbox",
            "form_smtp_password": SecretStr("test-pass"),
            "form_crm_url": SecretStr("https://crm.example.org/lead?key=private"),
            "form_crm_token": SecretStr("crm-secret"),
            "form_telegram_bot_token": SecretStr("12345:telegram-secret"),
            "form_telegram_chat_id": "-1000987",
            "form_admin_url": "https://agency.example.org/admin/",
            "webhooks_allow_private_networks": False,
        }
    )
    monkeypatch.setattr(delivery, "get_settings", lambda: settings)
    monkeypatch.setattr(webhooks, "get_settings", lambda: settings)
    monkeypatch.setattr(channels.http.client, "HTTPSConnection", MagicMock())
    monkeypatch.setattr(channels.smtplib, "SMTP", MagicMock())
    monkeypatch.setattr(channels.smtplib, "SMTP_SSL", MagicMock())
    return settings


@pytest.fixture
def payload():
    return {
        "id": "lead-123",
        "locale": "ja",
        "form_slug": "consultation",
        "created_at": "2026-12-01T12:00:00+00:00",
        "values": {"email": "visitor@example.org", "name": "山田"},
    }


def test_off_by_default_and_no_sensitive_channels_in_availability(configured):
    assert channels.destinations(get_settings()) == {}
    assert delivery.configured_channels() == ["email", "telegram", "crm"]
    shown = repr(configured) + repr(channels.destinations(configured))
    for text in ("crm-secret", "telegram-secret", "key=private", "test-pass", "desk@example.org"):
        assert text not in shown
    configured.form_email_to = "a@example.org\r\nBcc: visitor@example.org"
    configured.form_telegram_bot_token = SecretStr("123:bot/post")
    for url in (
        "http://crm.example.org",
        "https://user:pass@crm.example.org",
        "https://example.org/#x",
        "https://example.org:65536",
        "https://example.org\r\nX-Test: 1",
    ):
        configured.form_crm_url = SecretStr(url)
        assert delivery.configured_channels() == []


@pytest.mark.parametrize("security", ["starttls", "ssl"])
async def test_smtp_encrypted_operator_notification(configured, payload, security):
    configured.form_smtp_security = security
    ctor = channels.smtplib.SMTP if security == "starttls" else channels.smtplib.SMTP_SSL
    smtp = ctor.return_value
    smtp.send_message.return_value = {}
    await channels.send("email", payload, configured)
    smtp.login.assert_called_once_with("outbox", "test-pass")
    if security == "starttls":
        assert smtp.method_calls[0][0] == "starttls"
    else:
        assert "context" in ctor.call_args.kwargs
        smtp.starttls.assert_not_called()
    message = smtp.send_message.call_args.args[0]
    assert message["To"] == "desk@example.org"
    assert "consultation" in message["Subject"]
    body = message.get_content()
    assert "https://agency.example.org/admin/forms?lead=lead-123" in body
    assert "visitor@example.org" not in body
    assert "山田" not in body

    smtp.login.side_effect = smtplib.SMTPAuthenticationError(535, b"credentials rejected")
    with pytest.raises(channels.Rejected):
        await channels.send("email", payload, configured)
    smtp.login.side_effect = smtplib.SMTPResponseException(421, b"try later")
    with pytest.raises(smtplib.SMTPResponseException):
        await channels.send("email", payload, configured)
    smtp.login.side_effect = None
    smtp.send_message.side_effect = smtplib.SMTPRecipientsRefused(
        {"desk@example.org": (550, b"mailbox not found")}
    )
    with pytest.raises(channels.Rejected):
        await channels.send("email", payload, configured)


async def test_https_private_target_and_rebinding_guard(configured, payload, monkeypatch):
    resolver = AsyncMock(return_value=[(None, None, None, None, ("127.0.0.1", 443))])
    monkeypatch.setattr(asyncio.get_running_loop(), "getaddrinfo", resolver)
    ctor = channels.http.client.HTTPSConnection
    with pytest.raises(channels.Rejected):
        await channels.send("crm", payload, configured)
    ctor.assert_not_called()

    resolver.return_value = [(None, None, None, None, ("8.8.8.8", 443))]
    conn = ctor.return_value
    conn.sock.getpeername.return_value = ("::ffff:127.0.0.1", 443)
    with pytest.raises(channels.Rejected):
        await channels.send("crm", payload, configured)
    conn.request.assert_not_called()
    conn.close.assert_called_once()


async def test_crm_and_telegram_contracts(configured, payload, monkeypatch, caplog):
    monkeypatch.setattr(channels, "ensure_public_url", AsyncMock())
    ctor = channels.http.client.HTTPSConnection
    conn = ctor.return_value
    conn.sock.getpeername.return_value = ("8.8.8.8", 443)
    response = conn.getresponse.return_value
    response.status = 202
    await channels.send("crm", payload, configured)
    method, path, content, headers = conn.request.call_args.args
    assert method == "POST" and path == "/lead?key=private"
    assert headers["Idempotency-Key"] == payload["id"]
    assert headers["Authorization"] == "Bearer crm-secret"
    assert json.loads(content) == payload
    response.status = 307
    with pytest.raises(channels.Rejected):
        await channels.send("crm", payload, configured)
    assert conn.request.call_count == 2  # A redirect never receives this lead.
    response.status = 503
    with pytest.raises(OSError):
        await channels.send("crm", payload, configured)

    response.status = 200
    response.read.return_value = b'{"ok":true}'
    await channels.send("telegram", payload, configured)
    assert ctor.call_args.args[0] == "api.telegram.org"
    method, path, content, headers = conn.request.call_args.args
    assert method == "POST" and path == "/bot12345:telegram-secret/sendMessage"
    assert "Authorization" not in headers
    data = json.loads(content)
    assert data["chat_id"] == "-1000987" and data["disable_web_page_preview"] is True
    assert "lead-123" in data["text"] and "visitor@example.org" not in data["text"]
    response.read.return_value = b'{"ok": false}'
    with pytest.raises(channels.Rejected):
        await channels.send("telegram", payload, configured)
    assert "telegram-secret" not in caplog.text
    assert "crm-secret" not in caplog.text


async def _seed(selected=("crm",), *, commit=True):
    async with get_session_context() as session:
        form = Form(
            slug="consultation",
            title={"en": "Consultation"},
            description={},
            submit_label={},
            fields=[],
            channels=list(selected),
            published=True,
        )
        session.add(form)
        await session.flush()
        lead = Lead(
            form_id=form.id,
            form_title=form.title,
            form_slug=form.slug,
            form_version=1,
            fields=[{"type": "text", "key": "name"}, {"type": "file", "key": "resume"}],
            values={"name": "山田", "resume": "private-file.pdf"},
            history=[],
            locale="ja",
            note="private note",
            consent_at=utc_now(),
        )
        session.add(lead)
        await session.flush()
        delivery.enqueue(session, lead.id, selected)
        await session.flush()
        if commit:
            await session.commit()
        return lead.id


async def _jobs():
    async with get_session_context() as session:
        return list(await session.scalars(select(FormDelivery).order_by(FormDelivery.channel)))


async def test_commit_deduplication_and_external_payload(api, configured, monkeypatch):
    send = AsyncMock()
    monkeypatch.setattr(channels, "send", send)
    await _seed(commit=False)
    assert await _jobs() == []
    key = await _seed(["crm", "email", "telegram", "crm"])
    send.assert_not_called()
    await delivery.run_pending(configured)
    await delivery.run_pending(configured)
    async with get_session_context() as session:
        assert (await delivery.deliveries(session, [key])) == {
            key: [
                {"channel": channel, "status": "sent", "attempts": 1}
                for channel in ("crm", "email", "telegram")
            ]
        }
        assert await delivery.retry(session, key) == 0
    assert send.await_count == 3
    for request in send.await_args_list:
        payload = request.args[1]
        assert payload["id"] == key and payload["values"] == {"name": "山田"}
        assert "private" not in str(payload)
        assert payload["created_at"].endswith("+00:00")


async def test_retry_keeps_lease_and_does_not_reveal_remote_errors(
    api, configured, monkeypatch, caplog
):
    send = AsyncMock(side_effect=OSError("token-and-personal-data"))
    monkeypatch.setattr(channels, "send", send)
    key = await _seed()
    now = utc_now() + timedelta(seconds=1)
    monkeypatch.setattr(delivery, "utc_now", lambda: now)
    for attempt, delay in enumerate(delivery.BACKOFF, 1):
        await delivery.run_pending(configured)
        (job,) = await _jobs()
        assert job.status == "pending" and job.attempts == attempt
        assert normalize_datetime_to_utc(job.next_attempt_at) == now + timedelta(seconds=delay)
        await delivery.run_pending(configured)
        assert send.await_count == attempt
        now += timedelta(seconds=delay)
    await delivery.run_pending(configured)
    (job,) = await _jobs()
    assert job.status == "failed" and job.attempts == delivery.MAX_ATTEMPTS
    assert "token-and-personal-data" not in caplog.text and job.error == "unavailable"
    async with get_session_context() as session:
        assert await delivery.retry(session, key) == 1
        await session.commit()
    send.side_effect = None
    await delivery.run_pending(configured)
    (job,) = await _jobs()
    assert job.status == "sent" and job.attempts == 1
    assert {entry.args[1]["id"] for entry in send.await_args_list} == {key}


async def test_crash_recovery_and_stale_worker_cannot_override_new_attempt(
    api, configured, monkeypatch
):
    await _seed()
    (job,) = await _jobs()
    now = utc_now() + timedelta(seconds=1)
    monkeypatch.setattr(delivery, "utc_now", lambda: now)
    claims = await asyncio.gather(
        delivery._claim(job.id, configured), delivery._claim(job.id, configured)
    )
    assert claims.count(None) == 1
    first, _ = next(item for item in claims if item)
    now += delivery.LEASE
    second, _ = await delivery._claim(job.id, configured)
    assert second.attempts == 2
    await delivery._finish(first, None)
    (current,) = await _jobs()
    assert current.status == "pending"
    await delivery._finish(second, None)
    (current,) = await _jobs()
    assert current.status == "sent"


async def test_changed_destination_missing_channel_and_spam(api, configured, monkeypatch):
    send = AsyncMock()
    monkeypatch.setattr(channels, "send", send)
    configured.form_email_to = ""
    key = await _seed(["email", "crm"])
    configured.form_crm_url = SecretStr("https://other.example.org")
    await delivery.run_pending(configured)
    assert [item.status for item in await _jobs()] == ["failed", "failed"]
    send.assert_not_called()
    async with get_session_context() as session:
        assert await delivery.retry(session, key) == 1
        lead = await session.get(Lead, key)
        lead.status = "spam"
        await session.commit()
    await delivery.run_pending(configured)
    send.assert_not_called()
    async with get_session_context() as session:
        assert await delivery.retry(session, key) == 0
        await delivery.remove(session, key)
        await session.commit()
    assert await _jobs() == []


async def test_cancellation_beats_in_flight_results(api, configured, monkeypatch):
    key = await _seed()
    (job,) = await _jobs()
    claimed, _ = await delivery._claim(job.id, configured)
    async with get_session_context() as session:
        await delivery.cancel(session, key)
        await session.commit()
    await delivery._finish(claimed, None)
    (current,) = await _jobs()
    assert current.status == "failed" and current.error == "spam"
