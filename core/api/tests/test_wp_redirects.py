"""The optional post-launch command runs only against an operator-selected origin."""

import csv
import io
from unittest.mock import Mock

import pytest

from app.services import domain_proof as proof
from app.services.wp_reports import FIELDS
from scripts import wp_redirects as check

ORIGIN = "https://www.example.org"
ADDRESS = "93.184.216.34"


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    # A mistake in the CLI must not turn this suite into a network test.
    monkeypatch.setattr(proof, "_resolve", Mock(side_effect=AssertionError("Unexpected DNS")))
    monkeypatch.setattr(proof, "_open_tls", Mock(side_effect=AssertionError("Unexpected network")))
    monkeypatch.setattr(check.ssl, "create_default_context", Mock())


def row(path="/hello", kind="page", status="linked", source="https://old.example.org/hello"):
    return [kind, "7", source, path, status, "", "content-uuid", "1"]


def files(tmp_path, *rows):
    source = tmp_path / "redirects.csv"
    with source.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(FIELDS)
        writer.writerows(rows)
    return source, tmp_path / "report.csv"


def report(path):
    with path.open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


@pytest.mark.parametrize(
    "origin",
    [
        "http://www.example.org",
        "https://host.local",
        "https://127.0.0.1",
        "https://name:password@www.example.org",
        "https://www.example.org:9999",
        "https://www.example.org/base",
        "https://www.example.org?token=s",
        "https://www.example.org/#hash",
    ],
)
def test_origin_is_a_fixed_public_https_host(tmp_path, origin):
    source, output = files(tmp_path, row())
    with pytest.raises(ValueError):
        check.check(origin, source, output)
    assert not output.exists()


def test_only_allow_shallow_paths_and_linked_rows(tmp_path):
    invalid = [
        "https://evil.example.org/a",
        "//example.org",
        "/../admin",
        "/?a=1",
        "/unsafe%2Fadmin",
        "/foo/bar",
        "/blog/a/b",
        "/draft#token",
        "/a\\b",
        "/-invalid",
        "/a-",
        "/x\r\nheader:1",
        "/" + "x" * 256,
        "/blog/" + "x" * 256,
    ]
    source, output = files(
        tmp_path,
        *(row(path) for path in invalid),
        *(row("/hello", status=v) for v in ["not_found", "cycle", "chain"]),
        row("=formula()", source=" +sheet"),
    )
    result = check.check(ORIGIN, source, output)
    assert result == {"invalid_path": len(invalid) + 1, "map_issue": 3}
    lines = report(output)
    assert all(r["http_status"] == "" for r in lines)
    assert lines[-1]["target_url"] == "'=formula()" and lines[-1]["source_url"] == "' +sheet"


def test_aliases_reuse_status_no_source_requests_and_no_redirect_following(tmp_path, monkeypatch):
    source, output = files(
        tmp_path,
        row("/hello", source="https://untrusted.example.com/"),
        row("/hello", source="https://untrusted.example.com/?page_id=7"),
        row("/blog/missing", "post"),
        row("/redirect"),
        row("/blocked"),
        row("/later"),
    )
    status = Mock(side_effect=[200, 404, 302, 429])
    monkeypatch.setattr(check, "_status", status)
    clock = Mock(return_value=50.0)
    sleep = Mock()
    monkeypatch.setattr(check.time, "monotonic", clock)
    monkeypatch.setattr(check.time, "sleep", sleep)
    result = check.check(ORIGIN, source, output)
    assert [c.args[:2] for c in status.call_args_list] == [
        ("www.example.org", p) for p in ("/hello", "/blog/missing", "/redirect", "/blocked")
    ]
    assert sleep.call_count == 3 and all(c.args == (1.0,) for c in sleep.call_args_list)
    assert result == {"ok": 2, "not_found": 1, "redirect": 1, "http_error": 1, "paused": 1}
    assert [r["http_status"] for r in report(output)] == ["200", "200", "404", "302", "429", ""]


def test_tls_origin_is_pinned_even_when_the_response_contains_a_location(tmp_path, monkeypatch):
    source, output = files(tmp_path, row())
    sent = []
    stream = Mock()
    stream.getpeername.return_value = (ADDRESS, 443)
    stream.sendall.side_effect = sent.append
    stream.makefile.return_value = io.BytesIO(
        b"HTTP/1.1 301 Moved\r\nLocation: https://elsewhere.example.org/path\r\n"
        b"Set-Cookie: private=marker\r\n\r\nPrivate response"
    )
    monkeypatch.setattr(proof, "_resolve", Mock(return_value=ADDRESS))
    monkeypatch.setattr(proof, "_open_tls", Mock(return_value=stream))
    assert check.check(ORIGIN, source, output) == {"redirect": 1}
    assert proof._open_tls.call_count == 1 and proof._open_tls.call_args.args[:2] == (
        "www.example.org",
        ADDRESS,
    )
    request = b"".join(sent)
    assert request.startswith(b"GET /hello HTTP/1.1\r\nHost: www.example.org\r\n")
    assert b"Cookie:" not in request and b"Authorization:" not in request
    assert b"elsewhere" not in output.read_bytes() and b"marker" not in output.read_bytes()


@pytest.mark.parametrize("failure", [proof.PolicyError("denied"), TimeoutError("private")])
def test_policy_failures_and_timeouts_are_classified_without_response_text(
    tmp_path, monkeypatch, failure
):
    source, output = files(tmp_path, row())
    monkeypatch.setattr(proof, "_resolve", Mock(side_effect=failure))
    check.check(ORIGIN, source, output)
    entry = report(output)[0]
    assert entry["check"] == (
        "blocked" if isinstance(failure, proof.PolicyError) else "unavailable"
    )
    assert str(failure) not in output.read_text(encoding="utf-8-sig")


def test_cli_slice_and_destination_no_clobber(tmp_path, monkeypatch):
    source, output = files(tmp_path, row("/a"), row("/b"), row("/c"))
    status = Mock(return_value=200)
    monkeypatch.setattr(check, "_status", status)
    args = [
        "--input",
        str(source),
        "--output",
        str(output),
        "--origin",
        ORIGIN,
        "--offset",
        "1",
        "--limit",
        "1",
    ]
    assert check.main(args) == 0
    assert [r["target_url"] for r in report(output)] == ["/b"]
    with pytest.raises(SystemExit):
        check.main(args)
    with pytest.raises(ValueError):
        check.check(ORIGIN, source, output, limit=check.MAX_ROWS + 1)
    with pytest.raises(ValueError):
        check.check(ORIGIN, source, output, offset=-1)
    source.write_text("url\nhttps://other.example.org\n", encoding="utf8")
    with pytest.raises(ValueError):
        check.check(ORIGIN, source, output)
    assert status.call_count == 1
