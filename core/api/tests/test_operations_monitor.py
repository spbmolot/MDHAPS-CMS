"""End-to-end command tests against an isolated TLS origin and alert sink."""

import importlib.util
import ipaddress
import json
import os
import ssl
import threading
from datetime import UTC, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlsplit

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

SCRIPT = Path(__file__).resolve().parents[3] / "deploy" / "operations" / "monitor.py"
_spec = importlib.util.spec_from_file_location("monitor", SCRIPT)
monitor = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(monitor)


def certificate(tmp_path):
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "monitor.test")])
    now = datetime.now(UTC)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(hours=1))
        .not_valid_after(now + timedelta(hours=1))
        .add_extension(
            x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]),
            critical=False,
        )
        .sign(key, hashes.SHA256())
    )
    pem, private = tmp_path / "local.pem", tmp_path / "key.pem"
    pem.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    private.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(pem, private)
    return context, pem


def healthy():
    return {
        "redis": True,
        "meilisearch": True,
        "scheduler_lag_seconds": 0,
        "jobs": {c: {"pending": 0, "oldest_seconds": 0} for c in ("search", "theme")},
        "webhooks": {"pending": 0, "retrying": 0, "failed": 0},
        "webhook_failures_1h": 0,
    }


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, code, body=None, mime="application/json", **headers):
        self.send_response(code)
        self.send_header("Content-Type", mime)
        for name, value in headers.items():
            self.send_header(name, value)
        self.end_headers()
        if body is not None:
            self.wfile.write((json.dumps(body) if isinstance(body, dict) else body).encode())

    def handle_request(self):
        s = self.server
        method, path = self.command, urlsplit(self.path).path
        raw = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        body = json.loads(raw) if raw else None
        s.calls.append((method, path))
        if path in s.errors:
            return self.reply(s.errors[path], "untrusted-body")
        if self.headers.get("X-API-Key") and path != "/api/health/operations":
            return self.reply(403)
        if path == "/alert":
            s.events.append(body)
            return self.reply(204)
        if path in {"/", "/admin/login"}:
            prefix = "/admin" if path.startswith("/admin") else ""
            url = prefix + "/_next/static/"
            return self.reply(
                200,
                f'<script src="{url}app.js"></script><link rel="stylesheet" href="{url}app.css">',
                "text/html",
            )
        if path == "/admin":
            return self.reply(307, Location="/admin/dashboard")
        if path.endswith(".js"):
            return self.reply(200, "app()", "application/javascript")
        if path.endswith(".css"):
            return self.reply(200, "body {}", "text/css")
        if path in ("/api/health/ready", "/api/health/editorial", "/api/health/live"):
            return self.reply(
                200, {"status": "ready", "checks": {"sessions": True, "database": True},
                      "search_enabled": s.metrics.get("search_enabled", True)}
            )
        if path == "/api/health/operations" and self.headers.get("X-API-Key") == "monitor-key":
            return self.reply(200, s.metrics)
        if path == "/api/content/post" and method == "GET":
            return self.reply(200, {"items": []})
        if path.startswith("/api/auth/") or method != "GET":
            if self.headers.get("Origin") != s.url or self.headers.get("X-MDHAPS-Session") != "1":
                return self.reply(403)
            if path == "/api/auth/session/login" and body.get("password") == "test-password":
                return self.reply(200, {}, **{"Set-Cookie": "session=a; Secure; HttpOnly; Path=/"})
            if self.headers.get("Cookie") != "session=a":
                return self.reply(401)
            if path == "/api/auth/me":
                return self.reply(
                    200, {"email": "editor@example.test", "permissions": s.permissions}
                )
            if path in ("/api/auth/session/refresh", "/api/auth/session/logout"):
                return self.reply(200, {})
            if (
                method == "POST"
                and path == "/api/content/post"
                and body.get("status") == "published"
            ):
                s.post = body
                return self.reply(201, s.post)
            if method == "DELETE" and path == "/api/content/post/" + s.post["slug"]:
                s.post = None
                return self.reply(204)
        if "session=" in self.headers.get("Cookie", ""):
            return self.reply(401)
        if s.post:
            if path == "/api/content/post/" + s.post["slug"]:
                return self.reply(200, s.post)
            if path == "/blog/" + s.post["slug"]:
                return self.reply(200, s.post["fields"]["title"], "text/html")
            if path == "/api/search" and s.post["fields"]["title"] in self.path:
                return self.reply(200, {"hits": [s.post]})
        return self.reply(404)

    do_GET = do_POST = do_DELETE = handle_request


@pytest.fixture
def site(tmp_path, monkeypatch):
    monkeypatch.setattr(monitor.shutil, "disk_usage", lambda _: SimpleNamespace(total=100, free=55))
    for name in tuple(os.environ):
        if name.startswith("MDHAPS_MONITOR_"):
            monkeypatch.delenv(name)
    tls, pem = certificate(tmp_path)
    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        server.socket = tls.wrap_socket(server.socket, server_side=True)
        server.url = f"https://127.0.0.1:{server.server_port}"
        server.events, server.calls, server.errors = [], [], {}
        server.metrics, server.post = healthy(), None
        server.permissions = ["content:publish", "content:delete"]
        server.marker = tmp_path / "backup.json"
        server.marker.write_text(json.dumps({"completed_at": datetime.now(UTC).isoformat()}))
        server.state = tmp_path / "alerts.json"
        config = {
            "URL": server.url,
            "CA_FILE": str(pem),
            "EMAIL": "editor@example.test",
            "PASSWORD": "test-password",
            "API_KEY": "monitor-key",
            "OWNER": "ops",
            "ALERT_URL": server.url + "/alert?token=sample-secret",
            "BACKUP_MARKER": str(server.marker),
            "STATE": str(server.state),
            "DISK": str(tmp_path),
            "DISK_MIN_PERCENT": 1,
        }
        path = tmp_path / "config.json"
        path.write_text(json.dumps({"MDHAPS_MONITOR_" + k: v for k, v in config.items()}))
        monkeypatch.setenv("MDHAPS_MONITOR_CONFIG", str(path))
        worker = threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True)
        worker.start()
        try:
            yield server
        finally:
            server.shutdown()
            worker.join()


def test_public_https_and_admin_assets(site, monkeypatch, capsys):
    assert monitor.main(["public"]) == 0
    assert ("GET", "/admin") in site.calls
    assert ("GET", "/admin/_next/static/app.css") in site.calls
    assert ("GET", "/_next/static/app.js") in site.calls
    assert all(method == "GET" for method, _ in site.calls)
    site.errors["/admin/_next/static/app.js"] = 404
    assert monitor.main(["public"]) == 1
    assert "received 404" in capsys.readouterr().out
    site.calls.clear()
    monkeypatch.delenv("MDHAPS_MONITOR_CONFIG")
    assert monitor.main(["public", "--url", site.url]) == 1
    assert monitor.main(["public", "--url", "http://example.test", "--allow-loopback-http"]) == 1
    assert not site.calls


@pytest.mark.parametrize("search_error", [False, True])
def test_accept_cookie_refresh_and_cleanup(site, search_error, capsys):
    if search_error:
        site.errors["/api/search"] = 503
    assert monitor.main(["accept"]) == int(search_error)
    assert ("POST", "/api/auth/session/refresh") in site.calls
    assert site.calls.count(("GET", "/api/auth/me")) == 2
    assert ("GET", "/api/search") in site.calls
    assert any(method == "DELETE" for method, _ in site.calls)
    assert site.calls[-1] == ("POST", "/api/auth/session/logout")
    assert not site.post
    assert "untrusted-body" not in capsys.readouterr().out


def test_accept_requires_cleanup_permission(site):
    site.permissions.remove("content:delete")
    assert monitor.main(["accept"]) == 1
    assert ("POST", "/api/content/post") not in site.calls
    assert site.calls[-1] == ("POST", "/api/auth/session/logout")


def test_disabled_search_and_uncached_theme_do_not_raise_alerts(site):
    site.metrics.update(search_enabled=False, meilisearch=False)
    site.metrics["jobs"]["search"]["oldest_seconds"] = 86400
    site.metrics["jobs"]["theme"].update(enabled=False, pending=200)
    assert monitor.main(["check"]) == 0
    assert not site.events
    assert monitor.main(["accept"]) == 0
    assert ("GET", "/api/search") not in site.calls
    assert any(method == "DELETE" for method, _ in site.calls)
    assert not site.post
    assert site.calls[-1] == ("POST", "/api/auth/session/logout")
    site.metrics["search_enabled"] = True
    assert monitor.main(["check"]) == 1
    assert {e["check"] for e in site.events} == {"search", "meilisearch"}


def test_notifications_are_read_only_deduplicated_and_resolved(site, monkeypatch):
    assert monitor.main(["check"]) == 0
    assert not site.events
    site.metrics.update(redis=False, meilisearch=False, scheduler_lag_seconds=120)
    site.metrics["jobs"]["theme"]["pending"] = 100
    site.metrics["jobs"]["search"]["oldest_seconds"] = 300
    site.metrics["webhooks"]["failed"] = 1
    site.metrics["webhook_failures_1h"] = 1
    site.marker.write_text(
        json.dumps({"completed_at": (datetime.now(UTC) - timedelta(hours=31)).isoformat()})
    )
    monkeypatch.setenv("MDHAPS_MONITOR_DISK_MIN_PERCENT", "100")
    assert monitor.main(["check"]) == 1
    incidents = {
        "theme",
        "search",
        "webhooks",
        "scheduler",
        "redis",
        "meilisearch",
        "backup",
        "disk",
    }
    assert {e["check"] for e in site.events} == incidents
    assert all(
        e["status"] == "firing" and e["owner"] == "ops" and not e["test"] for e in site.events
    )
    assert all(e["runbook"].endswith("#" + e["check"]) for e in site.events)
    assert monitor.main(["check"]) == 1
    assert len(site.events) == len(incidents)
    site.errors["/api/health/operations"] = 503
    assert monitor.main(["check"]) == 1
    assert len(site.events) == len(incidents) + 1
    assert site.events[-1]["check"] == "operations"
    site.events.clear()
    site.metrics = healthy()
    site.metrics["webhooks"]["failed"] = 1
    site.errors.clear()
    site.marker.write_text(json.dumps({"completed_at": datetime.now(UTC).isoformat()}))
    monkeypatch.delenv("MDHAPS_MONITOR_DISK_MIN_PERCENT")
    assert monitor.main(["check"]) == 0
    assert {e["check"] for e in site.events} == incidents | {"operations"}
    assert all(e["status"] == "resolved" for e in site.events)
    assert all(method == "GET" or path == "/alert" for method, path in site.calls)
    assert json.loads(site.state.read_text()) == {}


def test_scheduled_jobs_use_only_the_protected_file(site, monkeypatch):
    monkeypatch.setenv("MDHAPS_MONITOR_API_KEY", "wrong-key")
    monkeypatch.setenv("MDHAPS_MONITOR_ALERT_URL", "http://invalid.invalid")
    assert monitor.main(["check", "--config-only"]) == 0
    assert not site.events
    for template in ("mdhaps-monitor.service", "mdhaps-monitor.xml"):
        task = (SCRIPT.parent / template).read_text()
        assert " check --config " in task and "--config-only" in task
        assert "MDHAPS_MONITOR_API_KEY" not in task and "MDHAPS_MONITOR_PASSWORD" not in task


def test_alert_retries_and_test_event_isolation(site, capsys):
    site.marker.unlink()
    site.errors["/alert"] = 502
    assert monitor.main(["check"]) == 1
    assert not site.state.exists()
    site.errors.clear()
    assert monitor.main(["check"]) == 1
    assert list(json.loads(site.state.read_text())) == ["backup"]
    assert monitor.main(["test-alert"]) == 0
    assert [(e["status"], e["test"]) for e in site.events] == [
        ("firing", False),
        ("firing", True),
        ("resolved", True),
    ]
    assert list(json.loads(site.state.read_text())) == ["backup"]
    output = capsys.readouterr().out + json.dumps(site.events)
    assert all(
        s not in output for s in ("monitor-key", "sample-secret", "untrusted-body", "test-password")
    )


def test_peak_explicit_bounded_and_reports_percentiles(site, capsys):
    assert monitor.main(["peak", "--rps", "101"]) == 1
    assert not site.calls
    capsys.readouterr()
    assert monitor.main(["peak", "--seconds", "1", "--rps", "4", "--concurrency", "2"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["requests"] == 4 and result["failed"] == 0 and result["missed"] == 0
    assert 0 < result["p50_ms"] <= result["p95_ms"] <= result["p99_ms"]
    assert all(method == "GET" for method, _ in site.calls)
