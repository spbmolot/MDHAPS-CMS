"""The upload response precedes background encoding. Read metadata in a new request."""

import asyncio
import io
from pathlib import Path

from PIL import Image

from app.config import get_settings
from app.services import media_variants as pipeline


def image_bytes(size=(840, 420), **opts):
    stream = io.BytesIO()
    Image.new("RGBA", size, (120, 180, 30, 140)).save(stream, "PNG", **opts)
    return stream.getvalue()


def upload(api, content, name="photo.png", mime="image/png"):
    client, headers = api
    response = client.post(
        "/api/media/upload", headers=headers, files={"file": (name, content, mime)}
    )
    assert response.status_code == 201, response.text
    item = response.json()
    assert item["variants"] == []
    return client.get(f"/api/media/{item['id']}", headers=headers).json()


def test_webp_variants_are_public_by_url_only_and_move_with_the_asset(api):
    client, headers = api
    raw = image_bytes()
    item = upload(api, raw)
    path = f"/api/media/{item['id']}"
    assert client.get(path).status_code in (401, 403)
    assert client.get(item["url"]).content == raw
    assert item["width"] == 840 and item["height"] == 420
    assert item["uploaded_by"]
    assert [v["width"] for v in item["variants"]] == [320, 640, 840]
    for variant in item["variants"]:
        content = client.get(variant["url"])
        assert content.status_code == 200
        assert content.headers["content-type"] == variant["mime_type"] == "image/webp"
        assert len(content.content) == variant["size"]
        with Image.open(io.BytesIO(content.content)) as resized:
            assert resized.size == (variant["width"], variant["height"])
            assert resized.height * 2 == resized.width
            assert resized.mode == "RGBA"

    point = {"x": 0.85, "y": 0}
    updated = client.put(path, headers=headers, json={"focal_point": point, "alt_text": "desk"})
    assert updated.status_code == 200, updated.text
    moved = client.put(path, headers=headers, json={"folder": "studio"}).json()
    assert moved["url"].startswith("/uploads/studio/")
    assert moved["focal_point"] == point
    assert moved["variants"] == item["variants"]
    response = client.get("/api/media/variants", params={"url": [item["url"], moved["url"]]})
    assert response.json() == {
        moved["url"]: {
            "width": 840,
            "height": 420,
            "variants": item["variants"],
            "focal_point": point,
        }
    }
    reset = client.put(path, headers=headers, json={"focal_point": None}).json()
    assert reset["focal_point"] is None and reset["alt_text"] == "desk"
    assert client.delete(path, headers=headers).status_code == 204
    for url in [item["url"], moved["url"], *(v["url"] for v in item["variants"])]:
        assert client.get(url).status_code == 404
    assert client.get("/api/media/variants", params={"url": moved["url"]}).json() == {}


def test_rotation_privacy_and_focal_point_validation(api):
    client, headers = api
    exif = Image.Exif()
    exif[274] = 6  # rotate 90° clockwise
    exif[315] = "private source author"
    item = upload(api, image_bytes((30, 15), exif=exif))
    assert item["width"] == 15 and item["height"] == 30
    assert len(item["variants"]) == 1
    webp = client.get(item["variants"][0]["url"])
    with Image.open(io.BytesIO(webp.content)) as resized:
        assert resized.size == (15, 30)
        assert not resized.getexif()
    for value in ({"x": 2, "y": 0}, {"x": 0}, {"x": False, "y": 0}, {"x": 1, "y": -0.05}):
        response = client.put(
            f"/api/media/{item['id']}", headers=headers, json={"focal_point": value}
        )
        assert response.status_code == 422
    for url in ("https://example.org/photo.png", ["/uploads/a"] * 51):
        assert client.get("/api/media/variants", params={"url": url}).status_code == 422


def test_unsupported_and_animated_files_keep_original(api, monkeypatch):
    client, headers = api
    stream = io.BytesIO()
    Image.new("RGB", (12, 8), "blue").save(
        stream, "GIF", save_all=True, append_images=[Image.new("RGB", (12, 8), "red")]
    )
    pdf = upload(api, b"%PDF", "a.pdf", "application/pdf")
    assert not pdf["variants"]
    assert (
        client.put(
            f"/api/media/{pdf['id']}", headers=headers, json={"focal_point": {"x": 1, "y": 1}}
        ).status_code
        == 422
    )
    assert client.get("/api/media/variants", params={"url": pdf["url"]}).json() == {}
    for data, name, mime in [
        (stream.getvalue(), "loop.gif", "image/gif"),
        (b"<svg/>", "logo.svg", "image/svg+xml"),
        (b"broken", "pic.png", "image/png"),
    ]:
        item = upload(api, data, name, mime)
        assert item["variants"] == []
        assert client.get(item["url"]).content == data
    monkeypatch.setattr(pipeline, "MAX_PIXELS", 15)
    assert not upload(api, image_bytes((4, 4)))["variants"]


def test_failed_encoder_can_be_retried_after_upload(api, monkeypatch):
    client, headers = api
    raw = image_bytes((26, 33))

    def unavailable(*args, **kwargs):
        raise OSError("codec unavailable")

    with monkeypatch.context() as patch:
        patch.setattr(Image.Image, "save", unavailable)
        item = upload(api, raw)
    assert item["variants"] == []
    assert client.get(item["url"]).content == raw
    assert not (Path(get_settings().uploads_dir) / "_variants" / item["id"]).exists()
    assert asyncio.run(pipeline.backfill()) == 1
    assert asyncio.run(pipeline.backfill()) == 0
    saved = client.get(f"/api/media/{item['id']}", headers=headers).json()
    assert len(saved["variants"]) == 1
