"""Public import transport and proof rules, with no outbound network traffic."""
from __future__ import annotations

import http.client
import io
import json
import socket
import ssl
import time
from unittest.mock import MagicMock, Mock
from urllib.parse import urlsplit

import dns.resolver
import pytest

from app.services import domain_proof as proof

SITE = "https://news.example.org/blog"
HOST = "news.example.org"
HOME = "/blog/"
TOKEN = "a" * 43
PUBLIC = "93.184.216.34"
V6 = "2606:4700:4700::1111"
MARKER = "mdhaps-site-verification=" + TOKEN
META = f'<meta name="mdhaps-site-verification" content="{TOKEN}">'
JSON = json.dumps({"proof": TOKEN}).encode()


@pytest.fixture(autouse=True)
def isolate(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        dns.resolver, "resolve_name", Mock(side_effect=AssertionError("Unexpected DNS"))
    )
    monkeypatch.setattr(dns.resolver, "resolve", Mock(side_effect=AssertionError("Unexpected TXT")))
    monkeypatch.setattr(ssl, "create_default_context", Mock())
    monkeypatch.setattr(proof, "_open_tls", Mock(side_effect=AssertionError("Unexpected TCP")))


@pytest.fixture
def client() -> proof.Remote:
    return proof.Remote(SITE, timeout=4, retries=0)


@pytest.fixture
def request_mock(monkeypatch: pytest.MonkeyPatch, client: proof.Remote) -> Mock:
    stub = Mock()
    monkeypatch.setattr(client, "_request", stub)
    return stub


def test_canonical_root() -> None:
    assert proof.site_url("HTTPS://News.Example.org:443/blog/") == SITE
    site = proof.site_url("https://пример.рф/тест/")
    assert site == "https://xn--e1afmkfd.xn--p1ai/%D1%82%D0%B5%D1%81%D1%82"
    assert proof.site_url(site) == site
    assert proof.site_url("https://пример.рф:443/тест/") == site


@pytest.mark.parametrize(
    "value",
    [
        "https://example.local",
        "https://host.internal",
        "https://example.org.",
        "https://example.org//",
        "https://example.org/a/%2e%2E/private",
        "https://example.org/%255C",
        "https://example.org/wp-json/wp/v2",
        "https://example.org:0443",
        "https://0x7f.0.0.1",
        "https://127.1",
        "https://user@example.org",
        "https://example.org#",
        "https://example.org?",
    ],
)
def test_invalid_sites(value: str) -> None:
    with pytest.raises(ValueError):
        proof.site_url(value)


def test_proof_required_even_for_discovery(client: proof.Remote, request_mock: Mock) -> None:
    with pytest.raises(proof.ProofError):
        client.detect()
    with pytest.raises(proof.ProofError):
        client.get(HOME + "feed.xml", feed=True)
    with pytest.raises(proof.ProofError):
        client.api("posts")
    with pytest.raises(proof.ProofError):
        client.get(HOME + "wp-content/uploads/x.jpg", image=True)
    for method, value in [("invalid", TOKEN), ("file", "x"), ("api", "a" * 42 + "/")]:
        with pytest.raises(proof.ProofError):
            proof.verify(client, method, value)
    request_mock.assert_not_called()


@pytest.mark.parametrize(
    "method,body",
    [
        ("file", (MARKER + "\r\n").encode()),
        ("meta", f"<!doctype html><html><head><title>News</title>{META}</head></html>".encode()),
        ("wordpress", JSON),
        ("api", JSON),
    ],
)
def test_exact_proof_and_revocation(
    client: proof.Remote, request_mock: Mock, method: str, body: bytes
) -> None:
    spec = proof.instructions(SITE, method, TOKEN)
    target = urlsplit(spec["target"])
    assert target.netloc == HOST and target.path.startswith(HOME)
    assert TOKEN not in spec["target"]
    if method == "file":
        assert spec["value"] == MARKER
        assert target.path.startswith(HOME + ".well-known/mdhaps-") and target.path.endswith(".txt")
        assert proof.instructions(SITE, method, "b" * 43)["target"] != spec["target"]
    elif method == "wordpress":
        assert spec["value"] == TOKEN and target.path == HOME + "wp-json/mdhaps/v1/ownership"
    elif method == "meta":
        assert spec["value"] == META and target.path == HOME
    else:
        assert json.loads(spec["value"]) == {"proof": TOKEN}
        assert target.path == HOME + ".well-known/mdhaps-verification.json"
    request_mock.return_value = body, {}
    proof.verify(client, method, TOKEN)
    assert client.verified and request_mock.call_count == 1
    assert request_mock.call_args.args[0] == target.path
    with pytest.raises(proof.ProofError):
        proof.verify(client, method, "b" * 43)
    assert not client.verified
    with pytest.raises(proof.ProofError):
        client.detect()
    assert request_mock.call_count == 2


@pytest.mark.parametrize(
    "method,body",
    [
        ("file", "echo " + MARKER),
        ("file", proof.instructions(SITE, "file", TOKEN)["target"]),
        ("meta", "<head></head><body>" + META + "</body>"),
        ("meta", "<div>" + META + "</div>"),
        ("meta", "<head><script>" + META + "</script></head>"),
        ("meta", "<head><noscript>" + META + "</noscript></head>"),
        ("meta", "<head><title>" + META + "</title></head>"),
        ("meta", "<head><!--" + META + "--></head>"),
        ("meta", "<head><template>" + META + "</template></head>"),
        ("meta", "<head>" + META * 2 + "</head>"),
        ("api", TOKEN),
        ("api", json.dumps({"proof": TOKEN, "extra": 1})),
        ("wordpress", '{"proof":"invalid","proof":"' + TOKEN + '"}'),
    ],
)
def test_cannot_prove_with_reflected_or_ambiguous_content(
    client: proof.Remote, request_mock: Mock, method: str, body: str
) -> None:
    request_mock.return_value = body.encode(), {}
    with pytest.raises(proof.ProofError):
        proof.verify(client, method, TOKEN)
    assert not client.verified


def test_dns_uses_absolute_name_exact_txt_and_request_budget(
    client: proof.Remote, request_mock: Mock, monkeypatch: pytest.MonkeyPatch
) -> None:
    client.before_request = Mock()
    name = Mock()
    name.return_value.addresses.return_value = [PUBLIC, V6]
    txt = Mock(return_value=[Mock(strings=[MARKER[:5].encode(), MARKER[5:].encode()])])
    monkeypatch.setattr(dns.resolver, "resolve_name", name)
    monkeypatch.setattr(dns.resolver, "resolve", txt)
    assert proof.instructions(SITE, "dns", TOKEN) == {"target": "_mdhaps." + HOST, "value": MARKER}
    proof.verify(client, "dns", TOKEN)
    assert client.verified
    assert name.call_args.args == (HOST + ".",)
    assert txt.call_args.args == ("_mdhaps." + HOST + ".", "TXT")
    for c in [name, txt]:
        assert c.call_args.kwargs["search"] is False
        assert 0 < c.call_args.kwargs["lifetime"] <= 4
    client.before_request.assert_called_once_with()
    request_mock.assert_not_called()
    txt.return_value = [Mock(strings=[MARKER.encode() + b" "])]
    monkeypatch.setattr(client, "_next", 0.0)
    with pytest.raises(proof.ProofError):
        proof.verify(client, "dns", TOKEN)
    assert not client.verified


@pytest.mark.parametrize(
    "path",
    [
        "/other/feed",
        "//news.example.org/blog/feed",
        "/blog//feed",
        "/blog/../feed",
        "/blog/%2E%2e/feed",
        "/blog/%252e/feed",
        "/blog/%2ffeed",
        "/blog/%5Cfeed",
        "/blog/feed?a=1",
        "/blog/feed#x",
        "/blog/feed\r\n",
        "/blog/feed;admin",
    ],
)
def test_feeds_stay_inside_installation(
    client: proof.Remote, request_mock: Mock, path: str
) -> None:
    request_mock.return_value = JSON, {}
    proof.verify(client, "api", TOKEN)
    with pytest.raises(proof.PolicyError):
        client.get(path, feed=True)
    assert request_mock.call_count == 1


@pytest.mark.parametrize(
    "body,detected,feed",
    [
        ('<link rel="https://api.w.org/" href="/blog/wp-json/">', "wordpress", None),
        ('<meta name=generator content="WordPress 6">', "wordpress", None),
        ('<link rel="alternate" type="application/rss+xml" href="feed/">', "feed", HOME + "feed/"),
        (
            '<link rel="alternate" type="application/atom+xml" href="/blog/all.atom">',
            "feed",
            HOME + "all.atom",
        ),
        (
            '<link rel="alternate" type="application/rss+xml" href="https://other.example.org/blog/feed">',
            "unknown",
            None,
        ),
        ('<link rel="alternate" type="application/rss+xml" href="../feed">', "unknown", None),
        ('<link rel="alternate" type="application/rss+xml" href="?token=secret">', "unknown", None),
    ],
)
def test_discovery_is_local_and_obeys_robots(
    client: proof.Remote, request_mock: Mock, body: str, detected: str, feed: str | None
) -> None:
    request_mock.side_effect = [
        (JSON, {}),
        (b"", {}),
        (
            f"<html><head>{body}</head></html>".encode(),
            {"content-type": "text/html; charset=utf-8"},
        ),
    ]
    proof.verify(client, "api", TOKEN)
    assert client.detect() == detected and client.feed_path == feed
    assert [c.args[0] for c in request_mock.call_args_list] == [
        HOME + ".well-known/mdhaps-verification.json",
        "/robots.txt",
        HOME,
    ]


def test_robots_allow_deny_and_crawl_delay(client: proof.Remote, request_mock: Mock) -> None:
    rules = b"""User-agent: *
Disallow: /
User-agent: MDHAPS
Disallow: /blog/*feed
Allow: /blog/news-feed$
Disallow: /blog/wp-content/uploads
Crawl-delay: 3
Request-rate: 2/10
"""
    request_mock.side_effect = [(JSON, {}), (rules, {}), (b"ok", {})]
    proof.verify(client, "api", TOKEN)
    for path in ("myfeed.xml", "news-feed/today", "wp-content/uploads/img.jpg", "my%66eed"):
        with pytest.raises(proof.ExportError, match="robots"):
            client.get(HOME + path, feed=True)
    assert client.get(HOME + "news-feed", feed=True) == (b"ok", {})
    assert request_mock.call_count == 3
    assert client._robots and client._robots.delay == 5


def test_robots_error_blocks_all_content(client: proof.Remote, request_mock: Mock) -> None:
    request_mock.side_effect = [(JSON, {}), proof.ExportError("HTTP 503")]
    proof.verify(client, "wordpress", TOKEN)
    with pytest.raises(proof.PolicyError):
        client.api("posts")
    assert request_mock.call_count == 2


def test_long_running_export_must_recheck_proof(client: proof.Remote, request_mock: Mock) -> None:
    request_mock.side_effect = [(JSON, {}), (b"", {}), (b"<rss/>", {}), (b"{}", {})]
    proof.verify(client, "api", TOKEN)
    client.get(HOME + "feed", feed=True)
    client._checked -= 301
    with pytest.raises(proof.ProofError):
        client.get(HOME + "feed", feed=True)
    assert not client.verified and request_mock.call_count == 4


@pytest.mark.parametrize(
    "invalid",
    [
        "127.0.0.1",
        "10.0.0.1",
        "169.254.169.254",
        "192.0.0.9",
        "168.63.129.16",
        "100.64.0.1",
        "192.88.99.1",
        "224.1.1.1",
        "::1",
        "::ffff:8.8.8.8",
        "64:ff9b::a00:1",
        "2001::1",
        "2002:0a00:0001::1",
        "2606:4700::5efe:a00:1",
        "2606:4700::200:5efe:a00:1",
        "3fff::1",
        "fe80::1",
        "fc00::1",
        "ff00::1",
        V6 + "%3",
    ],
)
def test_reject_entire_mixed_answer_set(
    client: proof.Remote, invalid: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    name = Mock()
    name.return_value.addresses.return_value = [PUBLIC, invalid]
    monkeypatch.setattr(dns.resolver, "resolve_name", name)
    with pytest.raises(proof.PolicyError):
        proof.verify(client, "file", TOKEN)
    assert not client.verified


direct_open_tls = proof._open_tls


@pytest.mark.parametrize("address,family", [(PUBLIC, socket.AF_INET), (V6, socket.AF_INET6)])
def test_single_numeric_socket_to_pinned_address_with_original_tls_name(
    address: str, family: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    raw = MagicMock()
    raw.getpeername.return_value = (address, 443)
    tcp = Mock()
    tcp.return_value = MagicMock(__enter__=Mock(return_value=raw))
    context = Mock()
    monkeypatch.setattr(socket, "socket", tcp)
    monkeypatch.setattr(
        socket, "getaddrinfo", Mock(side_effect=AssertionError("Second DNS lookup"))
    )
    end = time.monotonic() + 4
    assert direct_open_tls(HOST, address, context, end) is context.wrap_socket.return_value
    tcp.assert_called_once_with(family, socket.SOCK_STREAM)
    raw.connect.assert_called_once_with((address, 443))
    context.wrap_socket.assert_called_once_with(raw, server_hostname=HOST)
    raw.getpeername.return_value = ("10.0.0.1", 443)
    with pytest.raises(proof.PolicyError):
        direct_open_tls(HOST, address, context, end)
    assert context.wrap_socket.call_count == 1


@pytest.fixture
def tls(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    name = Mock()
    name.return_value.addresses.return_value = [PUBLIC]
    monkeypatch.setattr(dns.resolver, "resolve_name", name)
    stream = MagicMock()
    stream.getpeername.return_value = (PUBLIC, 443)
    monkeypatch.setattr(proof, "_open_tls", Mock(return_value=stream))
    monkeypatch.setattr(
        http.client.HTTPSConnection, "connect", Mock(side_effect=AssertionError("Reconnect"))
    )
    return stream


@pytest.mark.parametrize(
    "response",
    [
        b"301 Moved\r\nLocation: https://other.example.org/private",
        b"302 Moved\r\nLocation: /other/path",
        b"403 Forbidden",
        b"200 OK\r\nContent-Type: text/plain",
        b"200 OK\r\nContent-Type: application/json\r\nContent-Encoding: gzip",
        b"200 OK\r\nContent-Type: application/json\r\nContent-Length: 50000",
        b"200 OK\r\nContent-Type: application/json\r\nContent-Length: 500",
        b"200 OK\r\nContent-Type: application/json\r\nContent-Length: -1",
        b"200 OK\r\nContent-Type: text/html\r\nContent-Type: application/json",
        b"200 OK\r\nContent-Type: application/json\r\nTransfer-Encoding: chunked\r\nContent-Length: 2",
    ],
)
def test_no_redirect_compression_wrong_mime_or_bad_length(
    tls: MagicMock, client: proof.Remote, response: bytes
) -> None:
    tls.makefile.return_value = io.BytesIO(b"HTTP/1.1 " + response + b"\r\n\r\n" + JSON)
    with pytest.raises(proof.ProofError):
        proof.verify(client, "wordpress", TOKEN)
    assert not client.verified and tls.sendall.call_count == 1
    request = tls.sendall.call_args.args[0]
    assert request.startswith(b"GET /blog/wp-json/mdhaps/v1/ownership HTTP/1.1\r\n")
    assert b"Host: news.example.org\r\n" in request
    assert b"Authorization" not in request and TOKEN.encode() not in request


def test_dns_is_rechecked_after_proof_before_content(
    tls: MagicMock, client: proof.Remote, monkeypatch: pytest.MonkeyPatch
) -> None:
    name = Mock()
    name.return_value.addresses.side_effect = [[PUBLIC], ["169.254.169.254"]]
    monkeypatch.setattr(dns.resolver, "resolve_name", name)
    monkeypatch.setattr(proof, "time", Mock(monotonic=Mock(return_value=5.0)))
    tls.makefile.return_value = io.BytesIO(
        b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n\r\n" + JSON
    )
    proof.verify(client, "wordpress", TOKEN)
    with pytest.raises(proof.PolicyError):
        client.api("posts")
    assert name.call_count == 2 and tls.sendall.call_count == 1


def test_request_deadline_includes_response_body(
    tls: MagicMock, client: proof.Remote, monkeypatch: pytest.MonkeyPatch
) -> None:
    now = Mock(monotonic=Mock(return_value=10.0))
    monkeypatch.setattr(proof, "time", now)

    class Trickle(io.BytesIO):
        def read(self, size: int | None = -1) -> bytes:
            now.monotonic.return_value += 5.0
            return super().read(size)

    tls.makefile.return_value = Trickle(
        b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n\r\n" + JSON
    )
    with pytest.raises(proof.ProofError):
        proof.verify(client, "wordpress", TOKEN)
    assert not client.verified


def test_before_request_can_abort_even_a_retry(
    tls: MagicMock, monkeypatch: pytest.MonkeyPatch
) -> None:
    clock = Mock(monotonic=Mock(return_value=10.0))
    monkeypatch.setattr(proof, "time", clock)
    tls.makefile.return_value = io.BytesIO(b"HTTP/1.1 503 Retry\r\nRetry-After: 2\r\n\r\n")
    ticket = Mock(side_effect=[None, proof.ExportError("Out of budget")])
    client = proof.Remote(SITE, timeout=4, retries=3, before_request=ticket)
    with pytest.raises(proof.PolicyError):
        proof.verify(client, "wordpress", TOKEN)
    assert ticket.call_count == 2 and tls.sendall.call_count == 1
    clock.sleep.assert_called_once_with(2.0)


def test_scope_and_smaller_server_limit(client: proof.Remote, request_mock: Mock) -> None:
    request_mock.side_effect = [(JSON, {}), (b"", {}), (b"[]", {})]
    proof.verify(client, "wordpress", TOKEN)
    client.max_response = 3000
    with pytest.raises(proof.PolicyError):
        client.api("users")
    with pytest.raises(proof.PolicyError):
        client.api("posts", context="edit")
    client.api("posts")
    assert request_mock.call_count == 3
    assert request_mock.call_args.args[2] == 3000


def test_long_retry_after_stops_job(tls: MagicMock, client: proof.Remote) -> None:
    tls.makefile.return_value = io.BytesIO(b"HTTP/1.1 429 Wait\r\nRetry-After: 120\r\n\r\n")
    with pytest.raises(proof.PolicyError):
        proof.verify(client, "wordpress", TOKEN)
    assert tls.sendall.call_count == 1 and not client.verified


def test_oversized_stream_without_length_is_refused(tls: MagicMock, client: proof.Remote) -> None:
    tls.makefile.return_value = io.BytesIO(
        b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n\r\n" + JSON + b" " * proof.MAX_PROOF
    )
    with pytest.raises(proof.ProofError):
        proof.verify(client, "wordpress", TOKEN)
    assert not client.verified


def test_expired_proof_deadline_prevents_network(client: proof.Remote) -> None:
    with pytest.raises(proof.ProofError):
        proof.verify(client, "api", TOKEN, deadline=time.monotonic())
    assert not client.verified


def test_expiry_during_lookup_does_not_authorize(
    client: proof.Remote, request_mock: Mock, monkeypatch: pytest.MonkeyPatch
) -> None:
    clock = Mock(monotonic=Mock(return_value=900.0))
    monkeypatch.setattr(proof, "time", clock)
    request_mock.return_value = JSON, {}
    with pytest.raises(proof.ProofError):
        proof.verify(client, "api", TOKEN, deadline=900.0)
    assert not client.verified
    proof.verify(client, "api", TOKEN, deadline=901.0)
    clock.monotonic.return_value = 902.0
    assert client.verified and client._begin() == 906.0
