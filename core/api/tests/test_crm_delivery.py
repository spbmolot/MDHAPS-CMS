"""A real loopback HTTPS CRM commits the first lead, then loses its response."""

import asyncio
import ipaddress
import json
import os
import socket
import sqlite3
import ssl
from contextlib import closing
from datetime import timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
from types import SimpleNamespace

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from pydantic import SecretStr, ValidationError

from app.config import Settings, get_settings
from app.core.datetimes import utc_now
from app.services import form_channels, form_delivery
from tests.test_content_types import create_type
from tests.test_form_catalog import options, seed
from tests.test_forms import LEADS, create, definition, field, send, visitor
from tests.test_i18n import create_locale
from tests.test_studio_shared import STUDIO


@pytest.fixture
def crm(tmp_path, monkeypatch):
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "CRM test")])
    now = utc_now()
    certificate = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=1))
        .not_valid_after(now + timedelta(hours=1))
        .add_extension(
            x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]),
            critical=False,
        )
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()), critical=False)
        .add_extension(
            x509.KeyUsage(True, False, False, False, False, True, True, False, False), critical=True
        )
        .sign(key, hashes.SHA256())
    )
    cert, pem = tmp_path / "test.crt", tmp_path / "test.key"
    cert.write_bytes(certificate.public_bytes(serialization.Encoding.PEM))
    pem.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )
    tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.load_cert_chain(cert, pem)
    # Scope trust in the throwaway certificate to the channel transport alone.
    client_context = ssl.create_default_context(cafile=str(cert))
    monkeypatch.setattr(
        form_channels, "ssl", SimpleNamespace(create_default_context=lambda: client_context)
    )

    path = tmp_path / "crm.sqlite"
    with closing(sqlite3.connect(path)) as db:
        db.execute("CREATE TABLE leads (id TEXT PRIMARY KEY, body BLOB NOT NULL)")
    requests = []

    class Receiver(BaseHTTPRequestHandler):
        def do_POST(self):
            body = self.rfile.read(int(self.headers["Content-Length"]))
            token = self.headers["Idempotency-Key"]
            if self.path != "/lead" or not token or token != json.loads(body)["id"]:
                self.send_error(400)
                return
            requests.append((token, body))
            with closing(sqlite3.connect(path)) as db, db:
                db.execute("INSERT OR IGNORE INTO leads VALUES (?,?)", (token, body))
                saved = db.execute("SELECT body FROM leads WHERE id=?", (token,)).fetchone()[0]
            if len(requests) == 1:
                self.connection.shutdown(socket.SHUT_RDWR)
                return
            self.send_response(200 if body == saved else 409)
            self.end_headers()

        def log_message(self, *args):
            pass

    with HTTPServer(("127.0.0.1", 0), Receiver) as server:
        server.socket = tls.wrap_socket(server.socket, server_side=True)
        settings = get_settings()
        monkeypatch.setattr(
            settings, "form_crm_url", SecretStr(f"https://127.0.0.1:{server.server_port}/lead")
        )
        monkeypatch.setattr(settings, "form_crm_event_version", "v2")
        monkeypatch.setattr(settings, "form_crm_fields", ["project"])
        monkeypatch.setattr(settings, "webhooks_allow_private_networks", True)
        task = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        task.start()
        try:
            yield SimpleNamespace(settings=settings, requests=requests, db=path)
        finally:
            server.shutdown()
            task.join(5)


def submit_studio(api, *, full_catalog=False):
    client, admin = api
    schema = json.loads((STUDIO / "site.json").read_text("utf8"))["types"]["service"]
    create_type(client, admin, {"name": "service", **schema})
    create_locale(client, admin, "fr", "French", "Français")
    fields = {"title": "Дом", "summary": "Проект", "specialist": "vera", "minimum_weeks": 12}
    path = "/api/content/service"
    created = client.post(
        path, headers=admin, json={"slug": "house", "fields": fields, "status": "published"}
    )
    assert created.status_code == 201, created.text
    translated = client.post(
        "/api/i18n/content/service/house/translations",
        headers=admin,
        json={
            "locale_code": "fr",
            "status": "published",
            "fields": {"title": "Maison", "summary": "Projet"},
        },
    )
    assert translated.status_code == 201, translated.text
    create(api, definition(field("project", "service"), field("email", "email"), channels=["crm"]))
    if full_catalog:
        # The translated Studio service plus the synthetic catalogue make 10,000.
        asyncio.run(seed(9999))
    matches = options(client, locale="fr", q="Maison")["options"]
    assert [item["value"] for item in matches] == ["house"]
    offer = matches[0]["offer"]
    assert offer["duration"] == "À partir de 12 semaines"
    data = visitor(client, locale="fr")
    data["values"]["project"] = "house"
    data["offers"] = {"project": {"current": offer["token"]}}
    data["catalog_version"] = 2
    result = send(client, data)
    assert result.status_code == 201, result.text
    lead = client.get(LEADS, headers=admin).json()["items"][0]
    assert lead["fields"][0]["offer"]["duration"] == offer["duration"]
    # The editor changes the live service *after* the customer has submitted the form.
    assert client.put(
        path + "/house", headers=admin, json={"fields": {"minimum_weeks": 16}}
    ).is_success
    assert (
        client.get(path + "/house?studio_locale=fr").json()["fields"]["duration"]
        == "À partir de 16 semaines"
    )
    return lead["id"]


@pytest.mark.parametrize("verified", [True, False], ids=["deduplicating", "manual"])
def test_response_loss_after_commit_preserves_the_accepted_terms(api, crm, monkeypatch, verified):
    client, admin = api
    monkeypatch.setattr(crm.settings, "form_crm_idempotent", verified)
    lead_id = submit_studio(api, full_catalog=verified and os.getenv("MDHAPS_FORM_SCALE") == "1")
    path = LEADS + "/" + lead_id
    now = utc_now() + timedelta(seconds=1)
    monkeypatch.setattr(form_delivery, "utc_now", lambda: now)

    def state():
        return client.get(path, headers=admin).json()["deliveries"][0]

    asyncio.run(form_delivery.run_pending(crm.settings))
    assert len(crm.requests) == 1
    assert state()["status"] == ("pending" if verified else "reconcile")
    now += timedelta(hours=1)
    asyncio.run(form_delivery.run_pending(crm.settings))
    if verified:
        assert len(crm.requests) == 2 and crm.requests[0] == crm.requests[1]
    else:
        assert client.post(path + "/retry", headers=admin).json() == {"queued": 0}
        decision = {"decision": "received", "attempts": 1}
        assert client.post(path + "/reconcile", headers=admin, json=decision).status_code == 200
        assert client.post(path + "/reconcile", headers=admin, json=decision).status_code == 409
        asyncio.run(form_delivery.run_pending(crm.settings))
        assert len(crm.requests) == 1
    assert state() == {"channel": "crm", "attempts": len(crm.requests), "status": "sent"}
    with closing(sqlite3.connect(crm.db)) as db:
        assert db.execute("SELECT id,body FROM leads").fetchall() == [crm.requests[0]]
    key, raw = crm.requests[0]
    event = json.loads(raw)
    assert key == lead_id == event["id"]
    assert event["event"] == "lead.created" and event["version"] == 2
    assert event["locale"] == "fr" and event["form_version"] == 1
    assert event["values"] == {"project": "house"}
    assert set(event["offers"]) == {"project"}
    terms = event["offers"]["project"]
    assert terms["title"] == "Maison" and terms["duration"] == "À partir de 12 semaines"
    assert terms["version"] == terms["translation_version"] == 1
    assert terms["minimum_weeks"] == 12
    assert (
        "token" not in terms and "email" not in event["values"] and b"reader@example.org" not in raw
    )


def test_server_settings_and_exact_allowlist(monkeypatch):
    for value in ("service,email,service", '["email","service"]'):
        monkeypatch.setenv("FORM_CRM_FIELDS", value)
        settings = Settings()
        assert settings.form_crm_fields == ["email", "service"]
        assert settings.form_crm_event_version == "v1"
        assert settings.form_crm_idempotent is False
    for value in ("*", "email,", "lead.note", "a" * 41, "Email"):
        monkeypatch.setenv("FORM_CRM_FIELDS", value)
        with pytest.raises(ValidationError):
            Settings()
