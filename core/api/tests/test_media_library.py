"""Logical organization must not invalidate public embeds or bypass media ownership."""

import asyncio
import hashlib
from pathlib import Path

from fastapi import HTTPException
from PIL import Image
from sqlalchemy import delete, select, update

from app.config import get_settings
from app.db.core_models import Media
from app.db.models.media_library import MediaCollectionItem, MediaFingerprint
from app.db.session import get_session_context
from tests.test_media_variants import image_bytes, upload
from tests.test_permissions import as_user, create_role

MEDIA = "/api/media"
GROUPS = MEDIA + "/library/groups"
BATCH = MEDIA + "/library/batch"
SCAN = MEDIA + "/library/scan"


def create(api, kind, name):
    client, headers = api
    res = client.post(GROUPS, headers=headers, json={"kind": kind, "name": name})
    assert res.status_code == 201, res.text
    return {"kind": kind, "name": res.json()["name"]}


def listed(api, **params):
    client, headers = api
    res = client.get(MEDIA, headers=headers, params=params)
    assert res.status_code == 200, res.text
    return res.json()


def batch(api, ids, action, **kwargs):
    client, headers = api
    return client.post(BATCH, headers=headers, json={"action": action, "ids": ids, **kwargs})


def test_organize_uploads_without_changing_urls(api):
    client, admin = api
    folder = create(api, "folder", "  Дома  ")
    assert folder["name"] == "Дома"
    assert client.post(GROUPS, headers=admin, json=folder).status_code == 409
    for bad in ("", " ", "..", "news/article", "news\\article", "\0", "a" * 101):
        assert (
            client.post(GROUPS, headers=admin, json={"kind": "folder", "name": bad}).status_code
            == 422
        )
    assert "Дома" in client.get(MEDIA + "/folders/list", headers=admin).json()
    group = create(api, "collection", "Houses")
    other = create(api, "collection", "Selected")
    content = image_bytes((120, 80))
    item = client.post(
        MEDIA + "/upload",
        headers=admin,
        data={"library_folder": "Дома", "collection": "Houses"},
        files={"file": ("House.png", content, "image/png")},
    ).json()
    key = item["id"]
    assert item["folder"] == "Дома"
    assert listed(api, folder="")["total"] == 0
    assert listed(api, folder="Дома", collection="Houses")["total"] == 1
    for _ in range(2):
        assert batch(api, [key], "add", target=other["name"]).status_code == 200
    assert listed(api)["collections"] == {key: ["Houses", "Selected"]}
    assert (
        client.put(GROUPS, headers=admin, json=folder | {"rename_to": "Studio"}).status_code == 200
    )
    assert (
        client.put(GROUPS, headers=admin, json=group | {"rename_to": "Selected"}).status_code == 409
    )
    assert (
        client.put(GROUPS, headers=admin, json=group | {"rename_to": "Projects"}).status_code == 200
    )
    updated = listed(api, folder="Studio", collection="Projects")["items"][0]
    assert updated["url"] == item["url"]
    assert batch(api, [key], "move", target=None).status_code == 200
    assert listed(api, folder="")["total"] == 1
    assert batch(api, [key], "move", target="Studio").status_code == 200
    assert batch(api, [key], "remove", target="Projects").status_code == 200
    assert listed(api, collection="Projects")["total"] == 0
    assert client.put(GROUPS, headers=admin, json=other | {"rename_to": None}).status_code == 200
    assert (
        client.put(
            GROUPS, headers=admin, json=folder | {"name": "Studio", "rename_to": None}
        ).status_code
        == 200
    )
    assert listed(api, folder="")["collections"] == {}
    assert client.get(item["url"]).content == content
    assert batch(api, [key], "move", target="Studio").status_code == 404
    assert batch(api, [key], "move").status_code == 422
    assert batch(api, [key] * 2, "webp").status_code == 422
    assert batch(api, [str(n) for n in range(21)], "webp").status_code == 422


def test_duplicates_match_original_bytes_across_pages_and_remove_cleanly(api):
    client, admin = api
    content = b"%PDF identical"
    first = upload(api, content, "same.pdf", "application/pdf")
    second = upload(api, content, "copy.pdf", "application/pdf")
    key = first["id"]
    upload(api, b"%PDF different", "same.pdf", "application/pdf")
    assert (
        client.put(f"{MEDIA}/{key}", headers=admin, json={"caption": "one 100% result"}).status_code
        == 200
    )
    assert listed(api, q="100%")["total"] == 1
    assert client.get(MEDIA, headers=admin, params={"q": "\0"}).status_code == 422
    assert listed(api, q="SAME", mime_type="document")["total"] == 2
    ids = {key, second["id"]}
    for page in (1, 2):
        result = listed(api, duplicates=True, limit=1, page=page)
        assert result["total"] == 2
        assert result["pages"] == 2
        k = result["items"][0]["id"]
        assert k in ids
        assert result["duplicate_groups"][k] == {"key": min(ids), "copies": 2}
        assert hashlib.sha256(content).hexdigest() not in str(result)
    assert listed(api, duplicates=True, q="copy")["total"] == 1
    group = create(api, "collection", "Delete test")
    assert batch(api, [key], "add", target=group["name"]).status_code == 200
    assert client.delete(f"{MEDIA}/{key}", headers=admin).status_code == 204
    assert listed(api, duplicates=True)["total"] == 0

    async def links():
        async with get_session_context() as session:
            assert await session.get(MediaFingerprint, key) is None
            assert await session.scalar(select(MediaCollectionItem)) is None

    asyncio.run(links())
    assert client.get(second["url"]).content == content


def test_legacy_uploads_are_scanned_in_batches_and_never_outside_uploads(
    api, tmp_path, monkeypatch
):
    client, admin = api
    monkeypatch.setattr("app.api.media_library.BATCH_SIZE", 2)
    first = client.post(
        MEDIA + "/upload",
        headers=admin,
        data={"folder": "legacy"},
        files={"file": ("a.pdf", b"%PDF", "application/pdf")},
    ).json()
    upload(api, b"%PDF", "b.pdf", "application/pdf")
    other = upload(api, b"%PDF", "c.pdf", "application/pdf")
    foreign = tmp_path / "other-root"
    foreign.write_bytes(b"%PDF")

    async def remove_index():
        async with get_session_context() as session:
            await session.execute(delete(MediaFingerprint))
            await session.execute(
                update(Media).where(Media.id == other["id"]).values(storage_path=str(foreign))
            )
            await session.commit()

    asyncio.run(remove_index())
    before = client.get(GROUPS, headers=admin).json()
    assert before["unindexed"] == 3 and before["folders"] == [{"name": "legacy", "count": 1}]
    part = client.post(SCAN, headers=admin).json()
    assert part["after"] and part["scanned"] == 2
    rest = client.post(SCAN, headers=admin, params={"after": part["after"]}).json()
    assert not rest["after"] and rest["scanned"] == 1 and rest["skipped"] + part["skipped"] == 1
    assert listed(api, duplicates=True)["total"] == 2
    assert client.get(GROUPS, headers=admin).json()["unindexed"] == 1
    assert client.delete(f"{MEDIA}/{other['id']}", headers=admin).status_code == 409
    assert foreign.read_bytes() == b"%PDF"
    assert (
        client.put(
            GROUPS, headers=admin, json={"kind": "folder", "name": "legacy", "rename_to": "archive"}
        ).status_code
        == 200
    )
    assert listed(api, folder="archive")["items"][0]["url"] == first["url"]


def test_mixed_batch_requires_permission_for_every_upload(api):
    client, admin = api
    assert client.get(GROUPS).status_code in (401, 403)
    writer = as_user(
        client, admin, "limited", create_role(client, admin, "limited-role", ["media:write:own"])
    )[1]
    reader = as_user(
        client, admin, "reader", create_role(client, admin, "reader-role", ["media:read"])
    )[1]
    mine = upload((client, writer), b"%PDF", "mine.pdf", "application/pdf")["id"]
    other = upload(api, b"%PDF", "other.pdf", "application/pdf")["id"]
    create(api, "folder", "Partners")
    create(api, "collection", "Members")
    for who in (reader, writer):
        assert client.post(SCAN, headers=who).status_code == 403
        assert (
            client.post(GROUPS, headers=who, json={"kind": "folder", "name": "New"}).status_code
            == 403
        )
        assert client.get(GROUPS, headers=who).status_code == 200
        for action, target in (("move", "Partners"), ("add", "Members"), ("webp", None)):
            assert batch((client, who), [mine, other], action, target=target).status_code == 403
    assert listed(api, folder="Partners")["total"] == 0
    assert listed(api, collection="Members")["total"] == 0
    assert batch((client, writer), [mine], "move", target="Partners").status_code == 200
    assert batch(api, [mine, "missing"], "move", target=None).status_code == 404
    assert listed(api, folder="Partners")["total"] == 1


def test_bulk_previews_repair_missing_output_and_keep_good_files_on_failure(api, monkeypatch):
    client, admin = api
    original = image_bytes()
    item = upload(api, original)
    doc = upload(api, b"%PDF", "note.pdf", "application/pdf")
    target = Path(get_settings().uploads_dir) / item["variants"][0]["url"].removeprefix("/uploads/")
    target.unlink()
    result = batch(api, [item["id"], doc["id"]], "webp")
    assert result.status_code == 200, result.text
    assert result.json() == {"processed": 1, "skipped": [doc["id"]]}
    assert target.is_file()
    saved = target.read_bytes()

    def fail(*args, **kwargs):
        raise OSError("codec error")

    monkeypatch.setattr(Image.Image, "save", fail)
    assert batch(api, [item["id"]], "webp").json() == {"processed": 0, "skipped": [item["id"]]}
    assert client.get(item["url"]).content == original
    assert target.read_bytes() == saved
    assert client.get(f"{MEDIA}/{item['id']}", headers=admin).json()["variants"] == item["variants"]


def test_failed_transaction_preserves_files_and_memberships(api, monkeypatch):
    client, admin = api
    content = b"%PDF sample"
    item = upload(api, content, "ok.pdf", "application/pdf")
    key = item["id"]
    create(api, "collection", "Originals")
    assert batch(api, [key], "add", target="Originals").is_success
    root = get_settings().uploads_dir
    existing = set(root.rglob("*.pdf"))

    async def fail(*args, **kwargs):
        raise HTTPException(503, "Event queue unavailable")

    monkeypatch.setattr("app.api.media.emit_media_event", fail)
    failed = client.post(
        MEDIA + "/upload",
        headers=admin,
        files={"file": ("new.pdf", content, "application/pdf")},
        data={"collection": "Originals"},
    )
    assert failed.status_code == 503
    assert client.put(f"{MEDIA}/{key}", headers=admin, json={"folder": "news"}).status_code == 503
    assert client.delete(f"{MEDIA}/{key}", headers=admin).status_code == 503
    assert set(root.rglob("*.pdf")) == existing
    assert listed(api, collection="Originals")["total"] == 1
    assert client.get(item["url"]).content == content


def test_file_collision_never_overwrites_or_removes_existing_original(api, monkeypatch):
    client, admin = api
    item = upload(api, b"%PDF first", "same.pdf", "application/pdf")
    filename = Path(item["url"]).name
    monkeypatch.setattr("app.api.media.generate_unique_filename", lambda name: filename)
    response = client.post(
        MEDIA + "/upload",
        headers=admin,
        files={"file": ("same.pdf", b"%PDF next", "application/pdf")},
    )
    assert response.status_code == 500
    assert client.get(item["url"]).content == b"%PDF first"
    assert listed(api)["total"] == 1
