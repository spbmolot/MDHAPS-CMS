"""WordPress export CLI. Every DNS lookup and HTTPS connection is a local mock."""

import http.client
import io
import json
from pathlib import Path
from typing import Any
from unittest.mock import Mock
from urllib.parse import parse_qs, urlsplit

import dns.resolver
import pytest
from PIL import Image

from app.services import domain_proof as proof
from scripts import export_wordpress as wp

SITE = "https://example.org/blog"
UPLOAD = SITE + "/wp-content/uploads/2025/"
PUBLIC = "93.184.216.34"
TOKEN = "x" * 43
FLAGS = ["--confirm-rights", "--verify", "file"]
Record = dict[str, Any]


class Network:
    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.pending: list[Mock | Exception] = []
        self.connection = Mock()
        self.connection.sock.getpeername.return_value = (PUBLIC, 443)
        self.connection.getresponse.side_effect = self.response
        self.connect = Mock(return_value=self.connection)
        self.dns = Mock()
        self.dns.return_value.addresses.return_value = [PUBLIC]
        self.challenge = proof.instructions(SITE, "file", TOKEN)
        self.prompt = Mock(return_value="")
        self.random = Mock(return_value=TOKEN)
        monkeypatch.setattr("builtins.input", self.prompt)
        monkeypatch.setattr(wp, "secrets", Mock(token_urlsafe=self.random))
        monkeypatch.setattr(proof, "_open_tls", Mock(return_value=self.connection.sock))
        self.sleep = Mock()
        monkeypatch.setattr(http.client, "HTTPSConnection", self.connect)
        monkeypatch.setattr(dns.resolver, "resolve_name", self.dns)
        monkeypatch.setattr(proof, "time", Mock(monotonic=Mock(return_value=1.0), sleep=self.sleep))

    def response(self) -> Mock:
        path = self.connection.request.call_args.args[1]
        if path.startswith("/blog/.well-known/"):
            resp = Mock(status=200, length=0)
            resp.getheaders.return_value = [("Content-Type", "text/plain")]
            resp.read.return_value = self.challenge["value"].encode()
            return resp
        if path == "/robots.txt":
            return Mock(status=404)
        assert self.pending, "Unexpected network request"
        response = self.pending.pop(0)
        if isinstance(response, Exception):
            raise response
        return response

    def reply(
        self,
        body: object,
        *,
        status: int = 200,
        mime: str = "application/json",
        headers: dict[str, str] | None = None,
    ) -> None:
        headers = headers or {}
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        response = Mock(status=status, length=0)
        response.getheaders.return_value = [("Content-Type", mime), *headers.items()]
        response.getheader.side_effect = headers.get
        response.read.side_effect = lambda n: data[:n]
        self.pending.append(response)

    def page(self, rows: list[Record], total: int, pages: int) -> None:
        self.reply(rows, headers={"X-WP-Total": str(total), "X-WP-TotalPages": str(pages)})

    @property
    def paths(self) -> list[str]:
        return [
            call.args[1]
            for call in self.connection.request.call_args_list
            if not call.args[1].startswith(("/blog/.well-known/", "/robots.txt"))
        ]


@pytest.fixture(autouse=True)
def net(monkeypatch: pytest.MonkeyPatch) -> Network:
    return Network(monkeypatch)


def record(ident: int, kind: str = "post") -> Record:
    return {
        "id": ident,
        "slug": f"item-{ident}",
        "type": kind,
        "status": "publish",
        "link": f"{SITE}/item-{ident}",
        "title": {"rendered": f"Заголовок {ident}", "raw": "PRIVATE"},
        "content": {"rendered": "<p>公開</p>", "protected": False},
        "excerpt": {"rendered": "", "protected": False},
        "author": "PRIVATE",
        "_links": {"next": "https://outside.invalid/PRIVATE"},
        "featured_media": 0,
    }


def run(folder: Path, *extra: str) -> int:
    return wp.main([SITE, "--output", str(folder), *FLAGS, *extra])


def read(path: Path) -> Any:
    return json.loads(path.read_text("utf-8"))


def test_paged_exports_keep_only_rendered_public_fields(
    net: Network, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    net.page([record(1), {**record(2), "status": "draft"}], 6, 3)
    net.page(
        [{**record(3), "password": "PRIVATE"}, {**record(4), "content": {"protected": True}}], 6, 3
    )
    net.page([{**record(5), "excerpt": {"protected": True}}, record(6)], 6, 3)
    net.page([record(9, "page")], 1, 1)
    args = ("--per-page", "2", "--after", "2024-01-01", "--before", "2025-01-01T02:00:00+02:00")
    assert run(tmp_path, *args) == 0
    assert "posts page 3" in capsys.readouterr().err
    files = sorted(tmp_path.glob("part-*.json"))
    assert [p.name for p in files] == [f"part-{i:06}.json" for i in (1, 2, 3)]
    rows = [row for path in files for row in read(path)]
    assert [row["id"] for row in rows] == [1, 6, 9]
    assert rows[0]["title"] == {"rendered": "Заголовок 1"}
    assert rows[-1]["type"] == "page"
    assert all("PRIVATE" not in path.read_text("utf-8") for path in tmp_path.glob("*.json"))
    assert "公開" in files[0].read_text("utf-8")
    manifest = read(tmp_path / "manifest.json")
    assert manifest["complete"] and manifest["progress"]["posts"]["skipped"] == 4
    assert len(net.paths) == 4
    for index, path in enumerate(net.paths):
        parsed = urlsplit(path)
        assert parsed.path == "/blog/wp-json/wp/v2/" + ("posts" if index < 3 else "pages")
        params = parse_qs(parsed.query)
        assert params["page"] == [str(index % 3 + 1)]
        assert params["orderby"] == ["id"] and params["order"] == ["asc"]
        assert params["context"] == ["view"] and params["status"] == ["publish"]
        assert params["after"] == ["2024-01-01T00:00:00Z"]
        assert params["before"] == ["2025-01-01T00:00:00Z"]
        assert "password" not in params["_fields"][0]
    for call in net.connection.request.call_args_list:
        assert call.args[0] == "GET"
        assert not {"Cookie", "Authorization"}.intersection(call.kwargs["headers"])
    assert run(tmp_path, *args, "--resume") == 0  # Already complete, only the fresh proof is read.
    assert run(tmp_path, *args) == 1


def test_resume_validates_before_content_and_never_overwrites(net: Network, tmp_path: Path) -> None:
    args = ("--types", "posts", "--per-page", "1", "--retries", "0")
    net.page([record(2)], 2, 2)
    net.reply({}, status=503)
    assert run(tmp_path, *args) == 1
    assert not read(tmp_path / "manifest.json")["complete"]
    path = tmp_path / "part-000001.json"
    original = path.read_bytes()
    path.write_bytes(b"[]")
    assert run(tmp_path, *args, "--resume") == 1
    assert path.read_bytes() == b"[]"
    path.write_bytes(original)
    assert run(tmp_path, *args, "--resume", "--limit", "3") == 1
    assert len(net.paths) == 2
    net.page([record(4)], 2, 2)
    assert run(tmp_path, *args, "--resume") == 0
    assert net.paths[2] == net.paths[1]
    assert read(tmp_path / "part-000002.json")[0]["id"] == 4
    assert path.read_bytes() == original


def test_limit_counts_only_exported_items(net: Network, tmp_path: Path) -> None:
    net.page([{**record(1), "status": "private"}, record(2), record(3)], 3, 1)
    assert run(tmp_path, "--limit", "1") == 0
    assert read(tmp_path / "part-000001.json")[0]["id"] == 2
    assert run(tmp_path, "--limit", "1", "--resume") == 0
    assert len(net.paths) == 1


def test_transient_failures_honor_retry_after(net: Network, tmp_path: Path) -> None:
    net.pending.append(TimeoutError())
    net.reply({}, status=429, headers={"Retry-After": "6"})
    net.page([], 0, 0)
    assert run(tmp_path, "--types", "pages") == 0
    assert len(net.paths) == 3 and len(set(net.paths)) == 1
    assert [c.args[0] for c in net.sleep.call_args_list] == [1, 1, 1, 6]
    assert not list(tmp_path.glob("part-*"))


@pytest.mark.parametrize(
    "site",
    [
        "http://example.org",
        "https://example.org?token=PRIVATE",
        "https://user:PRIVATE@example.org",
        "https://example.org#PRIVATE",
        "https://example.org:8443",
        "https://example.org:",
        "https://example.org/../private",
        "https://example.org/a%2fprivate",
        "https://localhost",
        "https://127.0.0.1/",
        "https://[::1]",
        "https://[::ffff:10.0.0.1]",
        "https://10.2.0.2",
        "https://169.254.169.254",
        "https://example.org\\@outside.invalid",
        "https://example.org/\r\nX: a",
    ],
)
def test_invalid_origins_are_rejected_before_requests(
    site: str, net: Network, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit):
        wp.main([site, "-o", str(tmp_path), *FLAGS])
    assert "PRIVATE" not in capsys.readouterr().err
    assert not net.connect.called


@pytest.mark.parametrize("address", ["dns", "peer"])
def test_private_dns_or_actual_peer_receives_no_http(
    net: Network, tmp_path: Path, address: str
) -> None:
    if address == "dns":
        net.dns.return_value.addresses.return_value.append("192.168.10.1")
    else:
        net.connection.sock.getpeername.return_value = ("::1", 443)
    assert run(tmp_path) == 1
    assert not net.connection.request.called


def test_redirect_does_not_leak_target(
    net: Network, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    net.reply({}, status=302, headers={"Location": "https://outside.invalid/PRIVATE"})
    assert run(tmp_path) == 1
    assert len(net.paths) == 1
    assert "PRIVATE" not in capsys.readouterr().err


@pytest.mark.parametrize("failure", ["header", "stale", "duplicate", "id", "json", "size"])
def test_bad_collections_stop_at_last_good_page(
    net: Network, tmp_path: Path, failure: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    net.page([record(7)], 2, 2)
    if failure == "header":
        net.reply([record(8)])
    elif failure == "json":
        net.reply(b"not json")
    elif failure == "size":
        monkeypatch.setattr(proof, "MAX_RESPONSE", 1000)
        net.reply(b"x" * 1001)
    elif failure == "id":
        net.page([{**record(8), "id": True}], 2, 2)
    elif failure == "duplicate":
        net.page([record(7)], 2, 2)
    else:
        net.page([record(8)], 3, 3)
    assert run(tmp_path, "--per-page", "1") == 1
    assert len(list(tmp_path.glob("part-*.json"))) == 1
    assert read(tmp_path / "manifest.json")["count"] == 1


def image_bytes() -> bytes:
    stream = io.BytesIO()
    Image.new("RGB", (2, 2)).save(stream, format="PNG")
    return stream.getvalue()


def test_media_downloads_allow_only_local_uploads_and_hashes(net: Network, tmp_path: Path) -> None:
    inline = UPLOAD + "original.png"
    sources = [
        "https://outside.invalid/blog/wp-content/uploads/evil.png",
        "//example.org/blog/wp-content/uploads/x.jpg",
        "http://example.org/blog/wp-content/uploads/x.jpg",
        "https://example.org/wp-content/uploads/x.jpg",
        UPLOAD + "secret.jpg?key=PRIVATE",
        UPLOAD + "../private.jpg",
        UPLOAD + "%2e%2e/private.jpg",
        UPLOAD + "secret%2fhack.jpg",
        UPLOAD + "x.svg",
        "/blog/wp-admin/endpoint.png",
        "/blog/wp-content/uploads/2025/original.png",
        inline,
        UPLOAD + "fake.png",
        UPLOAD + "redirect.png",
    ]
    row = record(13)
    row["featured_media"] = 7
    row["content"]["rendered"] = "".join(f'<img src="{src}">' for src in sources)
    net.page([row], 1, 1)
    net.reply({"id": 7, "media_type": "image", "source_url": inline})
    data = image_bytes()
    net.reply(data, mime="image/png")
    net.reply(b"<svg/>", mime="image/png")
    net.reply(b"", status=301, headers={"Location": "https://outside.invalid/secret"})
    args = ("--types", "posts", "--media")
    assert run(tmp_path, *args) == 0
    assert len(net.paths) == 5
    assert net.paths[1].startswith("/blog/wp-json/wp/v2/media/7?")
    assert net.paths[2:] == [
        f"/blog/wp-content/uploads/2025/{name}.png" for name in ("original", "fake", "redirect")
    ]
    expected = f"media/{wp._sha(data)}.png"
    assert read(tmp_path / "media-map.json") == {inline: expected}
    assert (tmp_path / expected).read_bytes() == data
    assert read(tmp_path / "part-000001.json")[0]["featured_image_url"] == inline
    assert run(tmp_path, *args, "--resume") == 0
    (tmp_path / expected).write_bytes(b"broken")
    assert run(tmp_path, *args, "--resume") == 1
    assert len(net.paths) == 5


def test_media_limit_deduplication_and_map_integrity(net: Network, tmp_path: Path) -> None:
    row = record(1)
    row["content"]["rendered"] = "".join(f'<img src="{UPLOAD}{i}.png">' for i in range(3))
    net.page([row], 1, 1)
    net.reply(image_bytes(), mime="image/png")
    net.reply(image_bytes(), mime="image/png")
    args = ("--media", "--media-limit", "2", "--types", "posts")
    assert run(tmp_path, *args) == 0
    assert len(list((tmp_path / "media").iterdir())) == 1
    assert len(read(tmp_path / "media-map.json")) == 2
    (tmp_path / "media-map.json").write_bytes(b"{}")
    assert run(tmp_path, *args, "--resume") == 1


def test_unicode_media_map_matches_rendered_html(net: Network, tmp_path: Path) -> None:
    row = record(1)
    row["content"]["rendered"] = f'<p>Фото</p><img data-src="{UPLOAD}Я.png">'
    net.page([row], 1, 1)
    net.reply(image_bytes(), mime="image/png")
    assert run(tmp_path, "--media", "--types", "posts") == 0
    assert net.paths[-1].endswith("/%D0%AF.png")
    assert list(read(tmp_path / "media-map.json")) == [UPLOAD + "Я.png"]


def test_output_bounds_are_utf8_and_include_array_punctuation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rows = [{"id": i} for i in range(1001)]
    assert [n for _, n in wp._parts(rows)] == [1000, 1]
    row = {"id": 1, "title": "日本語"}
    size = len(wp._bytes([row]))
    monkeypatch.setattr(wp, "MAX_PART", size)
    assert [len(data) for data, _ in wp._parts([row, row])] == [size, size]
    with pytest.raises(proof.ExportError):
        list(wp._parts([{**row, "title": "日本語!"}]))


def test_unexpected_existing_files_are_never_overwritten(tmp_path: Path, net: Network) -> None:
    path = tmp_path / "part-000001.json"
    path.write_bytes(b"keep")
    assert run(tmp_path) == 1
    assert not net.connect.called and path.read_bytes() == b"keep"


@pytest.mark.parametrize(
    "args",
    [
        ["--per-page", "0"],
        ["--per-page", "101"],
        ["--limit", "0"],
        ["--media-limit", "1001"],
        ["--timeout", "0"],
        ["--retries", "-1"],
        ["--after", "2024-01-01", "--before", "2023-01-01"],
    ],
)
def test_bad_limits_stop_before_requests(tmp_path: Path, args: list[str], net: Network) -> None:
    with pytest.raises(SystemExit):
        run(tmp_path, *args)
    assert not net.connect.called


def test_parts_roundtrip_through_the_importer_without_credentials(
    tmp_path: Path, net: Network
) -> None:
    from app.services.cms_migration import parse_migration
    from app.services.migration_article import MigrationArticle

    photo = UPLOAD + "cover.png"
    post = {**record(42), "link": SITE + "/?p=42&secret=PRIVATE", "featured_media": 8}
    page = record(43, "page")
    del page["link"]
    net.page([post], 1, 1)
    net.reply({"id": 8, "media_type": "image", "source_url": photo})
    net.reply(image_bytes(), mime="image/png")
    net.page([page], 1, 1)
    assert run(tmp_path, "--media") == 0
    exported = read(tmp_path / "part-000001.json")
    assert exported[0]["source_site"] == SITE
    assert exported[0]["link"] == SITE + "/?p=42"
    assert read(tmp_path / "part-000002.json")[0]["link"] == SITE + "/?page_id=43"
    changed = {**exported[0], "content": {"rendered": "Second version"}}
    kind, entries = parse_migration(json.dumps([*exported, changed]), "auto")
    first, repeat = entries
    assert kind == "wp_rest" and first.row["source_url"] == SITE + "/?p=42"
    assert repeat.row["issue"] == "skipped"
    assert first.featured == photo
    article = MigrationArticle(first.row["source_url"], {}, {photo: "/uploads/cover.png"})
    html = article.render(first.body, first.featured)
    assert "/uploads/cover.png" in html and "公開" in html and "PRIVATE" not in html


@pytest.mark.parametrize("flags", [[], ["--verify", "file"], ["--confirm-rights"]])
def test_cli_requires_consent_and_proof_method(
    flags: list[str], tmp_path: Path, net: Network
) -> None:
    with pytest.raises(SystemExit):
        wp.main([SITE, "-o", str(tmp_path), *flags])
    assert not net.connect.called and not net.prompt.called
    assert not any(tmp_path.iterdir())


def test_cli_requires_new_challenge_on_resume(
    net: Network, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    net.page([record(4)], 1, 1)
    args = ("--types", "posts")
    assert run(tmp_path, *args) == 0
    first_path = net.connection.request.call_args_list[0].args[1]
    assert first_path == urlsplit(net.challenge["target"]).path
    assert TOKEN not in first_path
    assert net.challenge["value"] in capsys.readouterr().err
    assert net.random.call_args.args == (32,)
    manifest = (tmp_path / "manifest.json").read_bytes()
    assert TOKEN.encode() not in manifest
    net.connection.request.reset_mock()
    net.random.return_value = "Y" * 43
    assert run(tmp_path, *args, "--resume") == 1
    assert net.random.call_count == net.prompt.call_count == 2
    assert net.connection.request.call_count == 1
    assert net.connection.request.call_args.args[1] != first_path
    assert not net.paths
    assert (tmp_path / "manifest.json").read_bytes() == manifest


def test_cli_does_not_accept_bad_proof_or_write_manifest(net: Network, tmp_path: Path) -> None:
    net.challenge["value"] = net.challenge["target"]
    assert run(tmp_path) == 1
    assert net.connection.request.call_count == 1
    assert not net.paths and not any(tmp_path.iterdir())


def test_cli_cancellation_and_timeout(
    net: Network, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    net.prompt.side_effect = EOFError
    assert run(tmp_path) == 1
    net.prompt.side_effect = None
    monkeypatch.setattr(wp, "time", Mock(monotonic=Mock(side_effect=[0.0, 900.0])))
    assert run(tmp_path) == 1
    assert not net.connect.called and not any(tmp_path.iterdir())


def test_images_cannot_bypass_revocation(tmp_path: Path) -> None:
    client = Mock(origin="https://example.org")
    client.api.side_effect = proof.ProofError("Revoked")
    row = {**record(99), "featured_media": 4}
    with pytest.raises(proof.ProofError):
        wp.image_paths(row, client)
    client.api.side_effect = None
    client.image_path.return_value = "/blog/wp-content/uploads/pic.png"
    client.get.side_effect = proof.PolicyError("Stopped")
    with pytest.raises(proof.PolicyError):
        wp._images(
            {**record(99), "content": {"rendered": '<img src="pic.png">'}}, client, tmp_path, {}, 1
        )
    assert not any(tmp_path.iterdir())


def test_cli_does_not_export_under_uploads(
    net: Network, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("UPLOADS_DIR", str(tmp_path / "public"))
    destination = tmp_path / "public" / "local" / "wp-export"
    assert run(destination, "--types", "posts") == 1
    assert not net.prompt.called and not net.connect.called
    assert not destination.exists()
